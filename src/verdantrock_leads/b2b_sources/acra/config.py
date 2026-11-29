"""Validated registry configuration; no API paths or field identifiers are guessed."""
from datetime import date, datetime
from pathlib import Path
from typing import Literal
import yaml
from pydantic import Field, model_validator
from ..models import SafeModel, Right


class Dataset(SafeModel):
    dataset_id: str = Field(pattern=r'^d_[a-f0-9]{32}$')
    shard: str = Field(pattern=r'^(?:[A-Z]|Others)$')
    page_url: str
    documented_updated_on: date | None = None

    @model_validator(mode='after')
    def official_page(self):
        if self.page_url!=f'https://data.gov.sg/datasets/{self.dataset_id}/view':
            raise ValueError('Official dataset page required')
        return self


class Limits(SafeModel):
    maximum_requests: int = Field(default=3, ge=1, le=3)
    maximum_records: int = Field(default=20, ge=1, le=20)
    page_size: int = Field(default=10, ge=1, le=20)
    timeout_seconds: int = Field(default=20, ge=1, le=30)
    max_response_bytes: int = Field(default=2097152, ge=1024, le=2097152)
    min_interval_seconds: float = Field(default=3.5, ge=3.5, le=10)
    max_duration_seconds: int = Field(default=90, ge=20, le=120)


class Pilot(SafeModel):
    shard: str
    code: str = Field(pattern=r'^\d{5}$')
    sides: list[Literal['primary','secondary']]


class Rights(SafeModel):
    fields: list[Literal['company_name']]
    commercial_internal: Right
    b2b_prospecting: Right
    crm_storage: Right
    csv_export: Right
    retention: Right
    retention_note: str
    reviewer: str
    reviewed_at: datetime


class SSICRule(SafeModel):
    title: str
    industry: str
    priority: Literal['P1','P2','P3']
    role: Literal['producer','distributor','contractor']
    status: Literal['possible','material_unconfirmed','related_supplier']
    anchors: list[str] = Field(min_length=1)
    limitation: str


class SSICConfig(SafeModel):
    rule_version: str
    official_url: str
    versions: dict[str,dict[str,SSICRule]]

    @model_validator(mode='after')
    def versions_and_codes(self):
        import re
        if set(self.versions)-{'2020','2025'} or any(not re.fullmatch(r'\d{5}',c) for rules in self.versions.values() for c in rules):
            raise ValueError('Unsupported SSIC mapping')
        return self


class ACRAConfig(SafeModel):
    schema_version: Literal[1]
    provider_id: Literal['sg_acra']
    product_id: Literal['corporate_entities']
    collection_id: Literal[2]
    credential_env: str = Field(pattern=r'^[A-Z][A-Z0-9_]{2,100}$')
    documentation_checked_at: date
    documentation_url: str
    license_url: Literal['https://data.gov.sg/open-data-licence']
    license_name: Literal['Singapore Open Data Licence 1.0']
    ssic_version: Literal['2020','2025','unknown']
    ssic_version_basis_url: str
    datasets: list[Dataset] = Field(min_length=1,max_length=27)
    limits: Limits
    pilot: Pilot
    corporate_entity_types: list[str]
    active_statuses: list[str]
    rights: Rights
    ssic: SSICConfig

    @model_validator(mode='after')
    def consistent(self):
        if len({d.dataset_id for d in self.datasets})!=len(self.datasets) or len({d.shard for d in self.datasets})!=len(self.datasets):
            raise ValueError('Duplicate dataset scope')
        if self.pilot.shard not in {d.shard for d in self.datasets} or not self.pilot.sides or len(set(self.pilot.sides))!=len(self.pilot.sides):
            raise ValueError('Invalid pilot')
        if 1+len(self.pilot.sides)>self.limits.maximum_requests or self.pilot.code not in self.ssic.versions.get(self.ssic_version,{}):
            raise ValueError('Pilot exceeds limits or unverified code')
        if {s.casefold() for s in self.corporate_entity_types}-{'local company','foreign company','limited liability partnership','llp'}:
            raise ValueError('Personal entity scope forbidden')
        return self

    def dataset(self,shard: str) -> Dataset:
        for d in self.datasets:
            if d.shard==shard:return d
        raise ValueError('Dataset not configured')


def load_acra(directory: str | Path) -> ACRAConfig:
    try:
        root=Path(directory)
        with (root/'acra.yaml').open(encoding='utf-8') as f:data=yaml.safe_load(f)
        with (root/'acra_ssic.yaml').open(encoding='utf-8') as f:ssic=yaml.safe_load(f)
        return ACRAConfig.model_validate({**data,'ssic':ssic})
    except (OSError,ValueError,TypeError,yaml.YAMLError):
        raise ValueError('Invalid ACRA configuration') from None
