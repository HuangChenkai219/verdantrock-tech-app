"""D26.2 administrative contracts. No transport, key material or Worker grant."""
from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import Field, StringConstraints, model_validator

from ..b2b_sources.models import RightsGrant, SafeModel

Identifier = Annotated[str, Field(pattern=r'^[a-z0-9][a-z0-9_.:-]{0,79}$')]
Country = Annotated[str, Field(pattern=r'^[A-Z]{2}$')]
Sha256 = Annotated[str, Field(pattern=r'^[a-f0-9]{64}$')]
Revision = Annotated[str, Field(pattern=r'^(0|[1-9][0-9]{0,8})$')]
Reason = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=300)]
Names = Annotated[list[Identifier], Field(min_length=1, max_length=50)]
Regions = Annotated[dict[Country, Names], Field(min_length=1, max_length=20)]
Purpose = Literal['registry_identity', 'place_discovery']
Use = Literal['process', 'view', 'retain', 'export', 'share']
Uses = Annotated[dict[Use, Names], Field(min_length=1, max_length=5)]
ExternalReview = Literal['unknown', 'verified_no_dual', 'dual_required']
Quota = Annotated[int, Field(strict=True, ge=1, le=1_000_000)]
Money = Annotated[int, Field(strict=True, ge=0, le=1_000_000_000)]

STANDING_ACTIONS = frozenset({'standing_evidence', 'standing_draft', 'standing_submit',
    'standing_supplement', 'standing_approve', 'standing_activate', 'standing_pause',
    'standing_resume', 'standing_revoke', 'standing_renew'})
STANDING_REVISION_KINDS = ('standing_rights_revision', 'standing_grant_revision')


class RegistryScope(SafeModel):
    kind: Literal['registry']
    classification_version: Identifier
    industry_codes: Names


class PlaceScope(SafeModel):
    kind: Literal['places']
    geography_version: Identifier
    category_ids: Names


ProviderScope = Annotated[RegistryScope | PlaceScope, Field(discriminator='kind')]


class Validity(SafeModel):
    valid_from: datetime
    valid_until: datetime

    @model_validator(mode='after')
    def ordered_dates(self):
        if self.valid_from >= self.valid_until:
            raise ValueError('invalid_validity')
        return self


class Retention(SafeModel):
    days: Annotated[int, Field(strict=True, ge=0, le=3650)]
    deletion_required: bool
    attribution_required: bool


class SyntheticManifest(SafeModel):
    synthetic: Literal[True]
    provider: Literal['fixture']
    product: Identifier
    dataset: Identifier
    version: Identifier
    price_version: Identifier
    credential_ref: Literal['fixture:none']
    source_policy_sha256: Sha256
    evidence_sha256: Sha256
    license_url: Literal['https://fixture.invalid/license']
    external_review: ExternalReview
    profile: ProviderScope
    purposes: Annotated[list[Purpose], Field(min_length=1, max_length=2)]
    operations: Names
    regions: Regions
    fields: Names
    uses: Uses
    retention: Retention


class RightsEvidence(Validity):
    rights: RightsGrant
    regions: Regions
    operations: Names
    purposes: Annotated[list[Purpose], Field(min_length=1, max_length=2)]
    uses: Uses
    retention: Retention
    document_sha256: Sha256
    evidence_version: Identifier
    credential_ref: Literal['fixture:none']
    manifest_version: Identifier
    price_version: Identifier
    external_review: ExternalReview

    @model_validator(mode='after')
    def rights_ceiling(self):
        rights = self.rights
        if not set(self.regions) <= set(rights.countries):
            raise ValueError('rights_country_scope')
        if any(not set(fields) <= set(rights.fields) for fields in self.uses.values()):
            raise ValueError('rights_field_scope')
        if rights.commercial_internal != 'permitted':
            raise ValueError('rights_internal_use')
        if 'retain' in self.uses and (rights.retention != 'permitted' or not self.retention.days):
            raise ValueError('rights_retention')
        if 'export' in self.uses and rights.csv_export != 'permitted':
            raise ValueError('rights_export')
        if rights.expires_at is not None and self.valid_until > rights.expires_at:
            raise ValueError('rights_expiry')
        return self


class VersionRef(SafeModel):
    id: UUID
    revision: Revision


class DigestRef(VersionRef):
    sha256: Sha256


class Subjects(SafeModel):
    employees: Annotated[list[UUID], Field(max_length=50)]
    roles: Annotated[list[Literal['admin', 'researcher']], Field(max_length=2)]

    @model_validator(mode='after')
    def explicit_subjects(self):
        if not self.employees and not self.roles:
            raise ValueError('subject_scope_required')
        return self


class BudgetTerms(SafeModel):
    requests_per_run: Quota
    requests_per_day: Quota
    requests_per_month: Quota
    requests_total: Quota
    cost_per_run_microusd: Money
    cost_per_day_microusd: Money
    cost_per_month_microusd: Money
    cost_total_microusd: Money
    concurrency: Annotated[int, Field(strict=True, ge=1, le=100)]
    minimum_interval_seconds: Annotated[int, Field(strict=True, ge=1, le=86400)]

    @model_validator(mode='after')
    def ordered_limits(self):
        if not (self.requests_per_run <= self.requests_per_day <= self.requests_per_month <= self.requests_total
                and self.cost_per_run_microusd <= self.cost_per_day_microusd
                <= self.cost_per_month_microusd <= self.cost_total_microusd):
            raise ValueError('inconsistent_quota')
        return self


class GrantTerms(Validity):
    evidence: DigestRef
    regions: Regions
    operations: Names
    purpose: Purpose
    fields: Names
    uses: Uses
    provider_scope: ProviderScope
    subjects: Subjects
    retention: Retention
    budget: BudgetTerms
    publications: Annotated[list[VersionRef], Field(min_length=1, max_length=50)]

    @model_validator(mode='after')
    def consistent_scope(self):
        if any(not set(fields) <= set(self.fields) for fields in self.uses.values()):
            raise ValueError('grant_field_scope')
        if 'retain' in self.uses and not self.retention.days:
            raise ValueError('grant_retention')
        if len({item.id for item in self.publications}) != len(self.publications):
            raise ValueError('duplicate_publication')
        return self


class EvidenceWrite(SafeModel):
    evidence: RightsEvidence
    previous: DigestRef | None = None


class GrantDraft(SafeModel):
    terms: GrantTerms


class GrantRevision(DigestRef):
    terms: GrantTerms


class ReasonedTransition(DigestRef):
    reason: Reason


class GrantApproval(ReasonedTransition):
    policy_id: UUID
    policy_revision: Revision


class GrantHistory(SafeModel):
    kind: Literal['grant', 'evidence']
    id: UUID
    before_revision: Revision | None = None
