"""Reusable offline-first application facade; external execution stays in providers."""
import csv
import json
from pathlib import Path

from sqlalchemy import select

from ..b2b_sources.acra.config import load_acra
from ..b2b_sources.adapter import field_allowed
from ..enrichment.service import EnrichmentService
from ..multi_source.config import load_provider_config
from .bridges import MapBridge, RegistryBridge, session_at
from .contracts import LeadQuery, QueryPage, stable_id
from .errors import LeadError, safe_boundary

PROJECT_ROOT = Path(__file__).resolve().parents[3]


class LeadCollectionService:
    """Default reads are immutable. Writes explicitly target an isolated copy only.

    This is an application service, not an employee authentication boundary. M3
    must bind commands to authenticated principals before exposing them remotely.
    """
    def __init__(self, database: Path, osm_database: Path, *, config_dir='config', allow_writes=False,
                 overture_permission=None, test_ingress=False):
        self.database, self.osm_database = Path(database).resolve(), Path(osm_database).resolve()
        self.config_dir = Path(config_dir)
        self.allow_writes = allow_writes
        self.test_ingress=None
        if test_ingress:
            from .test_ingress import TestIngress
            if self.osm_database!=self.database.parent/'osm_leads.sqlite3':raise LeadError('protected_database')
            self.test_ingress=TestIngress(self.database.parent)
        self.simulation_review_permit = None
        self.protected = [PROJECT_ROOT/'data'/name for name in ('leads.sqlite3', 'osm_leads.sqlite3', 'acra_tasks.sqlite3')]
        if allow_writes:
            self.require_write()
        self.acra_config = load_acra(self.config_dir)
        self.registry = RegistryBridge(self.acra_config)
        self.maps = MapBridge(self.osm_database, load_provider_config(self.config_dir).field_policies,config_dir=self.config_dir)
        from .overture_bridge import OvertureMapBridge, OvertureMapPermission
        self.overture = OvertureMapBridge(load_provider_config(self.config_dir).field_policies,
            OvertureMapPermission.model_validate(overture_permission.model_dump()) if overture_permission else None)

    def require_write(self):
        if not self.allow_writes:
            raise LeadError('read_only')
        for protected in self.protected:
            if self.database == protected.resolve() or (self.database.exists() and protected.exists() and self.database.samefile(protected)):
                raise LeadError('protected_database')

    def _views(self, session, provider=None):
        records, registry_partial = self.registry.records(session) if provider in {None, 'sg_acra'} else ([], False)
        maps, map_partial = self.maps.records() if provider in {None, 'osm'} else ([], False)
        views = [self.registry.view(row, session) for row in records]
        views.extend(self.maps.view(*row) for row in maps)
        places, overture_partial = self.overture.records(session) if provider in {None,'overture'} else ([],False)
        views.extend(self.overture.view(session,*row) for row in places)
        if self.test_ingress is not None:
            from .test_ingress import IngressError
            try:views.extend(r for r in self.test_ingress.views() if provider is None or r.provider==provider)
            except IngressError:raise LeadError('rights_denied') from None
        return views, registry_partial or map_partial or overture_partial

    @staticmethod
    def _matches(row, query: LeadQuery):
        for key, value in (('country_code', query.country_code), ('region', query.region),
                           ('provider', query.provider), ('review_status', query.review_status)):
            if value is not None and getattr(row, key) != value:
                return False
        if query.kind:
            if query.kind == 'map_place':
                if row.kind not in {'map_place', 'suspected_facility', 'confirmed_facility'}:
                    return False
            elif row.kind != query.kind:
                return False
        if query.industry and query.industry not in row.industries:
            return False
        if query.text and query.text.casefold() not in row.fields.get('company_name', '').casefold():
            return False
        if query.bbox:
            if not row.geometry:
                return False
            lon, lat = row.geometry['coordinates']
            w, s, e, n = query.bbox
            if not (w <= lon <= e and s <= lat <= n):
                return False
        return True

    @safe_boundary
    def query(self, query: LeadQuery, *, sort_by='id', descending=False, projection=None) -> QueryPage:
        if sort_by not in {'id', 'company_name'}:
            raise LeadError('invalid_input')
        with session_at(self.database) as session:
            rows, partial = self._views(session, query.provider)
        # HTTP supplies its existing permission projector BEFORE content search,
        # ordering and counts. Hidden ODbL/blocked fields cannot become an oracle.
        projected=[(r,projection(r) if projection else r) for r in rows]
        projected=sorted(((r,p) for r,p in projected if self._matches(p,query)),
            key=lambda pair:(pair[1].fields.get('company_name','').casefold(),pair[1].id) if sort_by=='company_name' else pair[1].id,
            reverse=descending)
        rows=[r for r,_ in projected]
        end = query.offset + query.limit
        return QueryPage(items=rows[query.offset:end], total=None if partial else len(rows), partial=partial,
                         next_offset=end if end < len(rows) else None)

    @safe_boundary
    def detail(self, identity: str):
        """Bounded legacy lookup; no raw record is returned to HTTP consumers."""
        with session_at(self.database) as session:
            rows, _ = self._views(session)
            row = next((r for r in rows if r.id == identity), None)
            if row is None:
                raise LeadError('not_found')
            return row

    @safe_boundary
    def crm_projection(self, identity: str, *, purpose='crm') -> dict:
        """Source-owned admission. Review projection is never CRM/Sales approval.

        No writes, grant issuance or database models escape this owning module.
        Current registration grant allows only the company name; registration,
        address and contact fields are deliberately not imported by association.
        """
        if purpose not in {'crm','export'}:
            raise LeadError('invalid_input')
        with session_at(self.database) as session:
            rows,_=self._views(session)
            row=next((r for r in rows if r.id==identity),None)
            if row is None:
                raise LeadError('not_found')
            result=dict(eligible=False,country_code=row.country_code,prefills={},
                blocked_reason='source_not_supported',provenance={})
            if row.storage_scope=='synthetic_test':
                result['blocked_reason']='synthetic_test_not_business_eligible'
                return result
            if row.provider!='sg_acra':
                return result
            candidate,record,rights=self.registry.read(session,row.candidate_id)
            if not self.registry.permits(record,rights,'crm') or (purpose=='export' and not self.registry.permits(record,rights,'csv')):
                result['blocked_reason']='rights_denied'
                return result
            names={(r['company_id'],r['field_value']) for r in EnrichmentService(session).sales_rows() if r['field_name']=='company_name'}
            if (record.synthetic or candidate.sales_approval!='approved' or candidate.industry_confirmation!='confirmed'
                or candidate.production_confirmation!='confirmed' or (candidate.company_id,record.raw_company_name) not in names):
                result['blocked_reason']='sales_not_eligible'
                return result
            result.update(eligible=True,blocked_reason=None,prefills=dict(name=record.raw_company_name,country_code=record.country_code),
                provenance=dict(lead_id=row.id,source=row.provider,source_version=row.source_version,
                    review_status=row.review_status,source_date=record.facts['company_name'].observed_at.isoformat() if hasattr(record.facts['company_name'],'observed_at') else None,
                    allowed_fields=['name','country_code'],source_url=row.source_url))
            return result

    @safe_boundary
    def registration_history(self, candidate_id: str, *, limit=50, offset=0):
        """Public audit projection owned by M1, without raw before/after DTOs."""
        from ..b2b_sources.acra.db import ACRAAction
        if not 1 <= limit <= 100 or not 0 <= offset <= 10000:
            raise LeadError('invalid_input')
        with session_at(self.database) as session:
            _, record, rights = self.registry.read(session, candidate_id)
            if not self.registry.permits(record, rights, 'crm'):
                raise LeadError('rights_denied')
            rows = session.scalars(select(ACRAAction).where(ACRAAction.candidate_id == candidate_id)
                .order_by(ACRAAction.created_at, ACRAAction.id).offset(offset).limit(limit + 1)).all()
            return dict(items=[dict(action_id=r.id, action=r.action, actor=r.actor, reason=r.reason,
                evidence_url=r.evidence_url, reverses_action_id=r.reverses_id, created_at=r.created_at)
                for r in rows[:limit]], limit=limit, offset=offset, total=None,
                next_offset=offset + limit if len(rows) > limit else None, partial=False)

    @safe_boundary
    def evidence(self, identity: str) -> dict:
        with session_at(self.database) as session:
            rows, _ = self._views(session)
            row = next((r for r in rows if r.id == identity), None)
            if not row:
                raise LeadError('not_found')
            return dict(id=row.id, source_provider=row.provider, source_record_id=row.source_record_id,
                source_url=row.source_url, source_version=row.source_version, source_license=row.source_license,
                attribution=row.attribution, fields=row.fields, registration=row.registration,
                confirmations=row.confirmations, permitted_destinations=row.permitted_destinations,
                field_evidence=row.field_evidence,
                limitation='Source observations are not independent production or sales confirmation')

    @safe_boundary
    def suggestions(self, candidate_id: str) -> list[dict]:
        """Reuse legacy advisory name matching; equal UEN is still not auto-merge."""
        maps, _ = self.maps.records()
        with session_at(self.database) as session:
            _, record, rights = self.registry.read(session, candidate_id)
            if not self.registry.permits(record, rights, 'crm'):
                raise LeadError('rights_denied')
            old = self.registry.suggestions(session, record, self.osm_database)
            places, _ = self.overture.records(session)
            additional = []
            # Reuse ACRA's existing conservative name matcher; no new identity engine.
            central = {x['record_id']: x for x in old if x['provider']=='central_independent'}
            for source,company,location in places:
                if company.country_code != record.country_code or company.internal_id not in central:
                    continue
                view = self.overture.view(session,source,company,location)
                if 'map_association' not in view.permitted_destinations:
                    continue
                additional.append(dict(relationship_id=stable_id('operates_place',candidate_id,view.id),
                    candidate_id=candidate_id,place_id=view.id,place_provider='overture',
                    reasons=['similar_name_requires_identity_review'],status='proposed',automatic_merge=False,
                    persisted=False,independent_evidence_required=True,identity_confirmed=False,
                    confidence_kind='name_similarity_only',name_similarity=central[company.internal_id]['similarity'],
                    attribution=view.attribution))
        linked = {x['record_id'] for x in old if x['provider'] == 'osm_isolated'}
        results = []
        for place, _, _, _ in maps:
            if place.country_code != record.country_code or place.source_license != 'ODbL-1.0':
                continue
            reasons = []
            if place.source_record_id in linked:
                reasons.append('similar_name_requires_identity_review')
            if (place.metadata.get('tags') or {}).get('ref:uen') == record.registration_number:
                reasons.append('shared_uen_requires_review')
            if reasons:
                place_id = stable_id('map_place', 'osm', place.source_record_id)
                results.append(dict(relationship_id=stable_id('operates_place', candidate_id, place_id),
                    candidate_id=candidate_id, place_id=place_id, reasons=reasons,
                    status='proposed', automatic_merge=False, persisted=False,
                    independent_evidence_required=True, attribution='© OpenStreetMap contributors; ODbL 1.0'))
        return results + additional

    @safe_boundary
    def relationships(self):
        from .relationships import RelationshipService
        return RelationshipService(self).list()

    @safe_boundary
    def propose_relationship(self, candidate_id, place_id, permission, *, command=None):
        from .relationships import RelationshipService
        return RelationshipService(self).propose(candidate_id, place_id, permission,command=command)

    @safe_boundary
    def relationship_operation(self,key,actor):
        from .relationships import RelationshipService
        return RelationshipService(self).operation(key,actor)

    @safe_boundary
    def review_relationship(self, command):
        from .relationships import RelationshipService
        return RelationshipService(self).review(command)

    @safe_boundary
    def registration_capabilities(self, candidate_id):
        from .registration_review import review_capabilities
        return review_capabilities(self, candidate_id)

    @safe_boundary
    def registration_operation(self, candidate_id, operation_id, actor):
        from .registration_review import operation_receipt
        return operation_receipt(self, candidate_id, operation_id, actor)

    @safe_boundary
    def review_registration(self, command) -> dict:
        from .registration_review import review_registration
        return review_registration(self, command)

    @safe_boundary
    def import_map_sample(self, file: Path, manifest):
        from .map_sample import import_sample
        return import_sample(self,file,manifest)

    @safe_boundary
    def export(self, query: LeadQuery, output: Path, *, mode='review') -> dict:
        """Bounded registry export. No OSM contents, relationship or raw SSIC export."""
        from ..cli import _csv_cell
        if mode not in {'review', 'sales'}:
            raise LeadError('invalid_input')
        output = Path(output)
        if output.exists():
            raise LeadError('output_exists')
        with session_at(self.database) as session:
            views, partial = self._views(session, query.provider)
            rows = sorted((r for r in views if self._matches(r, query)), key=lambda r: r.id)
            if partial or len(rows) > query.limit or query.offset:
                raise LeadError('resource_limit')
            if any(r.provider != 'sg_acra' for r in rows):
                if rows and all(r.provider=='overture' for r in rows) and mode=='review':
                    return self._export_places(rows,output)
                raise LeadError('export_denied')
            sales_names = {(r['company_id'], r['field_value']) for r in EnrichmentService(session).sales_rows()
                           if r['field_name'] == 'company_name'} if mode == 'sales' else set()
            exported = []
            simulation = False
            for view in rows:
                candidate, record, rights = self.registry.read(session, view.candidate_id)
                if not self.registry.permits(record, rights, 'csv'):
                    raise LeadError('rights_denied')
                if record.synthetic:
                    from .simulation_export import SimulationReviewPermit
                    permit=self.simulation_review_permit
                    if mode!='review' or type(permit) is not SimulationReviewPermit or not permit.allows(self.database):
                        raise LeadError('export_denied')
                    self.require_write()
                    simulation=True
                if mode == 'sales' and (candidate.sales_approval!='approved'
                    or candidate.industry_confirmation!='confirmed' or candidate.production_confirmation!='confirmed'
                    or (candidate.company_id, record.raw_company_name) not in sales_names):
                    continue
                exported.append(dict(candidate_id=candidate.id, company_name=record.raw_company_name,
                    country_code=record.country_code, review_status=candidate.status,
                    production_confirmation=candidate.production_confirmation, sales_approval=candidate.sales_approval,
                    source_provider='sg_acra', source_version=record.source_version,
                    source_url=view.source_url, source_license=record.source_license,attribution=view.attribution))
                if record.synthetic:
                    exported[-1].update(synthetic=True,business_use='simulation_only')
        fields = ['candidate_id','company_name','country_code','review_status','production_confirmation',
                  'sales_approval','source_provider','source_version','source_url','source_license','attribution']
        if simulation:
            fields+=['synthetic','business_use']
            if not all(row.get('synthetic') for row in exported): raise LeadError('export_denied')
        output.parent.mkdir(parents=True, exist_ok=True)
        try:
            with output.open('x', encoding='utf-8-sig', newline='') as stream:
                writer = csv.DictWriter(stream, fieldnames=fields)
                writer.writeheader()
                writer.writerows({k: _csv_cell(v) for k, v in row.items()} for row in exported)
        except FileExistsError:
            raise LeadError('output_exists') from None
        return dict(schema_version='lead-collection.v1', mode=mode, exported_records=len(exported),
            **(dict(synthetic=True) if simulation else {}),
            selected_records=len(rows), excluded_records=len(rows)-len(exported),columns=fields,encoding='utf-8-sig',
            business_use='simulation_only' if simulation else 'internal_review_only' if mode=='review' else 'qualified_sales_only',
            network_requests=0, attribution='ACRA / data.gov.sg; Singapore Open Data Licence 1.0')

    @staticmethod
    def _export_places(rows, output):
        """Review projection only. Never export coordinates, contacts or sales approval."""
        from ..cli import _csv_cell
        if any('map_review_csv:company_name' not in r.permitted_destinations for r in rows):
            raise LeadError('rights_denied')
        fields=['place_id','company_name','source_provider','source_version','source_url','source_license','attribution','synthetic']
        output.parent.mkdir(parents=True,exist_ok=True)
        try:
            with output.open('x',encoding='utf-8-sig',newline='') as stream:
                writer=csv.DictWriter(stream,fieldnames=fields);writer.writeheader()
                for row in rows:
                    writer.writerow({k:_csv_cell(v) for k,v in dict(place_id=row.id,
                        company_name=row.fields['company_name'],source_provider=row.provider,
                        source_version=row.source_version,source_url=row.source_url,
                        source_license=row.source_license,attribution=row.attribution,synthetic=row.synthetic).items()})
        except FileExistsError:
            raise LeadError('output_exists') from None
        return dict(schema_version='lead-collection.v1',mode='review',exported_records=len(rows),
            selected_records=len(rows),network_requests=0,sales_eligibility_confirmed=False)
