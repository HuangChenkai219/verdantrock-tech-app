"""Read-only, pinned D10 incident projection; never an execution authority.

The trusted server owns this path. No API URL, file path, role or grant input.
Pins deliberately describe one historical trial, not arbitrary future evidence.
"""
from pathlib import Path
from hashlib import sha256
import json

ROOT=Path(__file__).resolve().parents[3]
EVIDENCE=ROOT/'desktop/evidence/d10_trial'
PROPOSAL=ROOT/'desktop/evidence/d10/request-proposal.json'
PROPOSAL_SHA='797b257b676729b042787ec06cf84b78713f591f2ce22031e98f10d51d346f0a'
PINS={
    'intent.json':'b45c12de5294a74fa59e2d4d93cc2a2f1d9388e6e11a5aa83d2a062efb571f5b',
    'attempt-consumed.json':'4b4dbb35ad43de35d2143f6c89816c16e008c4a04737dfb7cbbce25bfe345f97',
    'request-result.json':'21f2caf6f6e7a874f4d424d37b0a574cf8aed1711907ebee0d1bc9017f2a64ea',
    'integrity.json':'66ae2102e688d4d331744de53dd3938cb4a8348366b587fbf93903d3ff1e23cd',
}


def trial_status(evidence=None,proposal_path=None):
    path=Path(evidence) if evidence is not None else EVIDENCE
    rows={}
    try:
        if path.is_symlink():raise ValueError('trial_evidence_unavailable')
        for name,digest in PINS.items():
            file=path/name
            if file.is_symlink() or not file.is_file() or file.stat().st_nlink!=1 or file.stat().st_size>16384:
                raise ValueError('trial_evidence_unavailable')
            raw=file.read_bytes()
            if sha256(raw).hexdigest()!=digest:raise ValueError('trial_evidence_changed')
            rows[name]=json.loads(raw)
        file=Path(proposal_path) if proposal_path is not None else PROPOSAL
        if file.is_symlink() or not file.is_file() or file.stat().st_nlink!=1 or file.stat().st_size>16384:
            raise ValueError('trial_evidence_unavailable')
        raw=file.read_bytes()
        if sha256(raw).hexdigest()!=PROPOSAL_SHA:raise ValueError('trial_evidence_changed')
        proposal=json.loads(raw)
    except (OSError,ValueError):raise ValueError('trial_evidence_unavailable') from None
    intent,attempt,result,integrity=(rows[n] for n in PINS)
    if (intent['query_sha256']!=attempt['query_sha256'] or intent['query_sha256']!=proposal['query_sha256']
        or sha256(proposal['query'].encode()).hexdigest()!=intent['query_sha256']
        or intent['bbox']!=proposal['scope']['bbox'] or result['status']!='wall_timeout_stopped'
        or result['request_attempts']!=attempt['attempts'] or not integrity['no_worker_publication_or_ingress']):
        raise ValueError('trial_evidence_unavailable')
    return dict(proposal,status='ATTEMPT_CONSUMED_TIMEOUT',attempts=attempt['attempts'],timeout_seconds=35,
        response_verified=False,request_sent=result['request_sent'],objects=result['objects'],response_bytes=None,
        authorization_consumed=True,new_authorization_required=True,package_generated=False,worker_ingested=False,
        ingested_count=0,duplicate_count=None,pending_review_count=None,current_execution_enabled=False,
        approval_valid_from=intent['valid_from'],approval_valid_until=intent['valid_until'],
        attempt_started=attempt['started'],last_proven_stage='attempt_consumed_before_https',
        timeout_stage='unknown_dns_tcp_tls_send_wait_or_read',evidence_verified=True,
        state_basis='sha256_pinned_historical_proposal_intent_attempt_result_and_integrity',
        execution_window='Historical D10 window; authorization consumed. No retry or active execution authority.',
        production_authorized=False,network_requests_by_status_read=0,
        limitations='No phase journal existed in D10. No HTTP status, object count or new source ingestion is verified. This one-off authorization is consumed regardless of clock expiry.')
