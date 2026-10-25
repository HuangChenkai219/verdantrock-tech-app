"""Offline final preflight. No approval issuer, GET, seal or Worker execution."""
from pathlib import Path
from hashlib import sha256
import importlib.util,json,sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
EXPECTED_PROPOSAL='c30b95df9799359cd6e4ce2e53907e7a441797c4f9a74b1fe0fafe00852a4894'
EXPECTED_URL='11abaed12abeac4888a44344a03ba60fae0622041ab80d0a45684a1a9d7a741f'


def check():
    from verdantrock_leads.lead_collection.acra_projection import processing_sha
    proposal=ROOT/'desktop/evidence/d15/request-proposal.json'
    if sha256(proposal.read_bytes()).hexdigest()!=EXPECTED_PROPOSAL:raise ValueError('original_d15_proposal_changed')
    spec=importlib.util.spec_from_file_location('_d16_preflight_fixed_host',ROOT/'scripts/d15_acra_once.py')
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    with module.trial_context() as host:
        p=host.proposal();state=host.status();capture_code=host.host_sha()
        if host.PAYLOAD.exists():raise ValueError('unexpected_existing_projection_requires_review')
        if host.REQUEST_SHA!=EXPECTED_URL:raise ValueError('fixed_request_changed')
        no_approval=not state['owner_approval_installed'] and not state['network_permission_installed']
        if state['attempt_consumed'] or not no_approval:raise ValueError('pending_boundary_changed_use_original_receipt')
    old=json.loads((ROOT/'desktop/evidence/d14_trial/result.json').read_text())
    if old['request_attempts']!=1 or not old['attempt_consumed']:raise ValueError('d14_consumption_evidence_changed')
    return dict(status='READY_PENDING_OWNER_APPROVAL',can_execute=False,proposal_sha256=EXPECTED_PROPOSAL,
        url_sha256=EXPECTED_URL,capture_code_sha256=capture_code,projection_processing_code_sha256=processing_sha(),
        request_scope_unchanged=True,limits={k:p[k] for k in ('maximum_requests','maximum_records','maximum_response_bytes','timeout_seconds','wall_timeout_seconds','cost_usd','retries','redirects','pagination','fallback')},
        fresh_owner_approval_installed=False,independent_windows_network_permission_installed=False,
        new_request_intent=False,real_capture_available=False,seal_approval_installed=False,worker_write_approval_installed=False,
        d14_authorization_consumed=True,external_requests_by_preflight=0,
        next_steps=['Explicit approval of the exact D15 proposal file','Independent Windows egress permission and fresh one-hour window',
            'One existing-host GET only; no retries even if unknown','Only if valid pending capture exists: create hash-bound subject and NEW independent business seal review',
            'Existing separate Worker configuration/publication/authority checks; no auto dispatch','Windows query/detail/source/restart evidence after separately permitted isolated commit'])


if __name__=='__main__':
    if sys.argv[1:]:raise SystemExit('read_only_preflight_only')
    print(json.dumps(check(),indent=2))
