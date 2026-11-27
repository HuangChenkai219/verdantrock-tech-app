import hashlib
from datetime import datetime, timedelta, timezone
import os
import sqlite3
from uuid import uuid4

import pytest

from verdantrock_leads.b2b_sources.acra.batch import BatchStore
from verdantrock_leads.b2b_sources.acra.isolated_candidates import CandidateStore, FILENAME
from verdantrock_leads.worker.acra_pilot import PILOT_PROTOCOL_DB

from test_acra_c_observed_binding import observed, observed_environment, forbid_external_http
from test_owner_dev_bootstrap import dev_owner, workspace
from test_acra_c_candidate_receipts import received


def checksum(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_review_deployment_leaves_prior_stores_and_binds_reopened_pair(observed, tmp_path):
    from dev_acra_c_review import provision_stores, reopen_stores

    original_candidate = observed['adapter'].database
    original_protocol = observed['store'].path
    originals = {path: checksum(path) for path in (original_candidate, original_protocol)}
    target = tmp_path / 'deployment'
    binding = {'workspace_id': 'workspace', 'owner_id': 'owner', 'worker_authority': 'authority'}
    manifest = provision_stores(target, original_candidate, binding)
    stores = reopen_stores(target, binding)
    assert provision_stores(target, original_candidate, binding) == manifest
    assert {path: checksum(path) for path in originals} == originals
    assert CandidateStore(stores['candidate']).list()['items'] == []
    with BatchStore(stores['protocol']).connect() as con:
        assert con.execute('SELECT version_num FROM alembic_version').fetchone()[0] == 'acra_batch0003'
        assert con.execute('SELECT count(*) FROM grants').fetchone()[0] == 0
    assert (target / 'backup' / FILENAME).is_file()
    assert stores['protocol'] == target / PILOT_PROTOCOL_DB
    with pytest.raises(ValueError, match='acra_review_binding_mismatch'):
        reopen_stores(target, binding | {'worker_authority': 'other'})


def test_deployment_refuses_nonempty_prior_candidate(observed, tmp_path):
    from dev_acra_c_review import provision_stores

    original = observed['adapter'].database
    with sqlite3.connect(original) as db:
        db.execute("INSERT INTO review_queue(id,source_provider,source_record_id,reason,evidence_json,status,created_at) "
                   "VALUES('historical','sg_acra','historical','historical','{}','pending','2026-11-01')")
    sha = checksum(original)
    target = tmp_path / 'deployment'
    with pytest.raises(ValueError, match='acra_review_original_not_empty'):
        provision_stores(target, original, {})
    assert checksum(original) == sha
    assert not target.exists()


def test_real_deployment_denies_candidate_content_without_current_rights(observed, workspace, monkeypatch):
    from fastapi.testclient import TestClient
    from dev_safe_start import create_safe_api
    from dev_acra_c_review import provision_stores, reopen_stores
    import d4_workspaces as ws

    directory, _, _, _ = workspace
    target = directory / 'review-v1'
    binding = {'workspace_id': 'workspace', 'owner_id': 'owner', 'worker_authority': 'authority'}
    provision_stores(target, observed['adapter'].database, binding)
    stores = reopen_stores(target, binding)
    owner = dev_owner(monkeypatch)(directory)
    config = ws.read_json(directory / 'desktop-connection.json')
    config.update(owner.session(config))
    with TestClient(create_safe_api(directory, config, candidate_stores=stores)) as client:
        headers = {'Authorization': 'Bearer ' + config['token']}
        assert client.get('/v1/acra-candidates', headers=headers).json()['data']['items'] == []
        result = client.get('/v1/acra-candidates/65555555-e611-4880-a6fc-555555555555', headers=headers)
        assert result.status_code == 403 and result.json()['error']['code'] == 'acra_candidate_rights_unverified'
        assert client.get('/v1/acra-candidates').status_code == 401
        assert client.get('/v1/health').json()['data']['worker_state'] == 'WORKER_DISABLED'


def test_native_fixture_keeps_synthetic_observation_separate(tmp_path, monkeypatch):
    import dev_acra_c_review as deployment
    from test_acra_c_candidate_receipts import change_csv
    from test_task5_2_5_batch import payload
    from verdantrock_leads.worker.runtime import Worker

    publish = os.environ.get('VERDANTROCK_EXPORT_ACRA_REVIEW_FIXTURE') == '1'
    target = deployment.FIXTURE if publish else tmp_path / 'ui'
    monkeypatch.setattr(deployment, 'FIXTURE', target)
    start = datetime.now(timezone.utc) - timedelta(minutes=3)
    for env in observed_environment(tmp_path, start=start):
        raw = payload()
        names = raw.decode().splitlines()[1].split(',')
        raw = raw.replace(names[1].encode(), (deployment.FIXTURE_PREFIX + 'Example Registry Co').encode(), 1)
        change_csv(env, raw)
        store = CandidateStore.initialize_fixture(env['adapter'].database, clock=lambda:env['now'][0])
        execution = env['run']['execution_id']
        assert Worker(env['service'], lease_seconds=90).run_once(execution_id=execution)
        assert store.receipt(execution)['candidate_count'] == 1
        target.mkdir()
        for src in (store.path, env['store'].path):
            with deployment.read_db(src) as source:
                with sqlite3.connect(target / src.name) as destination:
                    source.backup(destination)
        stores = deployment.fixture_stores()
        assert CandidateStore(stores['candidate']).list()['items'][0]['name'] == deployment.FIXTURE_PREFIX + 'Example Registry Co'
        assert stores['content_enabled'] is True


@pytest.mark.parametrize('decision', ['rejected', 'needs_supplement'])
def test_other_review_decisions_are_filterable_without_promotion(received, decision):
    _, store, identity = received
    operation = str(uuid4())
    action = store.review(identity, 'owner', operation, '0', decision, 'synthetic evidence test', authorized=True)
    assert action['status'] == decision
    assert store.list(status='pending')['items'] == []
    assert store.list(status=decision)['items'][0]['id'] == identity
    assert store.review_receipt(identity, 'owner', operation)['receipt']['status'] == decision
    with store.connect() as con:
        assert con.execute('SELECT count(*) FROM companies').fetchone()[0] == 0


def test_versioned_profile_rollback_keeps_the_old_exe_and_pin(tmp_path, monkeypatch):
    import dev_acra_c_review as deployment
    import windows_dev

    monkeypatch.setattr(deployment, 'ROOT', tmp_path)
    monkeypatch.setattr(deployment.workspaces, 'ROOT', tmp_path)
    monkeypatch.setattr(windows_dev, 'ROOT', tmp_path)
    profile = tmp_path / 'windows-dev.json'
    monkeypatch.setattr(deployment, 'PROFILE', profile)
    old_exe, new_exe = (tmp_path / path for path in (deployment.DEV_LOCAL_PACKAGE, deployment.PACKAGE))
    new_exe.parent.mkdir(parents=True)
    old_exe.write_bytes(b'MZ old test artifact')
    new_exe.write_bytes(b'MZ new test artifact')
    old = {'profile': 'DEV_LOCAL', 'desktop_path': deployment.DEV_LOCAL_PACKAGE, 'desktop_sha256': checksum(old_exe)}
    deployment.workspaces.atomic_json(profile, old)

    def assert_current_pin():
        config = deployment.workspaces.read_json(profile)
        assert checksum(windows_dev.artifact_path(config)) == config['desktop_sha256']
        return config

    monkeypatch.setattr(deployment, 'check_artifact', assert_current_pin)
    assert deployment.update_profile()['desktop_sha256'] == checksum(new_exe)
    assert deployment.update_profile(restore=True) == old
    assert deployment.update_profile()['desktop_sha256'] == checksum(new_exe)
    assert old_exe.read_bytes() == b'MZ old test artifact'
    with pytest.raises(windows_dev.LaunchError, match='development_exe_path_invalid'):
        windows_dev.artifact_path({'desktop_path': 'desktop/artifacts/windows/dev-local/oss-01.5.2.14/../other.exe'})
