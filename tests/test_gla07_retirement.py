"""Retirement gates use the fixed D22 authority, without running its services."""
import sys
from pathlib import Path
from uuid import uuid4

import pytest


@pytest.fixture
def launchers(monkeypatch):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[1] / 'scripts'))
    import d22_windows
    import d4_workspaces
    return d22_windows, d4_workspaces


def test_old_launcher_exits_before_accessing_host(launchers, monkeypatch, capsys):
    launcher, _ = launchers
    monkeypatch.setattr(sys, 'argv', ['d22_windows.py', '--prepare-only', '--restart-owned'])
    monkeypatch.setattr(launcher, 'EXE', Path('never-load-this-executable'))
    assert launcher.main() == 2
    assert 'DEV_LOCAL' in capsys.readouterr().out


def test_workspace_start_denied_before_operation_journal(launchers, monkeypatch):
    launcher, manager = launchers
    monkeypatch.setattr(manager, 'mutation', lambda *args: pytest.fail('opened operation journal'))
    with pytest.raises(manager.WorkspaceError, match='legacy_workspace_retired'):
        manager.start(launcher.WORKSPACE_ID, 'admin', str(uuid4()))


@pytest.mark.parametrize('target', ['api', 'worker', 'supervisor'])
def test_legacy_children_cannot_start_directly(launchers, monkeypatch, tmp_path, target):
    import d1_3_desktop
    from verdantrock_leads import legacy_archive
    monkeypatch.setattr(legacy_archive, 'D22_ROOT', tmp_path)
    monkeypatch.setattr(d1_3_desktop, 'check_directory', lambda path: path)
    invoke = {'api': d1_3_desktop.api_child, 'worker': d1_3_desktop.worker_child,
              'supervisor': d1_3_desktop.supervise}[target]
    with pytest.raises(ValueError, match=legacy_archive.RETIRED):
        invoke(tmp_path)


def test_archive_database_services_and_host_refuse_access(tmp_path, monkeypatch):
    from verdantrock_leads import legacy_archive
    from verdantrock_leads.management.owner_runtime import load_host_binding
    from verdantrock_leads.management.service import ManagementService
    from verdantrock_leads.worker.contracts import WorkerError
    from verdantrock_leads.worker.store import Store

    monkeypatch.setattr(legacy_archive, 'D22_ROOT', tmp_path)
    with pytest.raises(ValueError, match=legacy_archive.RETIRED):
        load_host_binding(tmp_path)
    with pytest.raises(ValueError, match=legacy_archive.RETIRED):
        ManagementService(tmp_path / 'management.sqlite3', isolated_root=tmp_path)
    with pytest.raises(ValueError, match=legacy_archive.RETIRED):
        ManagementService.create(tmp_path / 'management.sqlite3', isolated_root=tmp_path)
    with pytest.raises(WorkerError, match=legacy_archive.RETIRED):
        Store(tmp_path / 'worker.sqlite3')
    with pytest.raises(WorkerError, match=legacy_archive.RETIRED):
        Store.create(tmp_path / 'worker.sqlite3')
    assert list(tmp_path.iterdir()) == []


def test_signed_historical_control_stops_before_session_or_challenge(tmp_path, monkeypatch):
    import json
    from types import SimpleNamespace
    from verdantrock_leads import legacy_archive
    from verdantrock_leads.api.auth import ApiError
    from verdantrock_leads.management.owner_runtime import HostBinding, OwnerRuntime, sign_control

    host = HostBinding(b's' * 32, tmp_path, 'a' * 64, 'b' * 64)
    runtime = OwnerRuntime(SimpleNamespace(path=tmp_path / 'management.sqlite3'), host,
                           policy_document_sha256='c' * 64, code_sha256='d' * 64)
    monkeypatch.setattr(legacy_archive, 'D22_ROOT', tmp_path)
    for action in ('enroll', 'reauth', 'activate_policy', 'source_review', 'seal', 'worker_execution'):
        for operation in ('challenge', 'apply'):
            body = dict(operation=operation, action=action, operation_id=str(uuid4()), payload={})
            if operation == 'apply':
                body.update(challenge_id=str(uuid4()), nonce='old-nonce', proof={})
            raw = json.dumps(body).encode()
            with pytest.raises(ApiError, match=legacy_archive.RETIRED):
                runtime.control(body, sign_control(host, raw), raw, bearer='synthetic-old-session')
