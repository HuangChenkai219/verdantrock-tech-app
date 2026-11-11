"""Unactivated governance proposal contracts, not an approval/identity issuer.

Checks are synthetic simulations or trusted offline review inputs. They are
never accepted from Renderer as authority and have no execution adapter.
Legacy management decisions and CSV subjects are deliberately unchanged.
"""
from copy import deepcopy
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
from typing import Literal
from uuid import UUID

from pydantic import Field, field_validator
from ..b2b_sources.models import SafeModel
from ..lead_collection.contracts import fingerprint

Action = Literal['source_review', 'seal', 'worker_execution', 'standing_collection']
TECHNICAL_CHECKS = {'file_authenticity', 'sha256', 'schema', 'deduplication', 'quality'}


class SingleOwnerProposal(SafeModel):
    version: Literal['single_owner_governance.v1'] = 'single_owner_governance.v1'
    active: Literal[False] = False
    owner_employee_id: UUID | None = None
    allowed_actions: list[Action] = Field(default_factory=lambda: [
        'source_review', 'seal', 'worker_execution', 'standing_collection'])
    require_true_identity: Literal[True] = True
    retain_external_dual_review: Literal[True] = True


class ProposedChecks(SafeModel):
    employee_id: UUID
    identity_verified: bool = False
    fixture_identity: bool = True
    scope_permitted: bool = False
    rights_permitted: bool = False
    technical_checks: dict[str, bool] = Field(default_factory=dict)
    external_review: Literal['unknown', 'verified_no_dual', 'dual_required'] = 'unknown'
    valid_until: datetime
    emergency_stopped: bool = False
    revoked: bool = False
    unknown_result: bool = False
    requests_remaining: int = Field(default=0, ge=0)
    requested_requests: int = Field(default=0, ge=0)
    cost_remaining_microusd: int = Field(default=0, ge=0)
    requested_cost_microusd: int = Field(default=0, ge=0)

    @field_validator('valid_until')
    @classmethod
    def aware(cls, value):
        if value.tzinfo is None: raise ValueError('timezone_required')
        return value


def simulate(policy: SingleOwnerProposal, action: str, checks: ProposedChecks):
    """Explain proposed-rule blocks. Even all-green input cannot grant access."""
    reasons = []
    if action not in policy.allowed_actions: reasons.append('action_not_in_proposal')
    if policy.owner_employee_id is None or policy.owner_employee_id != checks.employee_id:
        reasons.append('owner_not_bound')
    if checks.fixture_identity or not checks.identity_verified:
        reasons.append('real_owner_identity_required')
    if not checks.scope_permitted: reasons.append('scope_denied')
    if not checks.rights_permitted: reasons.append('rights_denied')
    if set(checks.technical_checks) != TECHNICAL_CHECKS or not all(checks.technical_checks.values()):
        reasons.append('technical_checks_failed')
    if checks.external_review != 'verified_no_dual':
        reasons.append('external_dual_review_required' if checks.external_review == 'dual_required'
                       else 'external_requirement_unknown')
    if checks.valid_until <= datetime.now(timezone.utc): reasons.append('expired')
    if checks.emergency_stopped: reasons.append('emergency_stopped')
    if checks.revoked: reasons.append('revoked')
    if checks.unknown_result: reasons.append('reconcile_original_receipt_required')
    if checks.requested_requests > checks.requests_remaining: reasons.append('request_budget')
    if checks.requested_cost_microusd > checks.cost_remaining_microusd: reasons.append('cost_budget')
    return dict(version=policy.version, proposed_rules_satisfied=not reasons,
                executable=False, reasons=reasons + ['governance_not_activated'])


def derive_subject(policy: SingleOwnerProposal, legacy_subject: dict,
                   legacy_sha256: str, pending_revision: str, checks_sha256: str):
    """A new proposed subject only; never UPDATE a pending object or approval."""
    import re
    if (legacy_subject.get('version') != 1 or legacy_subject.get('kind') != 'acra_csv_business_review'
            or pending_revision != '0' or fingerprint(legacy_subject) != legacy_sha256
            or not re.fullmatch('[a-f0-9]{64}', checks_sha256)):
        raise ValueError('legacy_subject_changed')
    UUID(legacy_subject['pending_id'])
    code = Path(__file__).read_bytes() + Path(__file__).parents[1].joinpath('worker/csv_composition.py').read_bytes()
    subject = dict(version='single_owner_subject.v1', legacy_subject=deepcopy(legacy_subject),
        legacy_subject_sha256=legacy_sha256, pending_revision=pending_revision,
        policy_sha256=fingerprint(policy.model_dump(mode='json')), policy=policy.model_dump(mode='json'),
        checks_sha256=checks_sha256, proposal_code_sha256=sha256(code).hexdigest())
    return dict(subject=subject, sha256=fingerprint(subject), status='proposal_only',
                executable=False, migrated=False, approval_created=False)
