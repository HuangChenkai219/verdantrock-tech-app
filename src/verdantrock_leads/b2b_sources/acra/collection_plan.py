"""Read-only planning for the registered SG ACRA collection."""
from datetime import date
from pathlib import Path
from string import ascii_uppercase
from typing import Literal
from uuid import UUID

import yaml
from pydantic import Field, model_validator

from ...lead_collection.contracts import fingerprint, stable_id
from ..models import SafeModel
from .batch import load_batch_config, rules
from .observed_binding import COLUMNS, DATASET_ID


COLLECTION_URL = 'https://data.gov.sg/collections/2/view'
SSIC_2025 = 'https://www.singstat.gov.sg/standard-classifications/national-classifications/singapore-standard-industrial-classification-ssic'
SHARDS = (*ascii_uppercase, 'Others')
CATALOG_FILE = 'acra_batch_catalog.yaml'
C_SCHEMA_EVIDENCE = 'docs/oss/evidence/oss_01_5_029/schema-verification.json'


class DatasetProfile(SafeModel):
    dataset_id: str = Field(pattern=r'^d_[a-f0-9]{32}$')
    shard: str = Field(pattern=r'^(?:[A-Z]|Others)$')
    name: str
    published_bytes: int = Field(gt=0)
    source_version: str | None = None  # Existing CLI's historical catalog reference.

    @model_validator(mode='after')
    def exact_name(self):
        if self.name != f"ACRA Information on Corporate Entities ('{self.shard}')" or (
                (self.shard == 'C') != (self.dataset_id == DATASET_ID)):
            raise ValueError('acra_catalog_identity')
        return self

    def public_status(self):
        verified = self.shard == 'C'
        return dict(shard=self.shard, dataset_id=self.dataset_id, name=self.name, published_bytes=self.published_bytes,
                    provider_id='sg_acra', product_id='corporate_entities',
                    source_url=f'https://data.gov.sg/datasets/{self.dataset_id}/view',
                    license_url='https://data.gov.sg/open-data-licence',
                    projection=list(COLUMNS), schema_status='historical_verified' if verified else 'unverified',
                    historical_schema_evidence=C_SCHEMA_EVIDENCE if verified else None,
                    real_validation='historical_success' if verified else 'not_run',
                    rights_status='c_pilot_scope_only' if verified else 'review_required',
                    version_mode='acra_c_observed_v1' if verified else 'strict_official',
                    batch_live_enabled=False, method='filtered_download')


class DatasetCatalog(SafeModel):
    schema_version: Literal[1]
    source_url: Literal[COLLECTION_URL]
    observed_at: date
    datasets: list[DatasetProfile]

    @model_validator(mode='after')
    def unique_collection(self):
        if ({row.shard for row in self.datasets} != set(SHARDS) or len(self.datasets) != len(SHARDS)
                or len({row.dataset_id for row in self.datasets}) != len(SHARDS)):
            raise ValueError('acra_catalog_incomplete')
        return self


class ProjectionField(SafeModel):
    canonical: str
    metadata_id: str
    label: str
    wire_name: str = Field(pattern=r'^[a-z][a-z0-9_]*$')
    data_type: int | str
    position: int = Field(ge=0)


class ShardSchema(SafeModel):
    dataset: DatasetProfile
    page_order: tuple[str, ...]
    projection: tuple[ProjectionField, ...]
    allow_known_secondary_markers: bool = False

    @model_validator(mode='after')
    def coherent_mapping(self):
        if (tuple(f.canonical for f in self.projection) != COLUMNS
                or len(set(self.columns)) != len(COLUMNS) or len(set(self.metadata_ids)) != len(COLUMNS)
                or sorted({f.position for f in self.projection}) != [f.position for f in self.projection]
                or any(f.position >= len(self.page_order) or self.page_order[f.position] != f.label for f in self.projection)):
            raise ValueError('acra_schema_projection')
        return self

    @property
    def columns(self):
        return tuple(f.wire_name for f in self.projection)

    @property
    def metadata_ids(self):
        return tuple(f.metadata_id for f in self.projection)

    @property
    def dataset_id(self):
        return self.dataset.dataset_id

    @property
    def name(self):
        return self.dataset.name

    def matches_mapping(self, order, labels, mapping):
        return all(order[f.position] == f.metadata_id
                   and labels[f.metadata_id] == f.label
                   and mapping[f.metadata_id]['name'] == f.wire_name
                   and type(mapping[f.metadata_id].get('dataType')) is type(f.data_type)
                   and mapping[f.metadata_id]['dataType'] == f.data_type
                   for f in self.projection)


def load_catalog(directory: Path):
    return DatasetCatalog.model_validate(yaml.safe_load((directory / CATALOG_FILE).read_text(encoding='utf8')))


# Business assessment of official classifications. A broad code carries the
# risk of unrelated registrants even when the official code is an exact match.
PRODUCTS = ('超级粉煤灰', '超级掺合料', '管桩免压蒸掺合料')
INDUSTRIES = {
    '23951': ('商品混凝土', 'P1', PRODUCTS[:2], 'high', '也包括干拌混凝土和砂浆'),
    '43904': ('预制构件及管桩待核实', 'P1', PRODUCTS, 'medium', '可能包括非混凝土构件，无法直接识别管桩'),
    '23993': ('非结构预制构件', 'P1', PRODUCTS[:2], 'medium', '无法据此判断结构管桩或材料'),
    '23959': ('其他混凝土制品及管桩待核实', 'P1', PRODUCTS, 'medium', '包括水泥和石膏制品，排除预制构件类别'),
    '23940': ('水泥及胶凝材料', 'P2', PRODUCTS[:2], 'medium', '同码包括石灰和石膏'),
    '23999': ('矿物掺合料相关制造', 'P2', PRODUCTS[:2], 'low', '残余类别，未确认矿物掺合料专用代码'),
    '46633': ('建材供应及经销', 'P2', PRODUCTS[:2], 'medium', '包括其他黏土和混凝土制品批发'),
    '46639': ('建材贸易及进口机会', 'P3', PRODUCTS[:2], 'low', '包含无关五金和设备，不能证明进口'),
    '41001': ('建筑承包', 'P3', PRODUCTS[:2], 'low', '登记承包，无采购需求证据'),
    '42100': ('基础设施承包', 'P3', PRODUCTS, 'low', '登记土木承包，无采购需求证据'),
}
EXTRA_TITLES = {
    '41001': 'General contractors for building construction and major upgrading works',
    '42100': 'Civil engineering general contractors',
}
EXTRA_INDUSTRY_IDS = {'41001': 'building_contractor', '42100': 'infrastructure_contractor'}


def industry_profiles(directory: Path):
    verified = rules(load_batch_config(directory), '2025')
    return [dict(code=code, category=category, priority=priority, products=list(products),
                 mapping_confidence=confidence, mismatch_risk=risk, ssic_version='2025',
                 title=EXTRA_TITLES[code] if code in EXTRA_TITLES else verified[code].title,
                 definition_url=SSIC_2025, evidence='registered_activity_only',
                 historic_pilot=(code == '23951'))
            for code, (category, priority, products, confidence, risk) in INDUSTRIES.items()]


class BatchLimits(SafeModel):
    requests_per_day: int = Field(default=6, ge=1, le=600)
    requests_already_reserved: int = Field(default=0, ge=0, le=600)
    requests_per_batch: int = Field(default=162, ge=1, le=600)
    requests_per_shard: int = Field(default=60, ge=1, le=600)
    api_per_task: Literal[5] = 5
    file_per_task: Literal[1] = 1
    polls_per_task: Literal[2] = 2
    bytes_per_file: Literal[2097152] = 2097152
    records_per_task: int = Field(default=20, ge=1, le=20)
    concurrency: Literal[1] = 1
    minimum_start_seconds: Literal[13] = 13
    requests_per_10_seconds: Literal[2] = 2
    requests_per_60_seconds: Literal[5] = 5
    maximum_cost_microusd: Literal[0] = 0

    @property
    def per_task(self):
        return self.api_per_task + self.file_per_task


class BatchSelection(SafeModel):
    shards: list[str] = Field(min_length=1, max_length=27)
    codes: list[str] = Field(min_length=1, max_length=len(INDUSTRIES))
    match: Literal['primary', 'secondary', 'either'] = 'primary'

    @model_validator(mode='after')
    def explicit_unique_scope(self):
        if (set(self.shards) - set(SHARDS) or set(self.codes) - INDUSTRIES.keys()
                or len(set(self.shards)) != len(self.shards) or len(set(self.codes)) != len(self.codes)):
            raise ValueError('invalid_batch_selection')
        return self


class IndustryQuery(SafeModel):
    """One official equality filter, never an implicit Cartesian grant."""
    code: str = '23951'
    side: Literal['primary', 'secondary'] = 'primary'

    @model_validator(mode='after')
    def known_code(self):
        if self.code not in INDUSTRIES:
            raise ValueError('acra_collection_code')
        return self

    @property
    def key(self):
        return self.code, self.side


def exact_queries(query=None, queries=None):
    """Normalize an explicit request without broadening legacy single-query calls."""
    if queries is None:
        return [IndustryQuery.model_validate(query) if query is not None else IndustryQuery()]
    if query is not None or not 1 <= len(queries) <= 2 * len(INDUSTRIES):
        raise ValueError('invalid_batch_selection')
    selected = [IndustryQuery.model_validate(item) for item in queries]
    if len({item.key for item in selected}) != len(selected):
        raise ValueError('invalid_batch_selection')
    return sorted(selected, key=lambda item: (INDUSTRIES[item.code][1], item.code, item.side))


class CollectionExecutionScope(SafeModel):
    """Exact synthetic child scope. Current live transport rejects this mode."""
    batch_id: UUID
    batch_scope_sha256: str = Field(pattern=r'^[a-f0-9]{64}$')
    planned_child_id: UUID
    schema_profile: ShardSchema
    code: str
    side: Literal['primary', 'secondary']
    rights_evidence: str = Field(min_length=1)
    maximum_records: int = Field(default=20, ge=1, le=20)
    fixture_daily_budget: int = Field(default=6, ge=6, le=600)

    @model_validator(mode='after')
    def mapped_code(self):
        if self.code not in INDUSTRIES:
            raise ValueError('acra_collection_code')
        return self

    @property
    def exact_selection(self):
        return self.schema_profile.dataset.shard, self.schema_profile.dataset_id, self.side, self.code

    @property
    def row_filters(self):
        return {2: 'Local Company', 3: 'Live Company', 5 if self.side == 'primary' else 7: self.code}

    @property
    def dataset(self):
        return self.schema_profile.dataset

    @property
    def wire_columns(self):
        return self.schema_profile.columns


class DatasetRightsProposal(SafeModel):
    """One explicit dataset review item, with technical and legal evidence separated."""
    dataset_id: str = Field(pattern=r'^d_[a-f0-9]{32}$')
    fields: tuple[str, ...]
    allowed_matches: tuple[tuple[str, Literal['primary', 'secondary']], ...]
    license_evidence: tuple[str, ...] = Field(min_length=1)
    schema_evidence: str | None = None
    special_restrictions: tuple[str, ...] = ()

    @model_validator(mode='after')
    def bounded_rights(self):
        if (self.fields != COLUMNS or not self.allowed_matches
                or len(set(self.allowed_matches)) != len(self.allowed_matches)
                or any(code not in INDUSTRIES for code, _ in self.allowed_matches)):
            raise ValueError('invalid_acra_dataset_rights')
        return self


def review_group(directory: Path, plan, entries: list[DatasetRightsProposal], *, existing_c_scope=False):
    """Consolidate explicit scope for review. No grant is issued by a preview."""
    known = {profile.dataset_id for profile in load_catalog(directory).datasets}
    proposals = {entry.dataset_id: entry for entry in entries}
    if (len(proposals) != len(entries) or proposals.keys() - known
            or proposals.keys() - set(plan['scope']['datasets'])):
        raise ValueError('invalid_acra_rights_group')
    required = {(task['dataset_id'], task['code'], task['side']) for task in plan['tasks']}
    allowed = {(p.dataset_id, code, side) for p in sorted(entries,key=lambda v:v.dataset_id)
               for code, side in p.allowed_matches}
    if allowed - required:
        raise ValueError('invalid_acra_rights_group')
    reused = {(DATASET_ID, '23951', 'primary')} & required if existing_c_scope else set()
    value = dict(batch_id=plan['batch_id'], scope_sha256=plan['scope_sha256'], processing='CN_local_only',
                 destinations=['isolated_candidates'], crm=False, export=False, can_execute=False,
                 reused_scopes=sorted(reused), missing_scopes=sorted(required - allowed - reused),
                 datasets=[proposals[k].model_dump(mode='json') for k in sorted(proposals)])
    return {**value, 'review_sha256': fingerprint(value)}


def preview(directory: Path, selection: BatchSelection, limits: BatchLimits, batch_id: UUID):
    """Expand only EQ filters. No credential, authorization, DB or transport is accessed."""
    catalog = load_catalog(directory)
    sides = ('primary', 'secondary') if selection.match == 'either' else (selection.match,)
    selected = [row for row in catalog.datasets if row.shard in selection.shards]
    scope = dict(country='SG', provider='sg_acra', product='corporate_entities', method='filtered_download',
                 datasets=sorted(row.dataset_id for row in selected), codes=sorted(selection.codes),
                 ssic_version='2025', sides=list(sides), columns=list(COLUMNS),
                 fixed_filters={'entity_type_description': 'Local Company', 'entity_status_description': 'Live Company'},
                 limits=limits.model_dump())
    scope_sha256 = fingerprint(scope)
    children = []
    batch_remaining = limits.requests_per_batch
    day_remaining = max(0, limits.requests_per_day - limits.requests_already_reserved)
    shard_remaining = {row.shard: limits.requests_per_shard for row in selected}
    for code in sorted(selection.codes, key=lambda c: (INDUSTRIES[c][1], c)):
        for row in sorted(selected, key=lambda d: d.shard):
            for side in sides:
                blockers = ['batch_architecture_review', 'new_execution_authorization']
                if (row.shard, code, side) != ('C', '23951', 'primary'):
                    blockers.extend(('dataset_rights_review', 'scope_schema_admission'))
                if min(batch_remaining, day_remaining, shard_remaining[row.shard]) >= limits.per_task:
                    status = 'planned'
                    batch_remaining -= limits.per_task
                    day_remaining -= limits.per_task
                    shard_remaining[row.shard] -= limits.per_task
                else:
                    status = 'waiting_budget'
                children.append(dict(execution_id=stable_id('acra-collection-child', str(batch_id), scope_sha256,
                                              row.dataset_id, code, side),
                                     dataset_id=row.dataset_id, shard=row.shard, code=code, side=side,
                                     priority=INDUSTRIES[code][1], status=status, blockers=blockers))
    count = len(children)
    return dict(batch_id=str(batch_id), scope=scope, scope_sha256=scope_sha256, tasks=children,
                counts={'planned': sum(task['status'] == 'planned' for task in children),
                        'waiting_budget': sum(task['status'] == 'waiting_budget' for task in children)},
                worst_case={'api': count * limits.api_per_task, 'files': count * limits.file_per_task,
                            'full_plan_fits_batch': count * limits.per_task <= limits.requests_per_batch},
                can_execute=False, national_recall='unknown')
