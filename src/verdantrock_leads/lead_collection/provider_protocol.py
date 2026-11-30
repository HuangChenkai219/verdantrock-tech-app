"""Typed, pure offline Provider boundary. No network, path, database or grants API.

Fixture IDs select immutable package evidence. Callers still own Worker budget,
authorization, audit and source-partition persistence; these DTOs grant no rights.
"""
from datetime import datetime
from hashlib import sha256
import json
from pathlib import Path
from typing import Literal
from uuid import UUID

from pydantic import Field, field_validator, model_validator

from ..b2b_sources.models import SafeModel, Right, RightsGrant
from ..b2b_sources.acra.models import ACRAEnterprise
from ..multi_source.types import Candidate
from .contracts import PlanLimits, Purpose, stable_id

Provider = Literal['sg_acra', 'osm', 'overture', 'google_places']


class OfflineProviderError(ValueError):
    """Fixed application codes only, with no provider content in messages."""

    def __init__(self, code):
        allowed = {'fixture_scope', 'byte_limit', 'record_limit', 'fixture_changed', 'source_version_changed'}
        self.code = code if code in allowed else 'fixture_scope'
        super().__init__(self.code)


class CompiledKeywords(SafeModel):
    language: str = Field(min_length=2, max_length=20)
    terms: list[str] = Field(min_length=1, max_length=100)
    exclusions: list[str] = Field(default_factory=list, max_length=100)

    @field_validator('terms', 'exclusions')
    @classmethod
    def nonempty_terms(cls, value):
        if any(not x.strip() or len(x) > 200 for x in value):
            raise ValueError('invalid_keyword')
        return value


class ProviderQuery(SafeModel):
    provider: Provider
    country_code: str = Field(pattern=r'^[A-Z]{2}$')
    region: str = Field(min_length=1, max_length=200)
    bbox: tuple[float, float, float, float]
    industry: str = Field(min_length=1, max_length=120)
    industry_priority: int = Field(ge=1, le=3)
    provider_priority: int = Field(ge=0, le=1000)
    purposes: list[Purpose] = Field(min_length=1, max_length=4)
    queries: list[CompiledKeywords] = Field(default_factory=list, max_length=40)
    source_version: str | None = Field(default=None, max_length=120)
    configuration_hash: str = Field(pattern=r'^[a-f0-9]{64}$')
    query_id: UUID
    budget: PlanLimits = Field(default_factory=PlanLimits)

    @model_validator(mode='after')
    def query_strategy(self):
        if self.provider!='sg_acra' and not self.queries:raise ValueError('reviewed_keywords_required')
        if self.provider=='sg_acra' and self.queries:raise ValueError('registry_filter_only')
        return self

    @field_validator('bbox')
    @classmethod
    def bounds(cls, value):
        w, s, e, n = value
        if not (-180 <= w < e <= 180 and -90 <= s < n <= 90):
            raise ValueError('invalid_bbox')
        return value


class SourceRights(SafeModel):
    source_license: str
    license_url: str
    attribution: str
    storage_partition: Literal['registry', 'odbl', 'overture', 'google_ids_only']
    commercial_internal: Right = 'unknown'
    b2b_prospecting: Right = 'unknown'
    crm_storage: Right = 'unknown'
    csv_export: Right = 'unknown'
    retention: Right = 'unknown'
    scope: Literal['synthetic_offline_technical_evidence','retained_local_licensed','retained_local_pending_admission','approved_odbl_package','approved_acra_observation'] = 'synthetic_offline_technical_evidence'


class TestLegalIdentity(SafeModel):
    """Corroborated test assertion only; never a real registration credential."""
    jurisdiction: str = Field(min_length=2, max_length=100)
    number: str = Field(min_length=1, max_length=200)
    corroboration: str = Field(min_length=10, max_length=1000)


class ProviderRecord(SafeModel):
    id: str
    provider: Provider
    source_record_id: str
    source_version: str
    observed_at: datetime
    country_code: str
    region: str
    industry: str
    kind: Literal['registry_candidate', 'map_place']
    fields: dict[str, str] = Field(default_factory=dict, repr=False)
    geometry: dict | None = None
    source_url: str
    rights: SourceRights
    synthetic: bool = True
    legal_identity: TestLegalIdentity | None = None
    permitted_destinations: list[Literal['synthetic_source_review', 'odbl_review_only','source_review']] = Field(default_factory=list)
    registry: ACRAEnterprise | None = Field(default=None,repr=False)
    grant: RightsGrant | None = Field(default=None,repr=False)
    evidence_reference: str | None = None
    quality_flags: list[str] = Field(default_factory=list)
    retained_place: Candidate | None = Field(default=None,repr=False)

    @model_validator(mode='after')
    def retained_boundary(self):
        if self.rights.scope=='approved_acra_observation':
            r,g=self.registry,self.grant
            if (self.provider!='sg_acra' or not r or not g or r.synthetic is not self.synthetic
                    or self.kind!='registry_candidate' or self.geometry is not None or self.region or self.retained_place is not None
                    or self.legal_identity is not None or self.country_code!='SG' or self.country_code!=r.country_code
                    or self.fields!={'company_name':r.raw_company_name} or self.source_record_id!=r.source_record_id
                    or self.source_version!=r.source_version or self.observed_at!=r.last_observed_at
                    or self.source_url!=r.facts['company_name'].source_url or self.rights.storage_partition!='registry'
                    or self.permitted_destinations!=(['synthetic_source_review'] if self.synthetic else ['source_review'])
                    or not self.evidence_reference or not self.evidence_reference.startswith('acra-reception:')
                    or any(getattr(self.rights,k)!=getattr(g,k) for k in ('commercial_internal','b2b_prospecting','crm_storage','csv_export','retention'))):
                raise ValueError('received_registry_binding_required')
            return self
        if self.rights.scope=='approved_odbl_package':
            p,g=self.retained_place,self.grant
            if (self.provider!='osm' or not p or not g or self.kind!='map_place' or self.registry is not None
                or self.legal_identity is not None or self.geometry is not None or self.rights.storage_partition!='odbl'
                or p.source_provider!='osm' or p.source_record_id!=self.source_record_id or p.source_version!=self.source_version
                or p.country_code!=self.country_code or p.metadata.get('synthetic') is not self.synthetic
                or g.provider_id!='osm' or g.product_id!=('osm_test_protocol' if self.synthetic else 'osm_objects')
                or g.dataset_id!=p.metadata.get('package_sha256') or self.evidence_reference!='osm-package:'+g.dataset_id
                or self.permitted_destinations!=['odbl_review_only'] or not set(self.fields)<=set(g.fields)
                or self.fields!={k:v for k,v in {'company_name':p.company_name,'address':p.address,'industry_category':p.basic_category}.items() if k in g.fields and v}
                or any(getattr(self.rights,k)!=getattr(g,k) for k in ('commercial_internal','retention','crm_storage','csv_export','b2b_prospecting'))):
                raise ValueError('approved_osm_package_binding_required')
            return self
        if not self.synthetic:
            if self.provider in {'osm','overture'}:
                place=self.retained_place
                if (not place or place.source_provider!=self.provider or place.source_record_id!=self.source_record_id
                    or place.source_version!=self.source_version or place.country_code!=self.country_code
                    or self.rights.scope!='retained_local_pending_admission' or self.fields or self.geometry is not None
                    or self.permitted_destinations or self.grant is not None or self.registry is not None
                    or self.legal_identity is not None or self.kind!='map_place' or not self.evidence_reference
                    or place.metadata.get('synthetic') or self.rights.storage_partition!=('odbl' if self.provider=='osm' else 'overture')
                    or any(getattr(self.rights,k)!='unknown' for k in ('commercial_internal','b2b_prospecting','crm_storage','csv_export','retention'))):
                    raise ValueError('pending_map_admission_required')
                return self
            if (self.provider!='sg_acra' or not self.registry or self.registry.synthetic or not self.grant
                    or self.rights.scope!='retained_local_licensed' or self.legal_identity is not None
                    or self.fields!={'company_name':self.registry.raw_company_name}
                    or self.source_record_id!=self.registry.source_record_id or self.source_version!=self.registry.source_version
                    or self.country_code!=self.registry.country_code or self.kind!='registry_candidate'
                    or self.geometry is not None or self.region or not self.evidence_reference or self.retained_place is not None):
                raise ValueError('real_retained_registry_binding_required')
        elif self.registry is not None or self.grant is not None or self.retained_place is not None or self.rights.scope!='synthetic_offline_technical_evidence':
            raise ValueError('synthetic_business_binding_denied')
        return self


class ProviderBatch(SafeModel):
    query_id: UUID
    provider: Provider
    fixture_id: str
    records: list[ProviderRecord]
    scanned: int
    duplicates: int
    rejected: int
    bytes_read: int
    strategy: Literal['projected_filtered_csv', 'osm_elements', 'verified_local_regional_parquet','retained_registry_snapshot','retained_place_snapshot','approved_osm_package','approved_acra_observation']
    network_requests: Literal[0] = 0
    cost_micros: Literal[0] = 0
    synthetic: bool = True

    @model_validator(mode='after')
    def consistent_origin(self):
        if any(r.synthetic!=self.synthetic or r.provider!=self.provider for r in self.records):raise ValueError('batch_origin_mismatch')
        if self.strategy=='approved_acra_observation':
            if self.provider!='sg_acra' or any(r.rights.scope!='approved_acra_observation' for r in self.records):raise ValueError('received_registry_batch_required')
            return self
        if self.strategy=='approved_osm_package' and (self.provider!='osm' or any(r.rights.scope!='approved_odbl_package' for r in self.records)):
            raise ValueError('approved_osm_batch_binding_required')
        if not self.synthetic and not ((self.provider=='sg_acra' and self.strategy=='retained_registry_snapshot') or (self.provider in {'osm','overture'} and self.strategy=='retained_place_snapshot') or (self.provider=='osm' and self.strategy=='approved_osm_package')):
            raise ValueError('real_source_not_admitted')
        return self


_FIXTURE_ROOT = Path(__file__).with_name('offline_fixtures')
# Digests bind shipped synthetic evidence, not arbitrary caller-provided files.
_FIXTURES = {
    'd6.sg.osm.v1': ('osm', 'sg_osm.json', '6c5bd59509d5d08b204b8e74bdf230043dc98effc48bc420414899f8e24d6444'),
    'd6.sg.overture.v1': ('overture', 'sg_overture.json', 'f470fcbd104c1067231fc8ec454d3264a9d0b9b97602f0a197f14ef3f715630b'),
    'd6.sg.acra.v1': ('sg_acra', 'sg_acra.json', '7f2e98b2cb724ad50f432cac3851425b090e45d6927106c467c7c5a3255b2d15'),
    'd6.my.osm.v1': ('osm', 'my_osm.json', '89a708a5c48eec531f82415f5ad63a075d707a9950eb9f77934c3e1ed12de46b'),
}
_OVERTURE_PARQUET_SHA256 = 'aab0456463f9987017857b427ea6dd51466422f921580ce2cc1e570a3871ae9c'
_REGION_ALIASES = {'sg_west_tile8': 'Singapore'}
_INDUSTRY_ALIASES = {'ready_mix_concrete_manufacturer': 'ready_mix', 'ready_mix_concrete': 'ready_mix'}


def _fixture_bytes(filename, digest, budget):
    path = _FIXTURE_ROOT / filename
    if path.is_symlink() or path.resolve().parent != _FIXTURE_ROOT.resolve():
        raise OfflineProviderError('fixture_scope')
    if path.stat().st_size > budget:
        raise OfflineProviderError('byte_limit')
    raw = path.read_bytes()
    if sha256(raw).hexdigest() != digest:
        raise OfflineProviderError('fixture_changed')
    if len(raw) > budget:
        raise OfflineProviderError('byte_limit')
    return raw


def _matches(record, query):
    if record.country_code != query.country_code or record.region != query.region or record.industry != query.industry:
        return False
    if record.provider == 'sg_acra':
        # The projected CSV already passed the registry filter. It carries no
        # geometry and does not participate in map keyword or location matching.
        return record.geometry is None
    text = ' '.join(record.fields.values()).casefold()
    if any(term.casefold() in text for group in query.queries for term in group.exclusions):
        return False
    if not any(term.casefold() in text for group in query.queries for term in group.terms):
        return False
    if record.geometry:
        x, y = record.geometry['coordinates']
        w, s, e, n = query.bbox
        return w <= x <= e and s <= y <= n
    return False


def run_offline_query(query: ProviderQuery | dict, fixture_id: str) -> ProviderBatch:
    """Evaluate one compiler query against a fixed, digest-bound synthetic fixture.

    The returned source rows remain separate even at identical addresses/points.
    No automatic entity association, production grant or persistence occurs.
    """
    query = ProviderQuery.model_validate(query.model_dump() if isinstance(query, ProviderQuery) else query)
    selected = _FIXTURES.get(fixture_id)
    if selected is None or selected[0] != query.provider:
        raise OfflineProviderError('fixture_scope')
    _, filename, digest = selected
    raw = _fixture_bytes(filename, digest, query.budget.max_bytes)
    payload = json.loads(raw)
    if (payload['provider'] != query.provider or payload['country_code'] != query.country_code
                or payload['region'] != _REGION_ALIASES.get(query.region, query.region)
                or payload['industry'] != _INDUSTRY_ALIASES.get(query.industry, query.industry)
                or payload['synthetic'] is not True):
        raise OfflineProviderError('fixture_scope')
    if query.source_version is not None and query.source_version != payload['source_version']:
        raise OfflineProviderError('source_version_changed')
    extra_bytes = 0
    if query.provider == 'overture':
        from ..multi_source.overture_controlled.local_locator import VerifiedRegionalParquet, select_local_records
        content = _fixture_bytes('sg_overture.parquet', _OVERTURE_PARQUET_SHA256, query.budget.max_bytes - len(raw))
        extra_bytes = len(content)
        asset = VerifiedRegionalParquet(asset_id='d6-synthetic-sg', release=payload['source_version'],
            official_url='https://overturemaps-us-west-2.s3.amazonaws.com/release/2026-09-23.1/theme=places/type=place/part-00000.parquet',
            sha256=_OVERTURE_PARQUET_SHA256, byte_size=len(content), country_code='SG',
            region_bbox=(99, 1, 105, 6), synthetic=True)
        selected = select_local_records(asset, content, bbox=query.bbox, max_records=query.budget.max_records)
        payload['places'] = selected['records']
    rows = _adapt_fixture(payload, query)
    records, seen, duplicates, rejected = [], set(), 0, 0
    for record in rows:
        identity = (record.provider, record.source_record_id, record.source_version)
        if identity in seen:
            duplicates += 1
            continue
        seen.add(identity)
        if not _matches(record, query):
            rejected += 1
            continue
        if len(records) >= query.budget.max_records:
            raise OfflineProviderError('record_limit')
        records.append(record)
    return ProviderBatch(query_id=query.query_id, provider=query.provider, fixture_id=fixture_id,
        records=records, scanned=len(rows), duplicates=duplicates, rejected=rejected, bytes_read=len(raw) + extra_bytes,
        strategy={'sg_acra': 'projected_filtered_csv', 'osm': 'osm_elements', 'overture': 'verified_local_regional_parquet'}[query.provider])


def _adapt_fixture(payload, query):
    from ..multi_source.osm import adapt_osm
    from ..b2b_sources.acra.filtered_download import FilteredDownloadOfflineAdapter
    from ..b2b_sources.acra.config import load_acra

    observed = datetime.fromisoformat(payload['observed_at'])
    shared = dict(provider=query.provider, source_version=payload['source_version'], observed_at=observed,
                  country_code=payload['country_code'], region=query.region, industry=query.industry)
    rights = SourceRights.model_validate(payload['rights'])
    records = []
    if query.provider == 'sg_acra':
        adapter = FilteredDownloadOfflineAdapter(load_acra(Path(__file__).resolve().parents[3] / 'config'))
        rows, _ = adapter.validate_csv_chunks([payload['csv'].encode()], observed_at=observed, source_release_at=observed)
        values = [(r.source_record_id, {'company_name': r.raw_company_name, 'description': r.primary_ssic_description or ''},
                   None, r.facts['company_name'].source_url, 'registry_candidate') for r in rows]
    elif query.provider == 'osm':
        values = []
        for raw in payload['elements']:
            row = adapt_osm(raw, query.country_code, query.region)
            geometry = dict(type='Point', coordinates=[row.longitude, row.latitude]) if row.longitude is not None and row.latitude is not None else None
            values.append((row.source_record_id, {k: v for k, v in dict(company_name=row.company_name, address=row.address, description=row.description).items() if v}, geometry, row.source_url, 'map_place'))
    elif query.provider == 'overture':
        values = [(r['id'], {'company_name': r['names']['primary']},
                   dict(type='Point', coordinates=[r['bbox']['xmin'], r['bbox']['ymin']]),
                   'https://docs.overturemaps.org/guides/places/', 'map_place') for r in payload['places']]
    else:
        raise OfflineProviderError('fixture_scope')
    for source_id, fields, geometry, source_url, kind in values:
        identity = (stable_id('registry_candidate', source_id) if query.provider == 'sg_acra'
                    else stable_id('map_place', query.provider, source_id))
        records.append(ProviderRecord(id=identity,
            source_record_id=source_id, fields=fields, geometry=geometry, source_url=source_url, kind=kind,
            rights=rights, permitted_destinations=['odbl_review_only'] if query.provider == 'osm' else ['synthetic_source_review'], **shared))
    return records
