"""Offline preflight plus a guarded one-shot Metadata entry; never a batch runner."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from verdantrock_leads.b2b_sources.acra.metadata_diagnostic import (
    new_authorization, metadata_plan, execute_metadata_diagnostic, _write,
)
from verdantrock_leads.b2b_sources.acra.network_environment import environment_snapshot

ROOT = Path('data/diagnostics/task5_2_10')


def preflight() -> dict:
    return dict(stage='offline_preflight', environment=environment_snapshot(),
                plan=metadata_plan(), network_requests=0, databases_modified=False)


def prepare() -> dict:
    """An unused authorization plan only; no claim, call reservation or DB writes."""
    if (ROOT / 'authorization_plan.json').exists() or (ROOT / 'claimed.json').exists():
        raise ValueError('metadata_trial_already_prepared')
    auth = new_authorization(reference='Explicit user Task5.2.10 approval: at most one B Metadata GET; '
        'no retry, initiate, poll, CSV, other providers or batch. Execution environment must permit network.')
    ROOT.mkdir(parents=True, exist_ok=True)
    value = dict(planning_only=True, authorization=auth.model_dump(mode='json'),
                 plan=metadata_plan(), preflight=preflight())
    _write(ROOT / 'authorization_plan.json', value, exclusive=True)
    return dict(stage='prepared_offline_only', authorization_id=auth.authorization_id,
        execution_id=str(auth.execution_id), operation_id=str(auth.operation_id),
        request_id=str(auth.request_id), network_requests=0,
        environment_permission=value['preflight']['environment']['network_permission'])


def execute(*, environment_authorized=False) -> dict:
    from verdantrock_leads.multi_source.types import ProviderError
    raise ProviderError('worker_execution_required')
    if (ROOT / 'claimed.json').exists():
        raise ValueError('metadata_trial_already_claimed')
    value = json.loads((ROOT / 'authorization_plan.json').read_text(encoding='utf-8'))
    if not value.get('planning_only') or value['plan'] != metadata_plan():
        raise ValueError('metadata_authorization_scope')
    result = execute_metadata_diagnostic(value['authorization'], ROOT,
        explicitly_authorized_environment=environment_authorized)
    if result['actual_requests'] == 0:
        _write(ROOT / 'blocked_preflight.json', result)
    return result


def verify() -> dict:
    call = json.loads((ROOT / 'call.json').read_text(encoding='utf-8')) if (ROOT / 'call.json').exists() else None
    return dict(stage='offline_verify', actual_requests=1 if call else 0,
                claimed=(ROOT / 'claimed.json').exists(), call=call, databases_modified=False)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('stage', choices=['preflight', 'prepare', 'execute', 'verify'])
    parser.add_argument('--environment-authorized', action='store_true',
        help='Affirm separately confirmed execution permission; NEVER overrides sandbox prohibitions.')
    args = parser.parse_args(argv)
    try:
        result = (preflight() if args.stage == 'preflight' else prepare() if args.stage == 'prepare'
                  else execute(environment_authorized=args.environment_authorized) if args.stage == 'execute' else verify())
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 2 if result.get('status') in {'blocked_environment', 'environment_permission_unconfirmed', 'failed'} else 0
    except (ValueError, OSError):
        # A local write/read failure does not prove zero external attempts.
        print(json.dumps(dict(status='stopped', error_code='metadata_preflight_or_local_error',
                              actual_requests=None)))
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
