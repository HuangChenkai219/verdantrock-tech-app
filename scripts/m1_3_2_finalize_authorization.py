"""Offline, interactive completion of ONE existing approval; never Prepare/HTTP.

Private input is never echoed or placed in command-line arguments. Python JSON
keeps HTTP_PROXY and http_proxy distinct, including on Windows PowerShell 5.1.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timedelta, timezone
import getpass
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import sqlite3
import subprocess
import sys
import warnings

from verdantrock_leads.multi_source.overture_controlled.budget import ROOT
from verdantrock_leads.multi_source.overture_controlled.metadata import (
    MetadataApproval, MetadataCampaign, preflight,
)

AUTHORIZATION_ID = 'm1_3_2_91e7dfe6-bf4b-4c9d-8296-71be6dd63233'
SCOPE = '0ee4c26ea0b63e4001c917e4fc5083b8f411f5ab286a5ec702ed87de90338aab'
REVIEW_DIRECTORY = Path('data/diagnostics/m1_3_2_authorization_review_20261017')
DATABASES = ('leads.sqlite3', 'osm_leads.sqlite3', 'acra_tasks.sqlite3')
DEADLINE = datetime.fromisoformat('2026-10-23T00:00:00+08:00')
ORIGINAL_DATE = '2026-10-16'


class CompletionError(Exception):
    """Only fixed public codes leave this offline tool."""


def private_input(prompt: str) -> str:
    """Refuse input when the terminal cannot suppress echo; never fall back."""
    try:
        with warnings.catch_warnings():
            warnings.simplefilter('error', getpass.GetPassWarning)
            return getpass.getpass(prompt)
    except getpass.GetPassWarning:
        raise CompletionError('private_input_unavailable') from None


def read_json(path: Path) -> dict:
    """Bounded UTF-8 JSON: preserve key casing; reject actual duplicate keys."""
    def pairs(items):
        result = {}
        for key, value in items:
            if key in result:
                raise CompletionError('duplicate_json_key')
            result[key] = value
        return result
    with path.open('rb') as stream:
        raw = stream.read(1024 * 1024 + 1)
    if len(raw) > 1024 * 1024:
        raise CompletionError('file_limit')
    value = json.loads(raw.decode('utf-8-sig'), object_pairs_hook=pairs)
    if not isinstance(value, dict):
        raise CompletionError('invalid_json_structure')
    return value


def database_hashes(root: Path) -> dict:
    return {name: sha256((root/'data'/name).read_bytes()).hexdigest() for name in DATABASES}


def checked_state(root: Path, now: datetime) -> dict:
    """Original authority, mode=ro; no constructors, migrations or reservations."""
    pf = preflight(root)
    if pf['scope_hash'] != SCOPE:
        raise CompletionError('scope_changed')
    if any(d['integrity'] != 'ok' or d['foreign_key_errors'] for d in pf['databases'].values()):
        raise CompletionError('database_integrity_failed')
    with sqlite3.connect((root/'data/leads.sqlite3').resolve().as_uri()+'?mode=ro', uri=True) as con:
        con.execute('PRAGMA query_only=ON')
        if con.execute('SELECT 1 FROM provider_runs WHERE id=?', (MetadataCampaign.campaign_id,)).fetchone():
            raise CompletionError('campaign_already_registered')
        if con.execute('SELECT 1 FROM provider_runs WHERE instr(parameters_json,?)>0', (AUTHORIZATION_ID,)).fetchone():
            raise CompletionError('authorization_already_registered')
        daily = con.execute('SELECT count(*) FROM provider_usage WHERE provider=? AND substr(created_at,1,10)=?',
                            ('overture', now.astimezone(timezone.utc).date().isoformat())).fetchone()[0]
    return dict(preflight=pf, prior_daily_attempts=daily, daily_timezone='UTC',
                authority='data/leads.sqlite3:provider_runs+provider_usage',
                database_sha256=database_hashes(root))


def validate_draft(draft: dict) -> None:
    """Reject a changed or already completed input without inventing an actor."""
    expected = dict(task='m1_3_2', authorization_id=AUTHORIZATION_ID, scope_hash=SCOPE,
                    allow_canonical_audit_writes=True, approve_http_entity_body_metric=True,
                    daily_http_limit=24, approve_daily_http_limit_override=True,
                    approve_technical_metadata=True, approve_potentially_sensitive_footer=True, synthetic=False)
    if set(draft) != set(MetadataApproval.model_fields):
        raise CompletionError('draft_changed')
    for key, value in expected.items():
        if type(draft[key]) is not type(value) or draft[key] != value:
            raise CompletionError('draft_changed')
    if any(draft[k] is not None for k in ('actor', 'approved_at', 'expires_at')):
        raise CompletionError('draft_already_completed')


def build_approval(draft: dict, answers: dict, now: datetime) -> tuple[MetadataApproval, dict]:
    """Fill only missing identity/time; retain ID, approved boundaries and reference."""
    validate_draft(draft)
    if now.tzinfo is None or not datetime.fromisoformat('2026-10-16T00:00:00+08:00') <= now < DEADLINE:
        raise CompletionError('approval_window_expired')
    actor = answers.get('actor', '').strip()
    network = answers.get('network_reference', '').strip()
    basis = answers.get('identity_basis')
    delegation = answers.get('delegation_reference')
    if (not 1 <= len(actor) <= 100 or not 1 <= len(network) <= 1000 or
        any(ord(c) < 32 for c in actor + network) or basis not in {'SELF', 'DELEGATED'} or
        answers.get('confirmation') is not True or answers.get('deadline_confirmed') is not True or
        (basis == 'DELEGATED' and (not isinstance(delegation, str) or not delegation.strip() or len(delegation) > 1000))):
        raise CompletionError('operator_confirmation_missing')
    value = MetadataApproval.model_validate(dict(draft, actor=actor, approved_at=now, expires_at=DEADLINE))
    receipt = dict(authorization_id=AUTHORIZATION_ID, scope_hash=SCOPE, original_approval_date=ORIGINAL_DATE,
                   original_approval_timezone='Asia/Singapore', original_approval_exact_timestamp=None,
                   confirmed_at=now.isoformat(), approved_at_semantics='current_explicit_confirmation_of_prior_approval',
                   conservative_deadline_confirmed=True, expires_at=DEADLINE.isoformat(),
                   actor=actor, identity_basis=basis, delegation_reference=delegation if basis == 'DELEGATED' else None,
                   independent_terminal_network_permission_attestation=network,
                   attestation_is_not_independent_network_proof=True, business_rights_granted=False,
                   release=None, asset=None, rights_grant=None, execution_id=None, actual_http_requests=0,
                   prepare_performed=False, final_user_review_pending=True)
    return value, receipt


def git_ignored(root: Path, path: Path) -> bool:
    result = subprocess.run(['git', 'check-ignore', '-q', '--', str(path.relative_to(root))],
                            cwd=root, capture_output=True, check=False)
    return result.returncode == 0


def protect_windows_directory(path: Path) -> str:
    """Set a fresh directory's DACL before private content is written. Fail closed."""
    if os.name != 'nt':
        raise CompletionError('windows_acl_required')
    identity = subprocess.run(['whoami.exe', '/user', '/fo', 'csv', '/nh'], capture_output=True, check=False)
    match = re.search(rb'S-1-5-\d+(?:-\d+)+', identity.stdout)
    if identity.returncode or not match:
        raise CompletionError('windows_acl_failed')
    sid = match.group().decode('ascii')  # Used for ACL only, never as the human actor.
    result = subprocess.run(['icacls.exe', str(path), '/inheritance:r', '/grant:r',
                             f'*{sid}:(OI)(CI)F', '*S-1-5-18:(OI)(CI)F'], capture_output=True, check=False)
    if result.returncode:
        raise CompletionError('windows_acl_failed')
    return 'ntfs_inheritance_removed_current_sid_and_system_only'


def finalize(root: Path, answers: dict, now: datetime, *, protect=protect_windows_directory) -> dict:
    root = root.resolve()
    base = root/REVIEW_DIRECTORY
    if base.resolve() != base or not base.is_dir() or base.is_symlink():
        raise CompletionError('draft_path_invalid')
    source = base/'authorization.draft.json'
    if source.is_symlink():
        raise CompletionError('draft_path_invalid')
    output = base/'finalized'
    if output.exists():
        raise CompletionError('completion_exists_do_not_reissue')
    original = source.read_bytes()
    value, receipt = build_approval(read_json(source), answers, now)
    MetadataCampaign.check_approval(value)
    state = checked_state(root, now)
    if state['preflight']['environment']['network_permission'] == 'prohibited':
        raise CompletionError('network_environment_prohibited')
    if state['prior_daily_attempts'] >= 24:
        raise CompletionError('daily_quota_unavailable')
    if not git_ignored(root, output/'approval.json'):
        raise CompletionError('private_directory_not_git_ignored')
    output.mkdir()  # Exclusive, no overwrite/recovery/reissue path.
    acl = protect(output)
    receipt.update(acl=acl, draft_sha256=sha256(original).hexdigest(), authority=state['authority'],
                   database_sha256_before=state['database_sha256'], daily_timezone='UTC',
                   prior_daily_attempts=state['prior_daily_attempts'])
    if source.read_bytes() != original or database_hashes(root) != state['database_sha256']:
        raise CompletionError('protected_data_changed')
    for name, content in [('operator_receipt.json', receipt), ('preflight.json', state['preflight']),
                          ('approval.json', value.model_dump(mode='json'))]:
        with (output/name).open('x', encoding='utf-8') as stream:
            json.dump(content, stream, ensure_ascii=False, indent=2)
    if database_hashes(root) != state['database_sha256']:
        raise CompletionError('protected_data_changed')
    return dict(status='completed_offline_pending_user_review', authorization_file_validated=True,
                authorization_id=AUTHORIZATION_ID, scope_hash=SCOPE, original_approval_date=ORIGINAL_DATE,
                expires_at=DEADLINE.isoformat(), allow_first_prepare=False, actual_http_requests=0,
                databases_unchanged=True, daily_timezone='UTC', prior_daily_attempts=state['prior_daily_attempts'])


def verify_local(root: Path, now: datetime) -> dict:
    source = root/REVIEW_DIRECTORY/'authorization.draft.json'
    draft = read_json(source)
    validate_draft(draft)
    state = checked_state(root, now)
    output = root/REVIEW_DIRECTORY/'finalized'
    result = dict(status='awaiting_local_operator_completion', authorization_id=AUTHORIZATION_ID,
                  scope_hash=SCOPE, actual_http_requests=0, allow_first_prepare=False,
                  authorization_file_validated=False,
                  network_permission=state['preflight']['environment']['network_permission'],
                  daily_timezone='UTC', prior_daily_attempts=state['prior_daily_attempts'],
                  snapshot_daily_remaining=max(0, 24-state['prior_daily_attempts']), quota_reserved=False,
                  database_integrity='ok', foreign_key_errors=0)
    if output.exists():
        value = MetadataApproval.model_validate(read_json(output/'approval.json'))
        MetadataCampaign.check_approval(value)
        receipt = read_json(output/'operator_receipt.json')
        original = (root/REVIEW_DIRECTORY/'authorization.draft.json').read_bytes()
        immutable = set(draft) - {'actor', 'approved_at', 'expires_at'}
        if any(value.model_dump(mode='json')[key] != draft[key] for key in immutable):
            raise CompletionError('approval_boundaries_changed')
        if (value.authorization_id != AUTHORIZATION_ID or receipt['authorization_id'] != AUTHORIZATION_ID or
            receipt['scope_hash'] != SCOPE or receipt['draft_sha256'] != sha256(original).hexdigest() or
            database_hashes(root) != receipt['database_sha256_before'] or
            value.actor != receipt['actor'] or value.approved_at.isoformat() != receipt['confirmed_at'] or
            value.expires_at != DEADLINE or receipt['original_approval_date'] != ORIGINAL_DATE or
            receipt['conservative_deadline_confirmed'] is not True or
            not receipt['independent_terminal_network_permission_attestation']):
            raise CompletionError('completion_receipt_mismatch')
        result.update(status='validated_pending_final_user_review', authorization_file_validated=True,
                      conservative_deadline=DEADLINE.isoformat())
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('stage', choices=['check', 'complete', 'verify'])
    args = parser.parse_args()
    try:
        if args.stage != 'complete':
            result = verify_local(ROOT, datetime.now(timezone.utc))
        else:
            if not sys.stdin.isatty():
                raise CompletionError('interactive_operator_required')
            print('OFFLINE ONLY. No Prepare, no HTTP. Keep the existing approval ID.')
            actor = private_input('Actual operator name/company identifier (hidden): ')
            basis = input('User themself: SELF; expressly authorized delegate: DELEGATED: ').strip()
            delegation = private_input('Reference to explicit delegation (hidden): ') if basis == 'DELEGATED' else None
            network = private_input('Reference confirming this independent Windows terminal is permitted official HTTPS egress (hidden): ')
            deadline = input('Confirm fixed cutoff 2026-10-23 00:00:00+08:00 by typing ACCEPT-CUTOFF: ').strip()
            confirm = input('Confirm your entered identity and network authority, and record confirmation NOW, not 2026-10-16; type CONFIRM-M132: ').strip()
            answers = dict(actor=actor, identity_basis=basis, delegation_reference=delegation,
                           network_reference=network, deadline_confirmed=deadline == 'ACCEPT-CUTOFF',
                           confirmation=confirm == 'CONFIRM-M132')
            result = finalize(ROOT, answers, datetime.now(timezone.utc))
        print(json.dumps(result, ensure_ascii=True, indent=2))
        return 0
    except (KeyboardInterrupt, EOFError):
        print(json.dumps(dict(error_code='operator_cancelled', actual_http_requests=0)))
        return 2
    except CompletionError as error:
        print(json.dumps(dict(error_code=str(error), actual_http_requests=0, allow_first_prepare=False)))
        return 2
    except Exception:
        print(json.dumps(dict(error_code='offline_validation_failed', actual_http_requests=0, allow_first_prepare=False)))
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
