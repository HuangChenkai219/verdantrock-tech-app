"""Synthetic policy cases only: no real employee, approval or authority issued."""
from datetime import datetime, timedelta, timezone
from uuid import UUID
import copy
import pytest
from pydantic import ValidationError

OWNER = UUID('11111111-1111-4111-8111-111111111111')


def facts(**changes):
    from verdantrock_leads.management.single_owner import ProposedChecks
    now = datetime.now(timezone.utc)
    return ProposedChecks(employee_id=OWNER, identity_verified=True, fixture_identity=False,
        scope_permitted=True, rights_permitted=True, technical_checks={k: True for k in
            ('file_authenticity', 'sha256', 'schema', 'deduplication', 'quality')},
        external_review='verified_no_dual', valid_until=now + timedelta(minutes=10), **changes)


def test_proposed_policy_cannot_be_activated_or_include_sales():
    from verdantrock_leads.management.single_owner import SingleOwnerProposal
    for change in ({'active': True}, {'allowed_actions': ['sales']}, {'version': 'dual_review.v1'}):
        with pytest.raises(ValidationError): SingleOwnerProposal(**change)


def test_rule_simulation_never_issues_executable_authority():
    from verdantrock_leads.management.single_owner import SingleOwnerProposal, simulate
    policy = SingleOwnerProposal(owner_employee_id=OWNER)
    result = simulate(policy, 'source_review', facts())
    assert result['proposed_rules_satisfied'] and not result['executable']
    assert result['reasons'] == ['governance_not_activated']


@pytest.mark.parametrize('change,reason', [
    ({'fixture_identity': True}, 'real_owner_identity_required'),
    ({'identity_verified': False}, 'real_owner_identity_required'),
    ({'scope_permitted': False}, 'scope_denied'),
    ({'rights_permitted': False}, 'rights_denied'),
    ({'external_review': 'dual_required'}, 'external_dual_review_required'),
    ({'external_review': 'unknown'}, 'external_requirement_unknown'),
    ({'emergency_stopped': True}, 'emergency_stopped'),
    ({'revoked': True}, 'revoked'),
    ({'unknown_result': True}, 'reconcile_original_receipt_required'),
    ({'requests_remaining': 0, 'requested_requests': 1}, 'request_budget'),
    ({'cost_remaining_microusd': 0, 'requested_cost_microusd': 1}, 'cost_budget'),
])
def test_owner_cannot_override_mandatory_blocks(change, reason):
    from verdantrock_leads.management.single_owner import SingleOwnerProposal, simulate
    checked = facts().model_copy(update=change)
    result = simulate(SingleOwnerProposal(owner_employee_id=OWNER), 'worker_execution', checked)
    assert reason in result['reasons'] and not result['proposed_rules_satisfied'] and not result['executable']


def test_failed_technical_checks_expiry_and_action_remain_separate():
    from verdantrock_leads.management.single_owner import SingleOwnerProposal, simulate
    p = SingleOwnerProposal(owner_employee_id=OWNER)
    f = facts().model_copy(update={'technical_checks': {'schema': False},
        'valid_until': datetime.now(timezone.utc) - timedelta(seconds=1)})
    result = simulate(p, 'sales', f)
    assert {'technical_checks_failed', 'expired', 'action_not_in_proposal'} <= set(result['reasons'])
    assert not result['executable']


def test_new_subject_derives_without_mutating_legacy_subject():
    from verdantrock_leads.management.single_owner import SingleOwnerProposal, derive_subject
    from verdantrock_leads.lead_collection.contracts import fingerprint
    legacy = {'version': 1, 'kind': 'acra_csv_business_review',
        'pending_id': '22222222-2222-4222-8222-222222222222', 'synthetic': True,
        'file_sha256': 'a' * 64, 'projection_sha256': 'b' * 64}
    original = copy.deepcopy(legacy)
    result = derive_subject(SingleOwnerProposal(), legacy, fingerprint(legacy), '0', 'c' * 64)
    assert legacy == original and result['subject']['legacy_subject'] == original
    assert result['subject']['version'] == 'single_owner_subject.v1'
    assert result['sha256'] != fingerprint(legacy) and not result['executable']
    with pytest.raises(ValueError): derive_subject(SingleOwnerProposal(), legacy, '0' * 64, '0', 'c' * 64)
    with pytest.raises(ValueError): derive_subject(SingleOwnerProposal(), legacy, fingerprint(legacy), '1', 'c' * 64)
