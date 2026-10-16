"""Task 5.2.11 CLI isolation; all external transport is synthetic."""
import importlib.util
import json
from pathlib import Path

import pytest


def entry(tmp_path, monkeypatch):
    script = Path('scripts/task5_2_11_metadata_trial.py')
    assert script.is_file(), 'new task needs its own one-shot CLI entry'
    spec = importlib.util.spec_from_file_location('trial5211', script)
    value = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(value)
    monkeypatch.setattr(value, 'ROOT', tmp_path)
    return value


def test_new_grant_has_task11_identity_and_old_default_stays_compatible():
    from verdantrock_leads.b2b_sources.acra.metadata_diagnostic import new_authorization, validate_authorization
    old = new_authorization(reference='Synthetic old task approval')
    new = new_authorization(reference='Synthetic new task approval', task='5_2_11')
    assert old.authorization_id.startswith('acra_network_task5_2_10_')
    assert new.authorization_id.startswith('acra_network_task5_2_11_')
    assert new.execution_id != old.execution_id and new.request_id != old.request_id
    assert validate_authorization(new).maximum_requests == 1
    with pytest.raises(ValueError):
        new_authorization(reference='Synthetic unknown task approval', task='5_2_12')


def test_prepare_new_plan_only_and_refuse_overwrite(tmp_path, monkeypatch):
    cli = entry(tmp_path, monkeypatch)
    result = cli.prepare()
    assert result['actual_requests'] == 0
    value = json.loads((tmp_path / 'authorization_plan.json').read_text())
    assert value['task'] == '5.2.11'
    assert value['authorization']['authorization_id'].startswith('acra_network_task5_2_11_')
    assert value['plan']['maximum_requests'] == 1 and value['plan']['csv_downloads'] == 0
    before = (tmp_path / 'authorization_plan.json').read_bytes()
    with pytest.raises(ValueError):
        cli.prepare()
    assert (tmp_path / 'authorization_plan.json').read_bytes() == before
    assert not (tmp_path / 'call.json').exists()


def test_old_task10_authorization_rejected_before_claim(tmp_path, monkeypatch):
    from verdantrock_leads.b2b_sources.acra.metadata_diagnostic import new_authorization
    cli = entry(tmp_path, monkeypatch)
    cli.prepare()
    path = tmp_path / 'authorization_plan.json'
    value = json.loads(path.read_text())
    value['authorization'] = new_authorization(reference='Synthetic historical unused approval').model_dump(mode='json')
    path.write_text(json.dumps(value))
    with pytest.raises(ValueError):
        cli.execute(environment_authorized=True)
    assert not (tmp_path / 'claimed.json').exists() and not (tmp_path / 'call.json').exists()


def test_sandbox_ban_cannot_be_overridden_in_new_entry(tmp_path, monkeypatch, capsys):
    cli = entry(tmp_path, monkeypatch)
    monkeypatch.setenv('CODEX_SANDBOX_NETWORK_DISABLED', '1')
    cli.prepare()
    before = (tmp_path / 'authorization_plan.json').read_bytes()
    assert cli.main(['execute', '--environment-authorized']) == 2
    result = json.loads(capsys.readouterr().out)
    assert result['error_code'] == 'network_environment_prohibited'
    assert result['actual_requests'] == 0
    assert cli.verify()['actual_requests'] == 0
    assert (tmp_path / 'authorization_plan.json').read_bytes() == before
    assert not (tmp_path / 'claimed.json').exists()


def test_expired_plan_stops_without_refresh_or_claim(tmp_path, monkeypatch):
    from datetime import datetime, timedelta, timezone
    cli = entry(tmp_path, monkeypatch)
    cli.prepare()
    path = tmp_path / 'authorization_plan.json'
    value = json.loads(path.read_text())
    value['authorization']['issued_at'] = (datetime.now(timezone.utc) - timedelta(days=2)).isoformat()
    value['authorization']['valid_until'] = (datetime.now(timezone.utc) - timedelta(days=1)).isoformat()
    path.write_text(json.dumps(value))
    before = path.read_bytes()
    with pytest.raises(ValueError):
        cli.execute(environment_authorized=True)
    assert path.read_bytes() == before and not (tmp_path / 'claimed.json').exists()


def test_altered_scope_stops_before_request(tmp_path, monkeypatch):
    cli = entry(tmp_path, monkeypatch)
    cli.prepare()
    path = tmp_path / 'authorization_plan.json'
    value = json.loads(path.read_text())
    value['plan']['maximum_requests'] = 2
    path.write_text(json.dumps(value))
    with pytest.raises(ValueError):
        cli.execute(environment_authorized=True)
    assert not (tmp_path / 'call.json').exists()


def test_one_synthetic_response_is_durable_and_cannot_be_repeated(tmp_path, monkeypatch, capsys):
    from verdantrock_leads.b2b_sources.acra.metadata_diagnostic import execute_metadata_diagnostic
    from test_task5_2_10_metadata_trial import b_metadata
    from test_task5_2_4_filtered_transport import Response, Transport
    cli = entry(tmp_path, monkeypatch)
    cli.prepare()
    transport = Transport(Response(200, json.dumps(b_metadata()).encode()))
    def synthetic_execute(auth, root, **kwargs):
        return execute_metadata_diagnostic(auth, root, session=transport, synthetic=True,
            explicitly_authorized_environment=True, environ={})
    monkeypatch.setattr(cli, 'execute_metadata_diagnostic', synthetic_execute)
    assert cli.main(['execute', '--environment-authorized']) == 0
    result = json.loads(capsys.readouterr().out)
    assert result['synthetic'] is True and result['metadata_connectivity_passed'] is True
    before = {p.name: p.read_bytes() for p in tmp_path.iterdir()}
    assert cli.main(['execute', '--environment-authorized']) == 2
    assert {p.name: p.read_bytes() for p in tmp_path.iterdir()} == before
    assert cli.verify()['actual_requests'] == 1
    assert cli.verify()['call']['operation'] == 'metadata'


def test_preflight_nonzero_exit_blocks_powershell_without_json_parsing(tmp_path, monkeypatch, capsys):
    cli = entry(tmp_path, monkeypatch)
    monkeypatch.setenv('CODEX_SANDBOX_NETWORK_DISABLED', '1')
    assert cli.main(['preflight']) == 2
    result = json.loads(capsys.readouterr().out)
    assert result['environment']['network_permission'] == 'prohibited'
    assert list(tmp_path.iterdir()) == []


def test_preflight_without_ban_does_not_claim_environment_permission(tmp_path, monkeypatch, capsys):
    cli = entry(tmp_path, monkeypatch)
    for name in ('CODEX_SANDBOX_NETWORK_DISABLED', 'CODEX_NETWORK_ACCESS', 'SANDBOX_NETWORK_ACCESS'):
        monkeypatch.delenv(name, raising=False)
    assert cli.main(['preflight']) == 0
    result = json.loads(capsys.readouterr().out)
    assert result['environment']['network_permission'] == 'unconfirmed'
    assert result['actual_requests'] == 0 and list(tmp_path.iterdir()) == []
