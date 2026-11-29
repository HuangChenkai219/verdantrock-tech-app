"""Compatibility readers own legacy schema access; no constructor migrates a store.

Only this boundary knows the retained map/registry formats. Future modules consume
LeadView and never join these tables themselves. OSM contents remain memory-only.
"""
from contextlib import contextmanager
import json
from pathlib import Path
import re
import sqlite3

from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from ..b2b_sources.acra.db import ACRACandidate
from ..b2b_sources.acra.db import ACRAAction
from ..models import CompanyVerification
from ..b2b_sources.acra.models import ACRAEnterprise
from ..b2b_sources.acra.service import ACRAService
from ..b2b_sources.acra.adapter import valid_uen
from ..b2b_sources.adapter import field_allowed
from ..b2b_sources.models import RightsGrant
from ..multi_source.types import Candidate
from ..multi_source.policy import allowed
from .contracts import LeadView, stable_id
from .errors import LeadError

READ_CAP = 1000


@contextmanager
def session_at(path: Path, *, write: bool = False):
    """Explicit existing-file connections; read paths cannot create or migrate DBs."""
    path = Path(path).resolve()
    if not path.is_file():
        raise LeadError('database_unavailable')

    def connect():
        con = sqlite3.connect(path.as_uri() + ('?mode=rw' if write else '?mode=ro'), uri=True)
        con.execute('PRAGMA foreign_keys=ON')
        if not write:
            con.execute('PRAGMA query_only=ON')
        return con

    engine = create_engine('sqlite://', creator=connect, hide_parameters=True)
    try:
        with Session(engine) as session:
            if write:
                from sqlalchemy import text
                session.execute(text('BEGIN IMMEDIATE'))
            yield session
            if write:
                session.commit()
    finally:
        engine.dispose()


class RegistryBridge:
    def __init__(self, config):
        self.config = config

    def records(self, session: Session):
        rows = session.scalars(select(ACRACandidate).order_by(ACRACandidate.id).limit(READ_CAP + 1)).all()
        return rows[:READ_CAP], len(rows) > READ_CAP

    def read(self, session: Session, candidate_id: str):
        row = session.get(ACRACandidate, candidate_id)
        if not row:
            raise LeadError('not_found')
        record = ACRAEnterprise.model_validate_json(row.dto_json)
        rights = RightsGrant.model_validate_json(row.rights_json)
        self._identity(row, record)
        return row, record, rights

    def _identity(self, row, record):
        if (record.provider_id != self.config.provider_id or record.product_id != self.config.product_id
            or record.identity_kind != 'legal_entity' or record.country_code != 'SG'
            or record.registration_jurisdiction != 'SG-ACRA' or record.registration_number != row.uen
            or record.source_record_id != row.uen or not valid_uen(row.uen)
            or record.source_license != self.config.license_name or record.source_license_url != self.config.license_url
            or set(record.facts) != {'company_name'}
            or record.facts['company_name'].value != record.raw_company_name
            or record.facts['company_name'].source_url != f'https://data.gov.sg/datasets/{record.dataset_id}/view'):
            raise LeadError('rights_denied')

    def permits(self, record, rights, destination: str) -> bool:
        """Stored grant and current configured ceiling must both permit reuse."""
        # The old pilot's dataset list is C-only; it is an ingestion scope, not
        # a revocation of the independently verified A/B batch observations.
        # Narrow the existing dataset-bound grant with current rights settings;
        # never mint a grant for a different dataset or broaden the old grant.
        ceiling = rights.model_copy(update=self.config.rights.model_dump())
        return (field_allowed(record, rights, 'company_name', destination)
                and field_allowed(record, ceiling, 'company_name', destination))

    def view(self, row, session: Session | None = None) -> LeadView:
        record = ACRAEnterprise.model_validate_json(row.dto_json)
        rights = RightsGrant.model_validate_json(row.rights_json)
        self._identity(row, record)
        can_read = self.permits(record, rights, 'crm')
        assessed = json.loads(row.assessment_json)
        # Primary and secondary assessments can have independent evidence objects.
        industries = {assessed.get('industry_category'), assessed.get('industry')}
        for side in ('primary', 'secondary'):
            value = assessed.get(side)
            if isinstance(value, dict):
                industries.update((value.get('industry'), value.get('industry_category')))
        for code in (record.primary_ssic_code, record.secondary_ssic_code):
            rule = self.config.ssic.versions.get(record.ssic_version, {}).get(code)
            if rule:
                industries.add(rule.industry)
        registry = dict(uen=row.uen, registration_status=record.registration_status,
            entity_type=record.entity_type, primary_ssic_code=record.primary_ssic_code,
            secondary_ssic_code=record.secondary_ssic_code)
        verification = session.get(CompanyVerification, row.company_id) if session and row.company_id else None
        latest = session.scalar(select(ACRAAction).where(ACRAAction.candidate_id == row.id)
            .order_by(ACRAAction.created_at.desc(), ACRAAction.id.desc())) if session else None
        view=LeadView(id=stable_id('registry_candidate', row.id), candidate_id=row.id,
            company_id=row.company_id, revision=latest.id if latest else '0',
            entity_id=stable_id('registered_entity', 'SG-ACRA', row.uen),
            kind='registry_candidate', provider='sg_acra', source_record_id=row.uen,
            source_version=record.source_version, country_code=record.country_code,
            fields={'company_name': record.raw_company_name} if can_read else {},
            registration=registry if can_read else None,
            industries=sorted(x for x in industries if x) if can_read else [], geometry=None, review_status=row.status,
            confirmations=dict(industry=row.industry_confirmation, production=row.production_confirmation,
                factory=row.factory_confirmation, sales=row.sales_approval,
                existence=verification.existence if verification else 'unknown',
                contact=verification.contact if verification else 'unknown',
                purchase_need=verification.purchase_need if verification else 'unknown'),
            source_url=record.facts['company_name'].source_url, source_license=record.source_license,
            attribution='ACRA / data.gov.sg; Singapore Open Data Licence 1.0',
            permitted_destinations=['source_review', 'review_csv_company_name'] if can_read else [],
            synthetic=record.synthetic)
        if session:
            from .business_ingress import BusinessIngress
            provenance=BusinessIngress.provenance_session(session,row.id)
            if provenance:view=view.model_copy(update=dict(storage_scope=provenance.get('storage_scope','isolated_business'),persistence=provenance,
                permitted_destinations=['synthetic_source_review'] if record.synthetic else view.permitted_destinations))
        return view

    def suggestions(self, session, record, osm_database):
        return ACRAService(session, self.config, osm_database=osm_database)._links(record)


class MapBridge:
    def __init__(self, path: Path, field_policies: dict | None = None, *, config_dir='config'):
        self.path = Path(path)
        self.field_policies = field_policies
        self.config_dir=Path(config_dir)
        self._packages={}

    def records(self):
        if not allowed('osm', 'company_name', 'odbl', self.field_policies):
            raise LeadError('rights_denied')
        if not self.path.is_file():
            return [], False
        # Deliberately do not instantiate ODbLStore: its constructor initializes schema.
        with sqlite3.connect(self.path.resolve().as_uri() + '?mode=ro', uri=True) as con:
            con.execute('PRAGMA query_only=ON')
            rows = con.execute('SELECT source_record_id,content_json,industry_review,existence_review '
                               'FROM osm_records ORDER BY source_record_id LIMIT ?', (READ_CAP + 1,)).fetchall()
            result = []
            for source_id, raw, industry, exists in rows[:READ_CAP]:
                value = Candidate.model_validate_json(raw)
                if value.source_provider != 'osm' or value.source_record_id != source_id:
                    raise LeadError('rights_denied')
                if any(not allowed('osm', field, 'odbl', self.field_policies) for field in value.model_dump()):
                    raise LeadError('rights_denied')
                if value.metadata.get('package_sha256') and not self._package_projection(value):
                    # No hidden name-filter/count signal from a revoked, test,
                    # changed, or storage-only package in the employee API.
                    continue
                a = con.execute('SELECT assessment_json FROM osm_assessments WHERE source_record_id=? '
                                'ORDER BY measured_at DESC LIMIT 1', (source_id,)).fetchone()
                result.append((value, industry, exists, json.loads(a[0]) if a else {}))
        return result, len(rows) > READ_CAP

    def _package_projection(self,record):
        from .osm_package import OsmPackage,SG_PBF_REVIEW_DIRECTORY
        from .osm_ingress import OsmIngress
        try:
            policy=OsmIngress.reviewed_policy_hash(self.path,record)
            if not policy or not re.fullmatch(r'[a-f0-9]{64}',policy):return None
            parent=self.path.resolve().parent
            editions=parent/SG_PBF_REVIEW_DIRECTORY
            edition=editions/policy
            if editions.is_symlink() or edition.is_symlink() or edition.resolve()!=edition:return None
            root=edition if edition.exists() else parent
            if policy not in self._packages:
                package=OsmPackage(root,config_dir=self.config_dir)
                if package.policy_hash!=policy:return None
                if len(self._packages)>=32:self._packages.clear()
                self._packages[policy]=package
            return OsmIngress(self.path,self._packages[policy]).projection(record)
        except (ValueError,OSError,sqlite3.Error):return None

    def view(self,record, industry, exists, assessment) -> LeadView:
        if not allowed('osm', 'company_name', 'odbl') or record.source_license != 'ODbL-1.0':
            raise LeadError('rights_denied')
        tags = record.metadata.get('tags') or {}
        suspected = tags.get('industrial') in {'concrete_plant', 'factory'} or tags.get('man_made') == 'works'
        geometry = (dict(type='Point', coordinates=[record.longitude, record.latitude])
                    if record.latitude is not None and record.longitude is not None else None)
        view=LeadView(id=stable_id('map_place', 'osm', record.source_record_id),
            kind='suspected_facility' if suspected else 'map_place', provider='osm',
            source_record_id=record.source_record_id, source_version=record.source_version,
            country_code=record.country_code, region=record.region,
            synthetic=bool(record.metadata.get('synthetic',False)),
            fields={'company_name': record.company_name} if record.company_name else {},
            industries=[assessment['industry_category']] if assessment.get('industry_category') else list(record.taxonomy),
            geometry=geometry, coordinate_kind=record.metadata.get('coordinate_kind'), review_status='pending',
            confirmations=dict(industry=industry, existence=exists, production='unknown', factory='unknown',
                               sales='pending', contact='unknown', purchase_need='unknown'),
            source_url=record.source_url, source_license=record.source_license,
            attribution='© OpenStreetMap contributors; ODbL 1.0', permitted_destinations=['odbl_review_only'])
        if record.metadata.get('package_sha256'):
            if record.metadata.get('synthetic'):
                return view.model_copy(update=dict(storage_scope='synthetic_test',permitted_destinations=['odbl_review_only'],
                    fields={},industries=[],geometry=None,coordinate_kind=None,source_url=None))
            # Nothing is disclosed merely because a row carries a package marker.
            try:
                permission=self._package_projection(record)
                if permission:
                    fields={k:v for k,v in dict(company_name=record.company_name,address=record.address).items() if k in permission['fields'] and v}
                    destinations=['odbl_review_only','map_api:provenance']+['map_api:'+k for k in fields]
                    if 'industry_category' in permission['fields']:destinations.append('map_api:industry')
                    if permission['geometry']:destinations+=['map_api:geometry','map_display']
                    if permission['association']:destinations.append('map_api:association')
                    if permission['business_evidence']:destinations.append('map_api:business_evidence')
                    view=view.model_copy(update=dict(fields=fields,permitted_destinations=destinations,storage_scope='isolated_business',
                        persistence=dict(committed=True,partition='odbl',execution_id=permission['execution_id'],execution_ids=[permission['execution_id']],policy_hash=permission['policy_hash'],
                            input_origin='approved_real_osm_package',production_authorized=False)))
            except (ValueError,OSError,sqlite3.Error):pass
            if 'map_api:provenance' not in view.permitted_destinations:
                raise LeadError('rights_denied')
        return view
