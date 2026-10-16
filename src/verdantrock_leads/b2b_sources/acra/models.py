"""Registry attributes stay separate from facility and independently verified facts."""
from datetime import date, datetime
from pydantic import Field
from ..models import EnterpriseDTO, SafeModel


class ACRAEnterprise(EnterpriseDTO):
    raw_company_name: str = Field(max_length=500,repr=False)
    normalized_company_name: str = Field(max_length=500,repr=False)
    registration_status: str | None = None
    entity_type: str
    primary_ssic_code: str | None = None
    primary_ssic_description: str | None = None
    secondary_ssic_code: str | None = None
    secondary_ssic_description: str | None = None
    incorporation_date: date | None = None
    data_release_at: datetime | None = None
    last_observed_at: datetime
    ssic_version: str
    source_license: str
    source_license_url: str
    registered_address: None = None
    registered_address_status: str = 'excluded_personal_data_scope_unverified'
    registration_identity: str = 'registry_observed'
    production_confirmation: str = 'unknown'
    factory_confirmation: str = 'unknown'
    sales_approval: str = 'pending'


class DatasetSchema(SafeModel):
    dataset_id: str
    name: str
    release_at: datetime | None = None
    columns: dict[str,str]
