"""New batch entry boundaries; no real network or formal database writes."""
import importlib.util
from pathlib import Path

import pytest
from test_task5_2_9_versions import authorization


def module(tmp_path, monkeypatch):
    monkeypatch.syspath_prepend(str(Path('scripts').resolve()))
    script = Path('scripts/task5_2_12_batch_trial.py')
    assert script.is_file(), 'new batch must not consume the old trial paths'
    spec = importlib.util.spec_from_file_location('trial5212', script)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    for key, name in [('BASE','baseline.json'),('GUARD','claimed.json'),('RESULT','result.json'),('FINAL','integrity.json')]:
        monkeypatch.setattr(m.runner, key, tmp_path / name)
    return m


def test_plan_is_fixed_unapproved_and_does_not_bind_historical_version(tmp_path, monkeypatch):
    m = module(tmp_path, monkeypatch)
    p, again = m.plan(), m.plan()
    assert p['authorization_granted'] is False and p['actual_requests'] == 0
    assert p['fixed_scope_hash'] == again['fixed_scope_hash']
    assert [(t['shard'], t['side'], t['code']) for t in p['tasks']] == [
        ('B','primary','23951'),('A','secondary','23951'),('C','primary','23959')]
    assert all(t['source_version'] is None and t['task_id'] is None for t in p['tasks'])
    assert p['limits'] == dict(http_requests=18, polls=6, polls_per_task=2,
        bytes_per_file=2097152, total_file_bytes=6291456, rows_per_task=20, total_rows=60)
    assert len(p['columns']) == 9 and list(tmp_path.iterdir()) == []


def test_prepare_requires_separate_approval_before_legacy_writes(tmp_path, monkeypatch, capsys):
    m = module(tmp_path, monkeypatch)
    assert m.main(['prepare']) == 2
    assert 'batch_approval_required' in capsys.readouterr().out
    assert list(tmp_path.iterdir()) == []


def test_sandbox_cannot_be_overridden_by_both_confirmation_flags(tmp_path, monkeypatch, capsys):
    m = module(tmp_path, monkeypatch)
    monkeypatch.setenv('CODEX_SANDBOX_NETWORK_DISABLED','1')
    assert m.main(['prepare','--batch-authorized','--environment-authorized']) == 2
    assert 'network_environment_prohibited' in capsys.readouterr().out
    assert list(tmp_path.iterdir()) == []


def test_approval_without_environment_confirmation_does_not_prepare(tmp_path, monkeypatch, capsys):
    m = module(tmp_path, monkeypatch)
    for name in ('CODEX_SANDBOX_NETWORK_DISABLED','CODEX_NETWORK_ACCESS','SANDBOX_NETWORK_ACCESS'):
        monkeypatch.delenv(name, raising=False)
    assert m.main(['prepare','--batch-authorized']) == 2
    assert 'network_environment_unconfirmed' in capsys.readouterr().out
    assert list(tmp_path.iterdir()) == []


def test_old_grant_and_changed_budget_cannot_enter_new_batch(tmp_path, monkeypatch):
    m = module(tmp_path, monkeypatch)
    old = authorization()
    with pytest.raises(ValueError):
        m.validate_new_authorization(old)
    new = {**old, 'authorization_id':'acra_batch_task5_2_12_00000000-0000-0000-0000-000000000001'}
    assert m.validate_new_authorization(new).maximum_requests == 18
    with pytest.raises(ValueError):
        m.validate_new_authorization({**new,'maximum_requests':19})
    with pytest.raises(ValueError):
        m.validate_new_authorization({**new,'maximum_polls_per_task':3})


def test_claimed_batch_stops_without_replanning_or_reauthorizing(tmp_path, monkeypatch, capsys):
    m = module(tmp_path, monkeypatch)
    m.runner.GUARD.write_text('{}')
    before = m.runner.GUARD.read_bytes()
    assert m.main(['execute','--batch-authorized','--environment-authorized']) == 2
    assert 'trial_already_claimed' in capsys.readouterr().out
    assert m.runner.GUARD.read_bytes() == before and len(list(tmp_path.iterdir())) == 1


def test_readonly_verify_before_prepare_does_not_create_any_state(tmp_path, monkeypatch):
    m = module(tmp_path, monkeypatch)
    result = m.verify()
    assert result['prepared'] is False and result['actual_requests'] == 0
    assert result['databases_modified'] is False and list(tmp_path.iterdir()) == []


def test_new_runner_does_not_mutate_task9_module_global_paths(tmp_path, monkeypatch):
    monkeypatch.syspath_prepend(str(Path('scripts').resolve()))
    import task5_2_9_version_trial as historical
    before = (historical.BASE, historical.GUARD, historical.RESULT)
    m = module(tmp_path, monkeypatch)
    assert before == (historical.BASE,historical.GUARD,historical.RESULT)
    assert m.runner.BASE != historical.BASE
    assert historical.AUTH_PREFIX == 'acra_batch_task5_2_9_'
    assert m.runner.AUTH_PREFIX == 'acra_batch_task5_2_12_'
    assert historical.REQUIRE_B_DISABLED is True and m.runner.REQUIRE_B_DISABLED is False
    assert historical.INITIALIZE_STORE is True and m.runner.INITIALIZE_STORE is False
