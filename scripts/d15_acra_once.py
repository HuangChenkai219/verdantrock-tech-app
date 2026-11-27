"""New fixed trial context for the EXISTING one-shot host. Default is status.

No approval issuer, transport, identity or business receiver is added here.
D14 evidence/consumption remains untouched. Both fresh approvals are required.
"""
from contextlib import contextmanager
from hashlib import sha256
from pathlib import Path
import json,sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
TRIAL_OUT=ROOT/'desktop/evidence/d15_trial'
TRIAL_PAYLOAD=ROOT/'data/test_tmp/d15_acra_capture'


@contextmanager
def trial_context():
    from verdantrock_leads.lead_collection import acra_capture_host as h
    keys=('OUT','PAYLOAD','PROPOSAL','PROPOSAL_SHA','ENTRYPOINT')
    old={k:getattr(h,k) for k in keys}
    try:
        h.OUT=TRIAL_OUT;h.PAYLOAD=TRIAL_PAYLOAD
        h.PROPOSAL=ROOT/'desktop/evidence/d15/request-proposal.json'
        h.ENTRYPOINT=Path(__file__).resolve()
        binding=h.load(ROOT/'desktop/evidence/d15/execution-binding.json')
        h.checked_path(h.PROPOSAL)
        h.PROPOSAL_SHA=sha256(h.PROPOSAL.read_bytes()).hexdigest()
        if binding.get('proposal_sha256')!=h.PROPOSAL_SHA or binding.get('host_sha256')!=h.host_sha():
            raise ValueError('reviewed_code_or_proposal_changed')
        h.proposal()
        yield h
    finally:
        for k,v in old.items():setattr(h,k,v)


if __name__=='__main__':
    if not sys.argv[1:] or sys.argv[1:]==['--status']:
        from verdantrock_leads.lead_collection.acra_capture_host import next_trial_status
        print(json.dumps(next_trial_status()))
        raise SystemExit(0)
    if sys.argv[1:] in (['--execute'],['--child']):
        from verdantrock_leads.multi_source.types import ProviderError
        raise ProviderError('worker_execution_required')
    with trial_context() as host:
        if sys.argv[1:]==['--child']:host.child(sys.stdin.read(129).strip())
        elif sys.argv[1:]==['--execute']:print(json.dumps(host.execute()))
        elif sys.argv[1:]==['--review-manifest']:print(json.dumps(host.pending_review_manifest()))
        elif not sys.argv[1:] or sys.argv[1:]==['--status']:print(json.dumps(host.status()))
        else:raise SystemExit('fixed_operation_only')
