"""Offline examples and future enrichment handoff; no HTTP or database writer."""
import os
from datetime import datetime, timezone
from typing import Protocol
from pydantic import Field
from .models import EnterpriseDTO, RightsGrant, ProviderConnection, SafeModel


class EnterpriseAdapter(Protocol):
    def search(self, *, country_code: str, max_records: int) -> list[EnterpriseDTO]: ...


class OfflineExampleAdapter:
    """Explicit synthetic examples only; never impersonates a real supplier."""
    def __init__(self, fixtures: list[EnterpriseDTO]):
        if any(not x.synthetic or x.provider_id != 'offline_example' for x in fixtures):
            raise ValueError('Only marked offline examples are supported')
        self.fixtures = fixtures

    def search(self, *, country_code: str, max_records: int) -> list[EnterpriseDTO]:
        if not 1 <= max_records <= 100:
            raise ValueError('Bounded example count required')
        return [x.model_copy(deep=True) for x in self.fixtures if x.country_code == country_code][:max_records]


def field_allowed(record: EnterpriseDTO, rights: RightsGrant, field: str, destination: str) -> bool:
    """Unknown, wrong product, expired, personal contact or marketing restriction deny."""
    now = datetime.now(timezone.utc)
    if destination not in {'crm','csv','enrichment'} or rights.reviewed_at > now or (rights.expires_at and rights.expires_at <= now):
        return False
    if ((record.provider_id,record.product_id,record.dataset_id) != (rights.provider_id,rights.product_id,rights.dataset_id)
        or record.country_code not in rights.countries or record.identity_kind not in rights.identity_kinds
        or field not in rights.fields or field not in record.facts or rights.restricted_for_marketing):
        return False
    required = [rights.commercial_internal,rights.b2b_prospecting,rights.crm_storage,rights.retention]
    if destination == 'csv': required.append(rights.csv_export)
    if any(x != 'permitted' for x in required): return False
    if field in {'phone','email'} and not record.facts[field].public_business_contact: return False
    return True


def prepare_enrichment(record: EnterpriseDTO, rights: RightsGrant, *, company_id: str) -> dict:
    """Memory-only field proposal envelope for a future authorized Task 4 bridge.

    Existing EvidenceManager does not yet accept these suppliers. Never invoke it
    here; caller must validate entity links, contract, and reviewer separately.
    """
    if record.synthetic: raise ValueError('Synthetic records cannot become formal enrichment')
    facts = []
    for field, fact in record.facts.items():
        if field_allowed(record, rights, field, 'enrichment'):
            facts.append(dict(field_name=field, **fact.model_dump(mode='json'), provider_id=record.provider_id,
                product_id=record.product_id,dataset_id=record.dataset_id,source_record_id=record.source_record_id,
                source_version=record.source_version,permission_reference=rights.contract_reference))
    return dict(company_id=company_id,identity_kind=record.identity_kind,facts=facts,
                requires_human_review=True,persisted=False,bridge_status='pending_supplier_and_identity_authorization')


def duplicate_candidates(record: EnterpriseDTO, existing: list[EnterpriseDTO]) -> list[dict]:
    """Registration assists review; facilities, branches and companies never auto-merge."""
    matches = []
    for other in existing:
        if (record.registration_number and record.registration_number == other.registration_number
            and record.country_code == other.country_code and record.registration_jurisdiction == other.registration_jurisdiction):
            matches.append(dict(source_record_id=other.source_record_id,identity_kind=other.identity_kind,
                reason='shared_registration_requires_identity_review',automatic_merge=False))
    return matches


class Budget(SafeModel):
    maximum_requests: int = Field(default=3, ge=1, le=3)
    monthly_limit_microusd: int = Field(default=1000000, ge=0, le=1000000)
    spent_microusd: int = Field(default=0, ge=0)
    unit_microusd: int | None = Field(default=None, ge=0)


def budget_preview(budget: Budget, *, requests: int) -> dict:
    if not 1 <= requests <= budget.maximum_requests: raise ValueError('Request limit exceeded')
    reserved = None if budget.unit_microusd is None else budget.unit_microusd * requests
    sufficient = reserved is not None and budget.spent_microusd + reserved <= budget.monthly_limit_microusd
    return dict(requests_planned=requests,reserved_microusd=reserved,price_status='unknown' if reserved is None else 'configured_estimate',
        remaining_microusd=max(0,budget.monthly_limit_microusd-budget.spent_microusd),executable=sufficient,
        actual_requests=0,authorization_required=True,real_adapter_implemented=False)


def connection_preflight(connection: ProviderConnection, budget: Budget) -> dict:
    """Inspect presence only; never return/log secret, prefix, fingerprint or length."""
    present = bool(os.environ.get(connection.credential_env,'').strip())
    status = 'disabled' if not connection.enabled else 'missing_credential' if not present else 'awaiting_authorization'
    return dict(provider_id=connection.provider_id,status=status,credential_present=present,network_requests=0,
                budget=budget_preview(budget,requests=1))
