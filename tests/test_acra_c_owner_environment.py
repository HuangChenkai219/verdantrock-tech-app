from datetime import datetime, timedelta, timezone
import sqlite3
from uuid import uuid4

import pytest

from test_owner_dev_bootstrap import dev_owner, workspace


def seed_authority(directory):
    path = directory / 'worker.sqlite3'
    with sqlite3.connect(path) as con:
        con.execute('CREATE TABLE worker_meta(key TEXT PRIMARY KEY,value TEXT)')
        con.executemany('INSERT INTO worker_meta VALUES(?,?)', [('mode', 'isolated_only'),
                        ('authority_id', str(uuid4())), ('authority_path', str(path))])


def configure_expired_owner(workspace, monkeypatch):
    import d4_workspaces as ws
    from verdantrock_leads.management.service import digest

    directory, service, employees, _ = workspace
    seed_authority(directory)
    config_file = directory / 'desktop-connection.json'
    config = ws.read_json(config_file)
    config.update(dev_owner(monkeypatch)(directory).session(config))
    config['expires_at'] = (datetime.now(timezone.utc) - timedelta(seconds=10)).isoformat()
    with service.connect(True) as con:
        con.execute('UPDATE sessions SET expires_at=? WHERE token_hash=?',
                    (config['expires_at'], digest(config['token'])))
    ws.atomic_json(config_file, config)
    return directory, service, employees, config


def bootstrap_isolated_launcher(monkeypatch):
    import dev_acra_c_environment as environment

    monkeypatch.setattr(environment, 'check_artifact', lambda: {})
    monkeypatch.setattr(environment, 'existing_dev_window', lambda *args: False)
    monkeypatch.setattr(environment.workspaces, 'foreign_running', lambda _: False)
    return environment


def test_recovery_appends_session_without_touching_history(workspace, monkeypatch):
    environment = bootstrap_isolated_launcher(monkeypatch)
    directory, service, employees, config = configure_expired_owner(workspace, monkeypatch)
    with service.connect() as con:
        old_sessions = {tuple(row) for row in con.execute('SELECT * FROM sessions')}
        old_owner = [tuple(row) for row in con.execute('SELECT * FROM objects')]
    rec = environment.recover_owner_session()
    new = environment.validate_local(directory)
    assert rec['status'] == 'RECOVERED' and rec['owner_id'] == employees['admin']
    assert rec['worker_started'] is False and 'token' not in rec
    assert new['token'] != config['token'] and new['expires_at'] > config['expires_at']
    assert service.authenticate(new['token']).employee_id == employees['admin']
    assert service.authenticate(config['token']) is None
    assert environment.recover_owner_session()['status'] == 'REUSED'
    with service.connect() as con:
        assert [tuple(row) for row in con.execute('SELECT * FROM objects')] == old_owner
        sessions = {tuple(row) for row in con.execute('SELECT * FROM sessions')}
        assert old_sessions < sessions and len(sessions - old_sessions) == 1
        assert con.execute("SELECT count(*) FROM audit WHERE action='dev_local_owner_session_recovered'").fetchone()[0] == 1


@pytest.mark.parametrize('case,error', [
    ('sid', 'dev_local_owner_windows_user_mismatch'),
    ('backend', 'safe_start_backend_already_running'),
    ('revoked', 'dev_local_expired_session_required'),
    ('unknown', 'dev_local_expired_session_required'),
])
def test_recovery_rejects_ineligible_state(workspace, monkeypatch, case, error):
    from verdantrock_leads.management.service import digest

    environment = bootstrap_isolated_launcher(monkeypatch)
    directory, service, _, config = configure_expired_owner(workspace, monkeypatch)
    if case == 'sid':
        dev_owner(monkeypatch, sid='b' * 64)
    elif case == 'backend':
        monkeypatch.setattr(environment.workspaces, 'foreign_running', lambda _: True)
    elif case == 'revoked':
        with service.connect(True) as con:
            con.execute('UPDATE sessions SET revoked=1 WHERE token_hash=?', (digest(config['token']),))
    else:
        config['token'] = 'x' * 48
        environment.workspaces.atomic_json(directory / 'desktop-connection.json', config)
    before = {p: p.read_bytes() for p in (service.path, directory / 'desktop-connection.json')}
    with pytest.raises(environment.workspaces.WorkspaceError, match=error):
        environment.recover_owner_session()
    assert {p: p.read_bytes() for p in before} == before


def test_recovery_does_not_enroll_a_workspace(workspace, monkeypatch):
    environment = bootstrap_isolated_launcher(monkeypatch)
    directory, service, _, _ = workspace
    seed_authority(directory)
    dev_owner(monkeypatch)
    before = service.path.read_bytes()
    with pytest.raises(environment.workspaces.WorkspaceError, match='dev_local_enrolled_owner_required'):
        environment.recover_owner_session()
    assert service.path.read_bytes() == before


def test_cloud_root_ancestry_is_exact(tmp_path):
    from dev_acra_c_environment import overlapping_roots

    area = tmp_path / 'drive' / 'ACRA'
    assert overlapping_roots([area], [('sync', tmp_path / 'drive')]) == ['sync']
    assert overlapping_roots([area], [('sync', area / 'transport')]) == ['sync']
    assert overlapping_roots([area], [('sync', tmp_path / 'drivesibling')]) == []
