"""Task 5.2.11: one B Metadata attempt from an independently approved environment.

Reuse the existing transport, policy gate, one-shot ledger and schema validation.
This entry cannot consume Task 5.2.10 plans or launch enterprise downloads.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from verdantrock_leads.b2b_sources.acra.metadata_diagnostic import (
    _write, execute_metadata_diagnostic, metadata_plan, new_authorization,
    validate_authorization,
)
from verdantrock_leads.b2b_sources.acra.network_environment import environment_snapshot

ROOT = Path(__file__).resolve().parents[1] / 'data/diagnostics/task5_2_11'
TASK = '5.2.11'
REFERENCE = ('Explicit user Task5.2.11 approval: at most one official B Dataset Metadata GET, '
             'only from a separately confirmed permitted outbound HTTPS environment; '
             'no retry, initiate, poll, CSV, other providers or batch.')


def preflight() -> dict:
    """No network or formal database access; an absent ban is not permission."""
    return dict(task=TASK, stage='offline_preflight', environment=environment_snapshot(),
                plan=metadata_plan(), actual_requests=0, databases_modified=False)


def prepare() -> dict:
    """Create a fresh, exclusive 24-hour plan; never refresh or consume an old grant."""
    if any((ROOT / p).exists() for p in ('authorization_plan.json', 'claimed.json', 'call.json')):
        raise ValueError('metadata_trial_already_prepared')
    auth = new_authorization(reference=REFERENCE, task='5_2_11')
    ROOT.mkdir(parents=True, exist_ok=True)
    value = dict(task=TASK, planning_only=True, authorization=auth.model_dump(mode='json'),
                 plan=metadata_plan(), preflight=preflight())
    _write(ROOT / 'authorization_plan.json', value, exclusive=True)
    return dict(task=TASK, stage='prepared_offline_only', authorization_id=auth.authorization_id,
                execution_id=str(auth.execution_id), operation_id=str(auth.operation_id),
                request_id=str(auth.request_id), valid_until=auth.valid_until.isoformat(),
                actual_requests=0)


def execute(*, environment_authorized: bool = False) -> dict:
    """Check this task identity before delegating to the existing one-shot executor."""
    from verdantrock_leads.multi_source.types import ProviderError
    raise ProviderError('worker_execution_required')
    if (ROOT / 'claimed.json').exists() or (ROOT / 'call.json').exists():
        raise ValueError('metadata_trial_already_claimed')
    value = json.loads((ROOT / 'authorization_plan.json').read_text(encoding='utf-8'))
    if value.get('task') != TASK or not value.get('planning_only') or value.get('plan') != metadata_plan():
        raise ValueError('metadata_authorization_scope')
    auth = validate_authorization(value['authorization'])
    if not auth.authorization_id.startswith('acra_network_task5_2_11_'):
        raise ValueError('metadata_authorization_scope')
    result = execute_metadata_diagnostic(auth, ROOT,
        explicitly_authorized_environment=environment_authorized)
    if result['actual_requests'] == 0:
        _write(ROOT / 'blocked_preflight.json', result)
    return result


def verify() -> dict:
    """Read the local receipt only; reserved attempts stay consumed after interruption."""
    call = json.loads((ROOT / 'call.json').read_text(encoding='utf-8')) if (ROOT / 'call.json').exists() else None
    result = json.loads((ROOT / 'result.json').read_text(encoding='utf-8')) if (ROOT / 'result.json').exists() else None
    return dict(task=TASK, stage='offline_verify', actual_requests=1 if call else 0,
                claimed=(ROOT / 'claimed.json').exists(), call=call, result=result,
                databases_modified=False)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('stage', choices=['preflight', 'prepare', 'execute', 'verify'])
    parser.add_argument('--environment-authorized', action='store_true',
        help='Affirm separately confirmed outbound HTTPS permission; never overrides a sandbox ban.')
    args = parser.parse_args(argv)
    try:
        result = (preflight() if args.stage == 'preflight' else prepare() if args.stage == 'prepare'
                  else execute(environment_authorized=args.environment_authorized) if args.stage == 'execute' else verify())
        print(json.dumps(result, ensure_ascii=False, indent=2))
        if args.stage == 'preflight' and result['environment']['network_permission'] == 'prohibited':
            return 2
        return 2 if result.get('status') in {'blocked_environment', 'environment_permission_unconfirmed', 'failed', 'cancelled'} else 0
    except (ValueError, OSError):
        # A local failure after claiming cannot prove that no HTTP was attempted.
        print(json.dumps(dict(task=TASK, status='stopped',
                              error_code='metadata_preflight_or_local_error', actual_requests=None)))
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
