"""Non-executable formal policy proposal. No grant ID, signer, issuer or enable API.

The existing synthetic StandingAuthorization is the only executable test grant.
Approval, identity verification and live source admission require a later explicit
decision and bounded live acceptance; a draft cannot be installed as a grant.
"""
from datetime import datetime
from typing import Literal
from pydantic import Field,model_validator
from ..b2b_sources.models import SafeModel
from ..b2b_sources.acra.version_binding import FixedSelection


class ProviderAuthorizationProposal(SafeModel):
    status: Literal['draft_non_executable']='draft_non_executable'
    executable: Literal[False]=False
    kind: Literal['one_time','standing']
    authority_id: str
    scope_hash: str = Field(pattern=r'^[a-f0-9]{64}$')
    provider: Literal['sg_acra']='sg_acra'
    country_code: Literal['SG']
    region: str = Field(min_length=1,max_length=100)
    effective_source_scope: Literal['SG_registry_name_shard']
    purpose: Literal['registry_identity']='registry_identity'
    selection: FixedSelection
    industry: str = Field(min_length=1,max_length=120)
    license_snapshot: str = Field(pattern=r'^[a-f0-9]{64}$')
    valid_from: datetime
    valid_until: datetime
    minimum_interval_seconds: int = Field(ge=1,le=31536000)
    maximum_runs: int = Field(ge=1,le=100000)
    maximum_requests: int = Field(ge=1,le=100000)
    maximum_requests_per_run: int = Field(ge=1,le=6)
    maximum_requests_per_day: int = Field(ge=1,le=10000)
    maximum_cost_microusd: int = Field(ge=0)
    version_policy: Literal['discover_then_lock','pinned']='discover_then_lock'
    pinned_version: str | None = None

    @model_validator(mode='after')
    def limits(self):
        if self.valid_until<=self.valid_from or self.kind=='one_time' and self.maximum_runs!=1:
            raise ValueError('invalid_authorization_policy')
        if self.maximum_requests_per_run>min(self.maximum_requests,self.maximum_requests_per_day):
            raise ValueError('invalid_authorization_policy')
        if self.version_policy=='pinned' and not self.pinned_version:
            raise ValueError('pinned_version_required')
        return self
