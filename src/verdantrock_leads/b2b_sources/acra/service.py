"""Transactional registry staging, independent review and one-shot bounded pilot."""
from datetime import datetime,timezone
from hashlib import sha256
import json
from pathlib import Path
from time import monotonic
from uuid import uuid4
from pydantic import Field
from rapidfuzz.fuzz import ratio
from sqlalchemy import select,func,inspect
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError
from ..models import SafeModel,RightsGrant
from ..adapter import field_allowed
from ...models import Company,ReviewItem,CompanyVerification
from ...cleaning import normalize_name
from ...enrichment.evidence import validate_source_url
from .adapter import ACRAAdapter,ACRAError,valid_uen,rights_for,normalize_entity_name
from .config import ACRAConfig
from .models import ACRAEnterprise
from .ssic import assess_ssic
from .db import ACRACandidate,ACRAObservation,ACRAAction,ACRARun,ACRACall
from .transport import BoundedClient


def now() -> str:return datetime.now(timezone.utc).isoformat()


def config_hash(config: ACRAConfig) -> str:
    return sha256(json.dumps(config.model_dump(mode='json'),sort_keys=True,separators=(',',':')).encode()).hexdigest()


class Authorization(SafeModel):
    authorization_id: str = Field(min_length=1,max_length=100,pattern=r'^[a-zA-Z0-9_-]+$')
    actor: str = Field(min_length=1,max_length=120)
    reference: str = Field(min_length=10,max_length=1000)
    issued_at: datetime
    config_hash: str
    maximum_requests: int = Field(ge=1,le=3)
    maximum_records: int = Field(ge=1,le=20)


def pilot_plan(config: ACRAConfig) -> dict:
    d=config.dataset(config.pilot.shard)
    return dict(mode='offline_preview',config_hash=config_hash(config),authorization_required=True,
        network_requests=0,provider=config.provider_id,country='SG',dataset_id=d.dataset_id,shards=[d.shard],
        known_collection_shards=27,uncovered_shards=[s for s in list('ABCDEFGHIJKLMNOPQRSTUVWXYZ')+['Others'] if s!=d.shard],
        operations=[dict(operation='metadata',dataset_id=d.dataset_id),*[dict(operation='search',dataset_id=d.dataset_id,
            side=side,code=config.pilot.code,limit=config.limits.page_size,offset=0) for side in config.pilot.sides]],
        maximum_requests=1+len(config.pilot.sides),maximum_received_records=config.limits.maximum_records,
        estimated_api_cost_usd='0',retries=0,full_singapore_coverage=False,automatic_pagination=False,
        filter_semantics='one exact code per request; primary and secondary separate; no OR assumption',
        schema_status='requires_authorized_metadata',live_filter_semantics='unverified_until_real_response',
        registration_status_filter='locally keep configured live corporate types; no invented server status OR',
        personal_fields_requested=False)


def _check_projection(record: ACRAEnterprise,rights: RightsGrant,config: ACRAConfig, *, observation_rights=None) -> None:
    r=record
    if (r.provider_id!=config.provider_id or r.product_id!=config.product_id or r.country_code!='SG'
        or r.identity_kind!='legal_entity' or r.registration_jurisdiction!='SG-ACRA' or not r.registration_number
        or r.source_record_id!=r.registration_number or not valid_uen(r.registration_number)
        or set(r.facts)!={'company_name'} or r.raw_company_name!=r.facts['company_name'].value
        or r.entity_type.casefold() not in {x.casefold() for x in config.corporate_entity_types}
        or not r.registration_status or r.registration_status.casefold() not in {x.casefold() for x in config.active_statuses}
        or r.registered_address is not None or r.latitude is not None or r.longitude is not None
        or r.source_license!=config.license_name or r.source_license_url!=config.license_url
        or r.facts['company_name'].source_url!=f'https://data.gov.sg/datasets/{r.dataset_id}/view'):
        raise ValueError('acra_projection_invalid')
    if observation_rights is None:
        if not field_allowed(r,rights,'company_name','crm'):raise ValueError('acra_rights_denied')
        return
    from .pilot_rights import CandidateObservationRights
    from .filtered_download import DATASET_ID
    if (type(observation_rights) is not CandidateObservationRights or observation_rights.grant!=rights
            or r.dataset_id!=DATASET_ID or r.entity_type!='Local Company' or r.registration_status!='Live Company'
            or r.primary_ssic_code!='23951'):
        raise ValueError('acra_candidate_rights')
    observation_rights.require_current()


def registration_link(session: Session,company_id: str) -> ACRACandidate | None:
    """Registry provenance stays attached even after withdrawal or adding locations.

    Older Task4 stores may not have applied the additive ACRA migration yet.
    """
    if not inspect(session.connection()).has_table('acra_candidates'):return None
    return session.scalar(select(ACRACandidate).where(ACRACandidate.company_id==company_id))


def approved_link(session: Session,company_id: str) -> ACRACandidate | None:
    """Task4 gate; approval is candidate admission, not verified current production."""
    row=registration_link(session,company_id)
    if not row or row.status!='approved':return None
    try:
        r=ACRAEnterprise.model_validate_json(row.dto_json);rights=RightsGrant.model_validate_json(row.rights_json)
        if r.synthetic or not field_allowed(r,rights,'company_name','enrichment'):return None
        if r.provider_id!='sg_acra' or r.identity_kind!='legal_entity' or r.source_license_url!='https://data.gov.sg/open-data-licence':return None
        if set(r.facts)!={'company_name'} or r.source_record_id!=row.uen:return None
    except ValueError:return None
    return row


def registry_evidence_allowed(session: Session,proposal) -> bool:
    row=approved_link(session,proposal.company_id)
    if not row or proposal.field_name!='company_name' or proposal.business_location_id:return False
    for obs in session.scalars(select(ACRAObservation).where(ACRAObservation.candidate_id==row.id)):
        record=ACRAEnterprise.model_validate_json(obs.dto_json);rights=RightsGrant.model_validate_json(obs.rights_json)
        fact=record.facts['company_name']
        if (field_allowed(record,rights,'company_name','enrichment') and proposal.field_value==fact.value
            and proposal.source_url==fact.source_url and proposal.rights_basis==rights.contract_reference):return True
    return False


class ACRAService:
    def __init__(self,session: Session,config: ACRAConfig,*,allow_synthetic: bool=False,osm_database: Path | None=None):
        self.session=session;self.config=config;self.allow_synthetic=allow_synthetic;self.osm_database=osm_database

    def _assessment(self,record: ACRAEnterprise) -> dict:
        """Legacy policy remains the default; versioned importers may specialize it."""
        return assess_ssic(self.config,primary=(record.primary_ssic_code,record.primary_ssic_description),
            secondary=(record.secondary_ssic_code,record.secondary_ssic_description),version=record.ssic_version)

    def _candidate(self,candidate_id: str) -> ACRACandidate:
        r=self.session.get(ACRACandidate,candidate_id)
        if not r:raise ValueError('acra_candidate_not_found')
        return r

    def _links(self,record: ACRAEnterprise) -> list[dict]:
        """IDs and algorithm reason only; Google contents and contacts never consulted."""
        links=[]
        for c in self.session.scalars(select(Company).where(Company.country_code=='SG')):
            # Other legal entities with different UEN must never be treated as same entity.
            if self.session.scalar(select(ACRACandidate.id).where(ACRACandidate.company_id==c.internal_id)):continue
            similarity=ratio(normalize_entity_name(record.raw_company_name),normalize_entity_name(c.company_name))
            if similarity>=92:links.append(dict(provider='central_independent',record_id=c.internal_id,
                reason='similar_name_identity_unconfirmed',similarity=round(similarity,1),automatic_merge=False))
        if self.osm_database and self.osm_database.is_file():
            from ...search_planning.rules import readonly
            with readonly(self.osm_database) as con:
                for record_id,raw in con.execute('SELECT source_record_id,content_json FROM osm_records'):
                    content=json.loads(raw)
                    if content.get('country_code')!='SG' or not content.get('company_name'):continue
                    similarity=ratio(normalize_entity_name(record.raw_company_name),normalize_entity_name(content['company_name']))
                    if similarity>=92:links.append(dict(provider='osm_isolated',record_id=record_id,
                        reason='similar_name_requires_odbl_identity_review',similarity=round(similarity,1),automatic_merge=False))
        return links

    def stage(self,record: ACRAEnterprise,rights: RightsGrant,*,run_id: str | None,observation_rights=None,source_receipt=None) -> dict:
        if record.synthetic and not self.allow_synthetic:raise ValueError('synthetic_record_forbidden')
        _check_projection(record,rights,self.config,observation_rights=observation_rights)
        assessment=self._assessment(record)
        if not assessment['requires_review']:raise ValueError('acra_not_target')
        if observation_rights is not None:
            assessment['candidate_observation_rights']=observation_rights.model_dump(mode='json')
        if source_receipt is not None:
            if observation_rights is None:raise ValueError('acra_candidate_rights')
            assessment['source_receipt']=source_receipt
        dto=record.model_dump_json();grant=rights.model_dump_json();assessed=json.dumps(assessment)
        row=self.session.scalar(select(ACRACandidate).where(ACRACandidate.uen==record.registration_number))
        duplicate=bool(row);links=self._links(record)
        if not row:
            row=ACRACandidate(uen=record.registration_number,dto_json=dto,rights_json=grant,assessment_json=assessed,
                suspected_links_json=json.dumps(links),created_at=now(),last_seen_at=record.last_observed_at.isoformat())
            self.session.add(row);self.session.flush()
            review=ReviewItem(source_provider='sg_acra',source_record_id=row.uen,reason='registry_candidate_requires_independent_verification',
                evidence_json=json.dumps(dict(candidate_id=row.id,ssic_rule_version=assessment['rule_version'],suspected_links=links)
                    | ({'source_receipt_id':source_receipt['receipt_id']} if source_receipt else {})))
            self.session.add(review);self.session.flush();row.review_id=review.id
        else:
            prior=ACRAEnterprise.model_validate_json(row.dto_json)
            # Unknown releases cannot replace a dated release; tie-break on actual observation date.
            newer=(record.data_release_at is not None and (prior.data_release_at is None or record.data_release_at>=prior.data_release_at)) or (record.data_release_at is None and prior.data_release_at is None)
            if observation_rights is None and newer and record.last_observed_at>=prior.last_observed_at:
                row.dto_json=dto;row.rights_json=grant;row.assessment_json=assessed;row.suspected_links_json=json.dumps(links)
                row.last_seen_at=record.last_observed_at.isoformat()
        fingerprint=sha256(json.dumps([run_id,record.dataset_id,record.source_record_id,dto],sort_keys=True).encode()).hexdigest()
        if not self.session.scalar(select(ACRAObservation.id).where(ACRAObservation.fingerprint==fingerprint)):
            self.session.add(ACRAObservation(candidate_id=row.id,run_id=run_id,fingerprint=fingerprint,dto_json=dto,rights_json=grant,
                assessment_json=assessed,observed_at=record.last_observed_at.isoformat()))
        self.session.flush()
        return dict(candidate_id=row.id,duplicate=duplicate,suspected_links=len(links),status=row.status)

    def detail(self,candidate_id: str) -> dict:
        row=self._candidate(candidate_id);record=ACRAEnterprise.model_validate_json(row.dto_json)
        return dict(candidate_id=row.id,company_id=row.company_id,status=row.status,record=record.model_dump(mode='json'),
            rights=json.loads(row.rights_json),assessment=json.loads(row.assessment_json),suspected_links=json.loads(row.suspected_links_json),
            industry_confirmation=row.industry_confirmation,production_confirmation=row.production_confirmation,
            factory_confirmation=row.factory_confirmation,sales_approval=row.sales_approval,review_id=row.review_id,
            observation_count=self.session.scalar(select(func.count()).select_from(ACRAObservation).where(ACRAObservation.candidate_id==row.id)),
            actions=[dict(id=a.id,action=a.action,actor=a.actor,reason=a.reason,evidence_url=a.evidence_url,
                before=json.loads(a.before_json),after=json.loads(a.after_json),created_at=a.created_at)
                for a in self.session.scalars(select(ACRAAction).where(ACRAAction.candidate_id==row.id).order_by(ACRAAction.created_at))])

    def _event(self,row,action,actor,reason,changes,evidence_url=None,reverses=None) -> str:
        if not actor.strip() or not reason.strip() or len(actor)>120 or len(reason)>1000:raise ValueError('actor_and_reason_required')
        if evidence_url:validate_source_url(evidence_url)
        before={k:getattr(row,k) for k in changes}
        event=ACRAAction(candidate_id=row.id,action=action,actor=actor,reason=reason,evidence_url=evidence_url,
            before_json=json.dumps(before),after_json=json.dumps(changes),reverses_id=reverses,created_at=now())
        self.session.add(event)
        for k,v in changes.items():setattr(row,k,v)
        if 'industry_confirmation' in changes and row.company_id:
            from ...review import apply_action
            apply_action(self.session,row.review_id,'verify',actor,reason,evidence_url=evidence_url,
                dimension='industry_relevance',value=changes['industry_confirmation'])
        self.session.flush();return event.id

    def promote(self,candidate_id: str,actor: str,reason: str) -> str:
        row=self._candidate(candidate_id);r=ACRAEnterprise.model_validate_json(row.dto_json);rights=RightsGrant.model_validate_json(row.rights_json)
        if r.synthetic:raise ValueError('synthetic_record_forbidden')
        _check_projection(r,rights,self.config)
        if not actor.strip() or not reason.strip():raise ValueError('actor_and_reason_required')
        if row.status=='rejected' or row.industry_confirmation=='rejected':raise ValueError('rejected_candidate')
        if row.status=='needs_recheck':
            change=self.session.scalar(select(ACRAAction).where(ACRAAction.candidate_id==row.id,
                ACRAAction.action=='registration_change_detected').order_by(ACRAAction.created_at.desc()))
            if not change:raise ValueError('registration_recheck_required')
            observation=json.loads(change.after_json)
            if observation.get('registration_status','').casefold() not in {s.casefold() for s in self.config.active_statuses}:
                raise ValueError('registration_inactive_observation')
            for dimension in ('industry','production'):
                reviewed=self.session.scalar(select(ACRAAction).where(ACRAAction.candidate_id==row.id,
                    ACRAAction.action=='review_'+dimension,ACRAAction.created_at>=change.created_at).order_by(ACRAAction.created_at.desc()))
                if (getattr(row,dimension+'_confirmation')!='confirmed' or not reviewed
                    or not reviewed.evidence_url or reviewed.evidence_url==change.evidence_url):
                    raise ValueError('registration_recheck_required')
        if row.company_id:
            if row.status!='approved':
                self._event(row,'readmit_registry_candidate',actor,reason,dict(status='approved'))
            return row.company_id
        c=Company(company_name=r.raw_company_name,normalized_name=normalize_entity_name(r.raw_company_name),country_code='SG',
            match_score=0,verification_status='registry_observed_pending_independent_review')
        self.session.add(c);self.session.flush();self.session.add(CompanyVerification(company_id=c.internal_id,industry_relevance=row.industry_confirmation))
        self._event(row,'promote_registry_candidate',actor,reason,dict(company_id=c.internal_id,status='approved'))
        review=self.session.get(ReviewItem,row.review_id);review.candidate_company_id=c.internal_id
        from ...enrichment.models import Proposal
        from ...enrichment.evidence import EvidenceManager
        fact=r.facts['company_name']
        EvidenceManager(self.session).propose(Proposal(company_id=c.internal_id,field_name='company_name',field_value=fact.value,
            source_provider='sg_acra',source_url=fact.source_url,observed_at=fact.observed_at,license_status='permitted',
            rights_basis=rights.contract_reference,confidence=0.8,notes='Registry observation only; production and contacts unknown'))
        self.session.flush();return c.internal_id

    def enrichment_handoff(self,candidate_id: str) -> dict:
        row=self._candidate(candidate_id)
        if not row.company_id or not approved_link(self.session,row.company_id):raise ValueError('candidate_approval_required')
        from ...enrichment.service import EnrichmentService
        EnrichmentService(self.session).company(row.company_id)
        return dict(candidate_id=row.id,company_id=row.company_id,workflow='enrich add-website / website review / permitted run',
            tasks=['independent_industry_review','website_discovery','public_business_contacts','facility_evidence'],
            website_status='awaiting_discovery',contact_status='awaiting_supplement',network_requests=0,automatic_crawling=False)

    def verification_preparation(self,candidate_id: str) -> dict:
        """Stage-independent Task4 checklist; never admits or confirms a company."""
        row=self._candidate(candidate_id)
        from ...enrichment.planning import independent_verification_tasks
        record=ACRAEnterprise.model_validate_json(row.dto_json)
        return dict(candidate_id=row.id,uen=row.uen,registered_company_name=record.raw_company_name,company_id=row.company_id,
            requires_manual_admission=not bool(row.company_id and approved_link(self.session,row.company_id)),
            tasks=independent_verification_tasks(row.id,row.company_id),network_requests=0,database_modified=False,
            industry_confirmation=row.industry_confirmation,production_confirmation=row.production_confirmation,
            factory_confirmation=row.factory_confirmation,sales_approval=row.sales_approval)

    def review(self,candidate_id: str,dimension: str,value: str,actor: str,reason: str,evidence_url: str) -> str:
        row=self._candidate(candidate_id)
        fields={'industry':'industry_confirmation','production':'production_confirmation','factory':'factory_confirmation','sales':'sales_approval','candidate':'status'}
        if dimension not in fields or value not in {'confirmed','rejected','unknown'}:raise ValueError('invalid_review')
        if value=='confirmed' and not evidence_url:raise ValueError('independent_evidence_required')
        if dimension=='sales' and value=='confirmed':
            if row.industry_confirmation!='confirmed' or row.production_confirmation!='confirmed' or not row.company_id:raise ValueError('sales_independent_evidence_required')
            verification=self.session.get(CompanyVerification,row.company_id)
            if not verification or verification.existence!='confirmed':raise ValueError('sales_existence_review_required')
        mapped={'confirmed':'approved','rejected':'rejected','unknown':'pending'}.get(value) if dimension=='sales' else ('staged' if value=='unknown' else 'rejected' if value=='rejected' else 'approved') if dimension=='candidate' else value
        if dimension=='candidate' and value=='confirmed':raise ValueError('use_promote_command')
        return self._event(row,'review_'+dimension,actor,reason,{fields[dimension]:mapped},evidence_url)

    def undo_review(self,action_id: str,actor: str,reason: str) -> str:
        event=self.session.get(ACRAAction,action_id)
        if not event or not event.action.startswith('review_'):raise ValueError('review_action_not_reversible')
        row=self._candidate(event.candidate_id)
        latest=self.session.scalar(select(ACRAAction.id).where(ACRAAction.candidate_id==row.id).order_by(ACRAAction.created_at.desc()))
        changes=json.loads(event.after_json)
        if latest!=action_id or any(getattr(row,k)!=v for k,v in changes.items()):raise ValueError('review_conflict')
        return self._event(row,'undo',actor,reason,json.loads(event.before_json),reverses=event.id)


def execute_pilot(engine,config: ACRAConfig,authorization: Authorization,*,session=None,sleeper=None,credential=None,osm_database=None) -> dict:
    """Only called after explicit new human authorization. Every attempted call is claimed first."""
    from ...multi_source.types import ProviderError,legacy_network_client
    if legacy_network_client(session):
        raise ProviderError('worker_execution_required')
    preview=pilot_plan(config)
    if (authorization.config_hash!=config_hash(config) or authorization.maximum_requests<preview['maximum_requests']
        or authorization.maximum_records<config.limits.maximum_records or authorization.issued_at>datetime.now(timezone.utc)
        or not authorization.actor.strip()):raise ValueError('authorization_scope_invalid')
    run_id=str(uuid4());began=monotonic()
    try:
        with Session(engine) as s,s.begin():
            if s.scalar(select(ACRARun.id).where(ACRARun.authorization_id==authorization.authorization_id)):raise ValueError('authorization_already_claimed')
            s.add(ACRARun(id=run_id,authorization_id=authorization.authorization_id,authorization_json=authorization.model_dump_json(),
                plan_json=json.dumps(preview),status='claimed',started_at=now(),statistics_json='{}'))
    except IntegrityError:raise ValueError('authorization_already_claimed') from None

    def reserve(operation,dataset_id,params):
        with Session(engine) as s,s.begin():
            count=s.scalar(select(func.count()).select_from(ACRACall).where(ACRACall.run_id==run_id))
            if count>=authorization.maximum_requests:raise ACRAError('request_limit')
            allowed_ops=preview['operations']
            expected=allowed_ops[count]
            if operation!=expected['operation'] or dataset_id!=expected['dataset_id']:raise ACRAError('dataset_scope')
            ticket=str(uuid4());s.add(ACRACall(id=ticket,run_id=run_id,sequence=count+1,operation=operation,dataset_id=dataset_id,
                parameters_json=json.dumps(params),status='reserved',started_at=now(),response_bytes=0))
            return ticket

    def finish(ticket,code,status,size):
        with Session(engine) as s,s.begin():
            call=s.get(ACRACall,ticket);call.status=code;call.http_status=status;call.response_bytes=size;call.ended_at=now()

    kwargs=dict(reserve=reserve,finish=finish,session=session,credential=credential)
    if sleeper is not None:kwargs['sleeper']=sleeper
    client=BoundedClient(config,**kwargs);adapter=ACRAAdapter(config,client)
    result=dict(run_id=run_id,status='completed_bounded',actual_requests=0,returned_records=0,new_candidates=0,
        duplicate_candidates=0,suspected_links=0,invalid_records=0,personal_scope_excluded=0,inactive_excluded=0,
        pages=[],source_provider=config.provider_id,dataset_id=preview['dataset_id'],shards=preview['shards'],
        full_singapore_coverage=False,cost_estimate_usd='0',error_code=None)
    try:
        schema=adapter.metadata(preview['dataset_id']);result['source_version']=schema.release_at.isoformat() if schema.release_at else None
        for side in config.pilot.sides:
            remaining=config.limits.maximum_records-result['returned_records']
            if remaining<=0:break
            records,stats=adapter.filtered_search(schema,side=side,code=config.pilot.code,limit=min(config.limits.page_size,remaining))
            result['returned_records']=adapter.received_records;result['pages'].append(dict(side=side,code=config.pilot.code,**stats))
            for key in ('personal_scope_excluded','inactive_excluded'):result[key]+=stats[key]
            result['invalid_records']+=stats['invalid']
            with Session(engine) as s,s.begin():
                service=ACRAService(s,config,osm_database=osm_database)
                for record in records:
                    try:
                        with s.begin_nested():item=service.stage(record,rights_for(config,schema.dataset_id),run_id=run_id)
                        result['duplicate_candidates']+=item['duplicate'];result['new_candidates']+=not item['duplicate'];result['suspected_links']+=item['suspected_links']
                    except ValueError:result['invalid_records']+=1
    except ACRAError as e:
        result.update(status='failed',error_code=e.code)
        if e.diagnostics is not None:result['error_diagnostics']=e.diagnostics
    except KeyboardInterrupt:result.update(status='cancelled',error_code='cancelled')
    except Exception:result.update(status='failed',error_code='internal_error')
    result.update(actual_requests=client.requests,returned_records=adapter.received_records,http_statuses=client.http_statuses,
        response_bytes=client.received_bytes,duration_seconds=round(monotonic()-began,3))
    with Session(engine) as s,s.begin():
        r=s.get(ACRARun,run_id);r.status=result['status'];r.error_code=result['error_code'];r.ended_at=now();r.statistics_json=json.dumps(result)
    return result
