"""Separate entity identity, field evidence, and product-specific permission."""
from datetime import datetime
from typing import Literal
from urllib.parse import urlsplit
from pydantic import BaseModel, ConfigDict, Field, field_validator

Right = Literal['permitted', 'unknown', 'denied', 'contract_required']
Identity = Literal['legal_entity', 'branch', 'facility', 'place']
Confirmation = Literal['unknown', 'confirmed', 'rejected']
FACT_FIELDS = {'company_name','website','phone','email','address','region','city','industry_category',
               'products','business_role','factory_evidence','employee_range','group_name'}


class SafeModel(BaseModel):
    model_config = ConfigDict(extra='forbid', hide_input_in_errors=True)

    @field_validator('*')
    @classmethod
    def timezone_dates(cls, value):
        if isinstance(value, datetime) and not value.tzinfo:
            raise ValueError('Evidence and contract dates require timezone')
        return value


class FieldFact(SafeModel):
    value: str = Field(min_length=1, max_length=2000, repr=False)
    source_url: str = Field(max_length=2000, repr=False)
    observed_at: datetime
    updated_at: datetime | None = None
    evidence_kind: Literal['registry','supplier','official_company','manual','industrial_tag']
    public_business_contact: bool = False
    source_field: str | None = None
    confidence: float | None = Field(default=None, ge=0, le=1)

    @field_validator('source_url')
    @classmethod
    def secure_url(cls, value):
        parts = urlsplit(value)
        if parts.scheme != 'https' or not parts.hostname or parts.username or parts.password or parts.query or parts.fragment:
            raise ValueError('Evidence URL requires HTTPS without credentials/query')
        return value


class EnterpriseDTO(SafeModel):
    provider_id: str = Field(pattern=r'^[a-z0-9_-]{1,80}$')
    product_id: str = Field(min_length=1, max_length=100)
    dataset_id: str = Field(min_length=1, max_length=100)
    source_record_id: str = Field(min_length=1, max_length=200, repr=False)
    source_version: str | None = None
    country_code: str = Field(pattern=r'^[A-Z]{2}$')
    identity_kind: Identity
    registration_number: str | None = Field(default=None, max_length=200, repr=False)
    registration_jurisdiction: str | None = Field(default=None, max_length=100)
    parent_source_record_id: str | None = Field(default=None, max_length=200, repr=False)
    linked_company_id: str | None = None
    latitude: float | None = Field(default=None, ge=-90, le=90, repr=False)
    longitude: float | None = Field(default=None, ge=-180, le=180, repr=False)
    facts: dict[str, FieldFact] = Field(default_factory=dict, repr=False)
    synthetic: bool = False
    industry_confirmation: Confirmation = 'unknown'
    existence_confirmation: Confirmation = 'unknown'
    contact_confirmation: Confirmation = 'unknown'
    purchase_need_confirmation: Confirmation = 'unknown'

    @field_validator('facts')
    @classmethod
    def known_fields(cls, value):
        if set(value) - FACT_FIELDS:
            raise ValueError('Unsupported enterprise field')
        return value


class RightsGrant(SafeModel):
    provider_id: str
    product_id: str
    dataset_id: str
    contract_reference: str = Field(min_length=1, max_length=1000, repr=False)
    license_url: str
    countries: list[str] = Field(min_length=1)
    identity_kinds: list[Identity] = Field(min_length=1)
    fields: list[str] = Field(min_length=1)
    commercial_internal: Right = 'unknown'
    b2b_prospecting: Right = 'unknown'
    crm_storage: Right = 'unknown'
    csv_export: Right = 'unknown'
    retention: Right = 'unknown'
    retention_note: str = Field(default='Unverified', max_length=2000)
    restricted_for_marketing: bool = False
    reviewer: str = Field(min_length=1, max_length=120)
    reviewed_at: datetime
    expires_at: datetime | None = None

    @field_validator('license_url')
    @classmethod
    def secure_license(cls, value):
        return FieldFact.secure_url(value)

    @field_validator('fields')
    @classmethod
    def field_scope(cls, value):
        if set(value) - FACT_FIELDS:
            raise ValueError('Unknown licensed field')
        return value

    @field_validator('countries')
    @classmethod
    def country_scope(cls, value):
        import re
        if any(not re.fullmatch('[A-Z]{2}', x) for x in value):
            raise ValueError('Explicit country scope required')
        return value


class ProviderConnection(SafeModel):
    provider_id: str
    credential_env: str = Field(pattern=r'^[A-Z][A-Z0-9_]{2,100}$')
    enabled: bool = False
