"""Fixed-schema, query-only projections. No collector, migration or grant issuer.

Unattributed legacy rows stay unknown even to administrators. Worker accounting
is a separate authority; these projections never add its mirrors to this ledger.
"""
from datetime import datetime
import hashlib
import json
import re
from pathlib import Path
from typing import Literal
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError

from ..lead_collection.bridges import session_at
from ..lead_collection.errors import LeadError
from ..multi_source.config import load_provider_config
from ..b2b_sources.acra.config import load_acra

Provider = Literal['sg_acra','osm','overture','google_places']
PROVIDERS = ('sg_acra','osm','overture','google_places')
STATUSES = frozenset('running completed limited stopped failed cancelled blocked partial pending waiting reserved ok http_error network_error format_error response_limit needs_reconciliation interrupted initiated downloaded processed extracted_pending_review permission_denied permission_unknown awaiting_discovery website_identity_needs_review robots_probe_only'.split())
ERRORS = frozenset('network_timeout network_error network_dns_error network_connection_error network_connection_interrupted api_access_denied api_quota api_key_invalid api_key_restricted api_service_disabled api_billing_disabled api_invalid_argument response_format response_limit request_limit record_limit time_limit daily_quota run_quota monthly_budget provider_disabled source_processing_error schema_changed filter_unverified authorization_required authorization_expired authorization_revoked source_rights source_version_changed scope_changed unsafe_resume provider_error handler_failed cancelled interrupted unknown'.split())
COUNT_KEYS = ('requests','returned_candidates','processed_candidates','new_records','query_errors')
ENRICH_COUNTS = ('requests','pages','field_count','conflicts')
OPERATIONS = frozenset('search details connection_test metadata search_records initiate_download poll_download download_file metadata_recheck extract'.split())
SKUS = frozenset('text_search_ids text_search_pro text_search_enterprise details_ids details_pro details_enterprise overpass osm_overpass overture_extract free'.split())
REASONS = {'same provider and source record ID':'same_source',
    'exact normalized name and website domain':'exact_name_and_domain',
    'exact normalized name, nearby coordinates and near-exact address':'corroborated_name_address',
    'same normalized name; distinct location or missing corroboration':'same_name_requires_review',
    'high name similarity without reliable corroboration':'similar_name_requires_review',
    'no corroborated duplicate':'no_corroborated_duplicate','empty normalized name':'empty_normalized_name'}


def json_object(value):
    try:parsed=json.loads(value)
    except (TypeError,ValueError):return {}
    return parsed if isinstance(parsed,dict) else {}


def timestamp(value):
    try:return datetime.fromisoformat(str(value).replace('Z','+00:00')).isoformat()
    except (ValueError,TypeError):return None


def identity(value):
    try:return str(UUID(str(value)))
    except (ValueError,TypeError):return None


def version(value):
    return value if isinstance(value,str) and (value in {'live','unknown','fixture','synthetic'} or re.fullmatch(r'\d{4}-\d\d-\d\d(?:[.T][0-9:+.Z-]{1,40})?',value) or re.fullmatch(r'[a-f0-9]{64}',value)) else None


def error_code(value):
    if value is None:return None
    return value if isinstance(value,str) and (value in ERRORS or re.fullmatch(r'api_http_[1-5][0-9]{2}',value)) else 'unknown'


def counts(raw,keys=COUNT_KEYS):
    return {key:raw.get(key) if type(raw.get(key)) is int and 0<=raw[key]<=10**12 else None for key in keys}


def tables(session):
    return {r[0] for r in session.connection().exec_driver_sql("SELECT name FROM sqlite_master WHERE type='table'")}


def page(items,*,country,provider,limit,offset,authority,blocked=None):
    return dict(items=items[offset:offset+limit],limit=limit,offset=offset,total=None,
        next_offset=offset+limit if len(items)>offset+limit else None,partial=True,
        country_code=country,provider=provider,authority=authority,blocked_reason=blocked,
        scope_note='Retained request-country scope only, not verified entity geography; unscoped rows excluded',
        real_network_enabled=False)


class SourceDiagnostics:
    def __init__(self,settings):self.settings=settings

    def _sidecar(self):
        root=self.settings.isolated_root
        if self.settings.mode!='development' or root is None:return None
        root=Path(root).resolve();path=(root/'protocol.sqlite3').resolve()
        if not path.is_relative_to(root) or not path.is_file():return None
        from ..worker.store import protect
        from ..worker.contracts import WorkerError
        try:protect(path)
        except WorkerError:return None
        return path

    def _legacy(self,country,provider):
        rows=[];available=False;proven=False
        try:
            with session_at(self.settings.database) as session:
                existing=tables(session)
                if 'provider_runs' in existing:
                    available=True
                    # JSON predicates are guarded: malformed historical payloads
                    # cannot escape as errors or accidentally gain country scope.
                    sql="""SELECT id,provider,started_at,ended_at,status,statistics_json,error_code
                        FROM provider_runs WHERE provider=? AND CASE WHEN json_valid(parameters_json)
                        THEN json_extract(parameters_json,'$.country_code') END=?
                        ORDER BY started_at DESC,id LIMIT 10101"""
                    rows=[dict(r) for r in session.connection().exec_driver_sql(sql,(provider,country)).mappings()]
                    proven=bool(rows)
                if provider=='sg_acra' and 'acra_runs' in existing:
                    available=True
                    sql="""SELECT id,started_at,ended_at,status,statistics_json,error_code FROM acra_runs
                        WHERE CASE WHEN json_valid(plan_json) THEN coalesce(json_extract(plan_json,'$.country_code'),
                        json_extract(plan_json,'$.country'),json_extract(plan_json,'$.scope.country_code')) END=?
                        ORDER BY started_at DESC,id LIMIT 10101"""
                    extra=[dict(r,provider='sg_acra') for r in session.connection().exec_driver_sql(sql,(country,)).mappings()]
                    rows.extend(extra);proven=proven or bool(extra)
        except (SQLAlchemyError,LeadError,OSError,TypeError):return [],False,False
        return rows,available,proven

    def _protocol(self,country):
        path=self._sidecar()
        if path is None or country!='SG':return [],False
        try:
            with session_at(path) as session:
                existing=tables(session)
                if not {'alembic_version','jobs','datasets'}<=existing:return [],False
                revision=session.connection().exec_driver_sql('SELECT version_num FROM alembic_version').scalar()
                if revision!='acra_batch0002':return [],False
                # Provider-owned ACRA schema + exact official dataset identity is
                # the country proof here; arbitrary sidecar JSON is never a grant.
                sql="""SELECT j.id,j.initiated_at AS started_at,j.last_success_at AS ended_at,j.status,
                    j.statistics_json,j.error_code,j.resolved_version AS source_version
                    FROM jobs j JOIN datasets d ON d.dataset_id=j.dataset_id
                    WHERE d.name='ACRA Information on Corporate Entities (''' || d.shard || ''')'
                    AND length(d.dataset_id)=34 AND substr(d.dataset_id,1,2)='d_'
                    ORDER BY j.last_attempt_at DESC,j.id LIMIT 10101"""
                return [dict(r,provider='sg_acra') for r in session.connection().exec_driver_sql(sql).mappings()],True
        except (SQLAlchemyError,LeadError,OSError):return [],False

    def runs(self,country,provider,*,limit=50,offset=0):
        raw,available,proven=self._legacy(country,provider)
        if provider=='sg_acra':
            protocol,protocol_available=self._protocol(country);raw.extend(protocol);available|=protocol_available;proven|=bool(protocol)
        items=[]
        for row in raw:
            if identity(row['id']) is None:continue
            stats=json_object(row['statistics_json'])
            items.append(dict(run_id=identity(row['id']),provider=provider,country_code=country,
                status=row['status'] if row['status'] in STATUSES else 'unknown',
                started_at=timestamp(row['started_at']),ended_at=timestamp(row['ended_at']),
                source_version=version(row.get('source_version') or stats.get('source_version')),
                counts=counts(stats),error_code=error_code(row['error_code'])))
        items.sort(key=lambda r:(r['started_at'] or '',r['run_id']),reverse=True)
        return page(items,country=country,provider=provider,limit=limit,offset=offset,authority='retained_provider_runs',
            blocked='ledger_unavailable' if not available else ('country_scope_unproven' if not proven else None))

    def usage(self,country,provider,*,limit=50,offset=0):
        result=page([],country=country,provider=provider,limit=limit,offset=offset,
            authority='country_scoped_provider_usage',blocked='ledger_unavailable')
        result.update(official_quota_remaining=None,cost_basis='historical_attempt_estimate_not_invoice',
            worker_ledger_included=False,summary=None)
        try:
            with session_at(self.settings.database) as session:
                if not {'provider_usage','provider_runs'}<=tables(session):return result
                sql="""SELECT u.id,u.provider,u.run_id,u.created_at,u.operation,u.sku,u.cost_microusd,u.status
                    FROM provider_usage u JOIN provider_runs r ON r.id=u.run_id AND r.provider=u.provider
                    WHERE u.provider=? AND CASE WHEN json_valid(r.parameters_json)
                    THEN json_extract(r.parameters_json,'$.country_code') END=?
                    ORDER BY u.created_at DESC,u.id DESC LIMIT 101 OFFSET ?"""
                raw=list(session.connection().exec_driver_sql(sql,(provider,country,offset)).mappings())
                proof=session.connection().exec_driver_sql("""SELECT 1 FROM provider_runs WHERE provider=? AND
                    CASE WHEN json_valid(parameters_json) THEN json_extract(parameters_json,'$.country_code') END=? LIMIT 1""",(provider,country)).first()
                result['blocked_reason']=None if proof else 'country_scope_unproven'
                items=[]
                for row in raw[:limit]:
                    cost=row['cost_microusd']
                    if identity(row['run_id']) is None or type(cost) is not int or not 0<=cost<=10**12:continue
                    items.append(dict(usage_id=row['id'],run_id=identity(row['run_id']),provider=provider,country_code=country,
                        created_at=timestamp(row['created_at']),operation=row['operation'] if row['operation'] in OPERATIONS else 'unknown',
                        sku=row['sku'] if row['sku'] in SKUS else 'unknown',status=row['status'] if row['status'] in STATUSES else 'unknown',
                        cost_microusd=cost,estimated_usd=cost/1000000,cost_basis='historical_attempt_estimate_not_invoice'))
                result.update(items=items,next_offset=offset+limit if len(raw)>limit else None)
        except (SQLAlchemyError,LeadError,OSError,TypeError):pass
        return result

    def metadata(self,country,router):
        config=load_provider_config(self.settings.config_dir);acra=load_acra(self.settings.config_dir)
        fingerprint=hashlib.sha256(json.dumps(dict(providers=config.model_dump(mode='json'),acra=acra.model_dump(mode='json')),sort_keys=True).encode()).hexdigest()
        items=[]
        for name in PROVIDERS:
            route=router.config.providers.get(name);spec=config.providers.get(name)
            countries=['SG'] if name=='sg_acra' else list(spec.countries) if spec else []
            regions=[] if name=='sg_acra' else list(spec.regions) if spec else []
            applies=country in countries
            # The routing authority and legacy provider configuration describe
            # different scopes. A blocked MY source must not erase an existing
            # SG offline route (nor make a MY route appear where none exists).
            runtime=bool(route and any(region.country_code==country for region in router.config.regions.values()))
            limits=(acra.limits.model_dump(mode='json') if name=='sg_acra' else config.limits[name].model_dump(mode='json') if name in config.limits else {})
            items.append(dict(provider=name,capabilities=route.capabilities if route else [],mode=route.mode if route else 'offline_preparation',
                enabled_in_routing=bool(route and route.enabled and runtime),terms_review=route.terms_review if route else 'unknown',
                execution_ready=False,blocked_reasons=['no_live_provider_authorization']+([] if applies else ['source_scope_not_enabled'])+([] if runtime else ['runtime_route_unavailable']),
                quota=None,quota_reason='provider_quota_not_connected',country_code=country,
                metadata=dict(name='ACRA corporate entities' if name=='sg_acra' else spec.name if spec else name,
                    configured_countries=countries,configured_regions=regions,configured_scope_applicable=applies,
                    implemented_capabilities=['registry_identity'] if name=='sg_acra' else sorted(set(spec.capabilities)&{'search','details','connection_test'}) if spec else [],
                    catalog_enabled=bool(spec and spec.enabled),runtime_scope_available=runtime,
                    configuration_version=fingerprint,storage_policy='company_name_only_licensed_registry' if name=='sg_acra' else spec.persistence if spec else 'unknown',
                    source_version=None,license_status=route.terms_review if route else 'unknown',license_expires_at=None,
                    limits=limits,last_observation=None,health='not_checked',scope_note='configuration_is_not_observed_coverage')))
        return items


def stored_quality(session,row,principal):
    """Select stored measurements only after source, company and country gates."""
    from ..enrichment.service import EnrichmentService
    from ..quality import evaluate_company
    from ..models import SourceRecord,IndustryAssessment
    from ..enrichment.models import EnrichmentRun,FieldEvidence
    empty=dict(quality_metrics=None,enrichment=None,duplicate_decision=None,stored_classifications=[],field_permissions=[],
        blocked_reason='independent_company_license_required')
    if not row.fields:return dict(empty,blocked_reason='source_rights_denied')
    if row.provider=='overture' and 'map_api:company_name' not in row.permitted_destinations:return dict(empty,blocked_reason='source_rights_denied')
    company_id=row.company_id
    if not company_id and row.provider=='overture':
        # The map LeadView intentionally omits the legacy company container ID.
        # Resolve this exact source inside the owner projection, never from UI.
        company_id=session.scalar(select(SourceRecord.company_id).where(SourceRecord.source_provider=='overture',
            SourceRecord.source_record_id==row.source_record_id))
    if not company_id:return empty
    service=EnrichmentService(session)
    try:company=service.company(company_id)
    except ValueError:return empty
    if company.country_code!=row.country_code or company.country_code not in principal.countries:return dict(empty,blocked_reason='company_scope_forbidden')
    metrics=evaluate_company(session,company)
    sources=session.scalars(select(SourceRecord).where(SourceRecord.company_id==company_id).limit(101)).all()
    # Never leak the other sources in a mixed-origin company container.
    sources=[s for s in sources if s.source_provider==row.provider and s.source_record_id==row.source_record_id]
    classifications=[];duplicates=[]
    for source in sources[:100]:
        duplicates.append(dict(reason_code=REASONS.get(source.dedupe_reason,'unknown')))
        for assessment in session.scalars(select(IndustryAssessment).where(IndustryAssessment.source_provider==source.source_provider,
            IndustryAssessment.source_record_id==source.source_record_id).order_by(IndustryAssessment.measured_at.desc()).limit(20)):
            classifications.append(dict(score=assessment.score if type(assessment.score) is int and 0<=assessment.score<=100 else None,
                status=assessment.status if assessment.status in {'matched','review','excluded','unmatched'} else 'unknown',
                role=assessment.role if assessment.role in {'producer','distributor','supplier','unknown'} else 'unknown',
                rule_version=version(assessment.rule_hash),measured_at=timestamp(assessment.measured_at)))
    runs=[dict(run_id=identity(r.id),status=r.status if r.status in STATUSES else 'unknown',started_at=timestamp(r.started_at),ended_at=timestamp(r.ended_at),
        counts=counts(json_object(r.metrics_json),ENRICH_COUNTS)) for r in session.scalars(select(EnrichmentRun).where(EnrichmentRun.company_id==company_id).order_by(EnrichmentRun.started_at.desc()).limit(50))]
    permissions=[]
    # Names/statuses only; field values, source URLs, contract text and contacts
    # need their own destination grant and never leave through this selector.
    for evidence in session.scalars(select(FieldEvidence).where(FieldEvidence.company_id==company_id).order_by(FieldEvidence.observed_at.desc()).limit(100)):
        if evidence.field_name not in row.fields:continue
        permissions.append(dict(field_name=evidence.field_name,evidence_id=identity(evidence.evidence_id),
            license_status=evidence.license_status if evidence.license_status in {'permitted','unknown','denied'} else 'unknown',
            verification_status=evidence.verification_status if evidence.verification_status in {'pending','accepted','approved','auto_applied','rejected','conflict','source_observed','verified'} else 'unknown',
            observed_at=timestamp(evidence.observed_at)))
    quality_metrics=dict(industry_match_confidence=metrics['industry_match_confidence'] if type(metrics['industry_match_confidence']) is int and 0<=metrics['industry_match_confidence']<=100 else None,
        industry_match_status=metrics['industry_match_status'] if metrics['industry_match_status'] in {'matched','review','excluded','unmatched','legacy_unverified'} else 'unknown',
        human_review={key:value if value in {'unknown','confirmed','rejected'} else 'unknown' for key,value in metrics['human_review'].items()},
        license_status=metrics['license_status'] if metrics['license_status'] in {'unknown','needs_license_review','known_overture_places'} else 'unknown')
    return dict(quality_metrics=quality_metrics,
        enrichment=dict(runs=runs,status='existing_licensed_results_only',partial=len(runs)==50),
        duplicate_decision=dict(items=duplicates,status='stored_results_only') if duplicates else None,
        stored_classifications=classifications,field_permissions=permissions,blocked_reason=None)
