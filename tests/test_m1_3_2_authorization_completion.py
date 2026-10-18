"""Offline authorization preparation; no real identity or external request."""
from datetime import datetime, timezone
import importlib.util
import json
import os
from pathlib import Path
import sqlite3
import warnings

import pytest


def helper():
    path = Path(__file__).resolve().parents[1] / 'scripts/m1_3_2_finalize_authorization.py'
    assert path.is_file(), 'The offline, fixed-ID completion helper is missing'
    spec = importlib.util.spec_from_file_location('m132_completion', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


NOW = datetime(2026, 10, 17, 8, tzinfo=timezone.utc)


def draft(m):
    return dict(task='m1_3_2', authorization_id=m.AUTHORIZATION_ID, actor=None,
                reference='Approved by user on 2026-10-16; fixture only',
                approved_at=None, expires_at=None, scope_hash=m.SCOPE,
                allow_canonical_audit_writes=True, approve_http_entity_body_metric=True,
                daily_http_limit=24, approve_daily_http_limit_override=True,
                approve_technical_metadata=True, approve_potentially_sensitive_footer=True,
                synthetic=False)


def attestation():
    return dict(actor='Synthetic operator PRIVATE', identity_basis='SELF',
                delegation_reference=None, network_reference='Synthetic network permission PRIVATE',
                deadline_confirmed=True, confirmation=True)


def test_python_json_preserves_both_proxy_keys_and_rejects_exact_duplicates(tmp_path):
    m = helper(); path = tmp_path / 'preflight.json'
    path.write_text('{"HTTP_PROXY": false, "http_proxy": true}', encoding='utf-8')
    assert m.read_json(path) == {'HTTP_PROXY': False, 'http_proxy': True}
    path.write_text('{"same":1,"same":2}', encoding='utf-8')
    with pytest.raises(m.CompletionError): m.read_json(path)


def test_hidden_input_cannot_fall_back_to_echo(monkeypatch):
    m = helper()
    def unsafe_fallback(prompt):
        warnings.warn('Cannot disable echo', m.getpass.GetPassWarning)
        raise AssertionError('Echoing fallback must never be reached')
    monkeypatch.setattr(m.getpass, 'getpass', unsafe_fallback)
    with pytest.raises(m.CompletionError, match='private_input_unavailable'):
        m.private_input('Synthetic input prompt')


def test_fixed_id_confirmation_time_and_original_date_are_separate():
    m = helper(); value, receipt = m.build_approval(draft(m), attestation(), NOW)
    assert value.authorization_id == m.AUTHORIZATION_ID
    assert value.approved_at == NOW
    assert value.expires_at.isoformat() == '2026-10-23T00:00:00+08:00'
    assert receipt['original_approval_date'] == '2026-10-16'
    assert receipt['original_approval_exact_timestamp'] is None
    assert receipt['confirmed_at'] == NOW.isoformat()
    assert not receipt['business_rights_granted']
    assert receipt['execution_id'] is None


@pytest.mark.parametrize('field,value', [
    ('authorization_id', 'm1_3_2_00000000-0000-0000-0000-000000000000'),
    ('scope_hash', '0' * 64), ('daily_http_limit', 25),
    ('approve_technical_metadata', False), ('synthetic', True), ('actor', 'already completed'),
])
def test_cannot_mutate_fixed_id_scope_or_approved_boundaries(field, value):
    m = helper(); data = draft(m); data[field] = value
    with pytest.raises(m.CompletionError): m.build_approval(data, attestation(), NOW)


@pytest.mark.parametrize('change', [
    {'actor': ''}, {'network_reference': ''}, {'confirmation': False},
    {'deadline_confirmed': False}, {'identity_basis': 'DELEGATED', 'delegation_reference': None},
])
def test_missing_explicit_human_confirmations_refused(change):
    m = helper(); answers = attestation(); answers.update(change)
    with pytest.raises(m.CompletionError): m.build_approval(draft(m), answers, NOW)


def test_expiry_is_fixed_not_seven_more_days_from_completion():
    m = helper()
    with pytest.raises(m.CompletionError):
        m.build_approval(draft(m), attestation(), datetime(2026, 10, 23, tzinfo=timezone.utc))


def test_isolated_completion_is_exclusive_private_and_does_not_change_databases(tmp_path, monkeypatch):
    m = helper(); folder = tmp_path / m.REVIEW_DIRECTORY
    folder.mkdir(parents=True); source = folder / 'authorization.draft.json'
    source.write_text(json.dumps(draft(m)), encoding='utf-8'); original = source.read_bytes()
    for name in m.DATABASES:
        with sqlite3.connect(tmp_path/'data'/name) as con:
            con.execute('CREATE TABLE alembic_version(version_num TEXT)')
            con.execute("INSERT INTO alembic_version VALUES ('fixture')")
            if name == 'leads.sqlite3':
                con.execute('CREATE TABLE provider_runs(id TEXT,parameters_json TEXT)')
                con.execute('CREATE TABLE provider_usage(provider TEXT,created_at TEXT)')
    real_preflight = m.preflight
    def local_preflight(root):
        result = real_preflight(root)
        result['environment']['network_permission'] = 'not_explicitly_prohibited'
        return result
    monkeypatch.setattr(m, 'preflight', local_preflight)
    from verdantrock_leads.multi_source.overture_controlled import budget
    class FrozenDateTime(datetime):
        @classmethod
        def now(cls, tz=None): return NOW.astimezone(tz) if tz else NOW.replace(tzinfo=None)
    monkeypatch.setattr(budget, 'datetime', FrozenDateTime)
    monkeypatch.setattr(m, 'git_ignored', lambda root, path: True)
    calls = []
    def protect(path):
        assert not list(path.iterdir()), 'private information must be written only AFTER ACL protection'
        calls.append(path)
        return 'fixture_acl_only'
    before = m.database_hashes(tmp_path)
    result = m.finalize(tmp_path, attestation(), NOW, protect=protect)
    assert calls and result['authorization_file_validated']
    assert result['allow_first_prepare'] is False  # human final review remains required
    assert m.database_hashes(tmp_path) == before
    assert source.read_bytes() == original
    final = folder / 'finalized' / 'approval.json'
    private = folder / 'finalized' / 'operator_receipt.json'
    assert json.loads(final.read_text(encoding='utf-8'))['authorization_id'] == m.AUTHORIZATION_ID
    assert 'PRIVATE' in private.read_text(encoding='utf-8')
    assert 'PRIVATE' not in json.dumps(result)
    safe = m.verify_local(tmp_path, NOW)
    assert safe['status'] == 'validated_pending_final_user_review'
    assert 'PRIVATE' not in json.dumps(safe)
    with pytest.raises(m.CompletionError): m.finalize(tmp_path, attestation(), NOW, protect=protect)
    changed = json.loads(final.read_text(encoding='utf-8')); changed['daily_http_limit'] = 5
    final.write_text(json.dumps(changed), encoding='utf-8')
    with pytest.raises(m.CompletionError, match='approval_boundaries_changed'): m.verify_local(tmp_path, NOW)


def test_acl_failure_stops_before_private_information_is_written(tmp_path):
    m = helper(); directory = tmp_path / 'private'
    directory.mkdir()
    # A nonexistent target must cause the real Windows ACL command to fail;
    # no fallback that writes unprotected identity information is permitted.
    if os.name == 'nt':
        with pytest.raises(m.CompletionError): m.protect_windows_directory(directory/'missing'/'child')
    else:
        with pytest.raises(m.CompletionError): m.protect_windows_directory(directory)
    assert not list(directory.iterdir())


@pytest.mark.skipif(os.name != 'nt', reason='Native Windows NTFS permission probe')
def test_real_windows_acl_applied_to_empty_isolated_directory(tmp_path):
    m = helper(); directory = tmp_path / 'ntfs_private'
    directory.mkdir()
    assert m.protect_windows_directory(directory) == 'ntfs_inheritance_removed_current_sid_and_system_only'
    (directory/'synthetic.txt').write_text('synthetic only', encoding='utf-8')
    assert (directory/'synthetic.txt').read_text(encoding='utf-8') == 'synthetic only'


def test_guides_no_longer_parse_json_with_powershell_case_insensitive_objects():
    root = Path(__file__).resolve().parents[1]
    for name in ['M1_3_2_LOCAL_POWERSHELL_GUIDE.md', 'M1_3_2_LIVE_AUTHORIZATION_HANDOFF.md']:
        assert '| ConvertFrom-Json' not in (root / name).read_text(encoding='utf-8')
