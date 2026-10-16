"""Task 5.2.8 scoped admission and durable limits; synthetic HTTP, temporary DBs."""
import importlib.util
import json
from pathlib import Path

import pytest

from test_task5_2_5_executor import setup, grant, meta, initiation, ready
from test_task5_2_5_batch import payload
from test_task5_2_4_filtered_transport import Transport, Response
from verdantrock_leads.b2b_sources.acra.batch_executor import execute_batch
from verdantrock_leads.b2b_sources.acra.batch_planning import plan_selected
from test_task5_2_5_batch import catalog


def test_disabled_shard_stays_disabled_without_explicit_schema_admission(tmp_path):
    store, config, engine, legacy, task = setup(tmp_path)
    store.set_dataset('C', enabled=False, priority=1)
    transport = Transport()
    with pytest.raises(ValueError, match='dataset_disabled'):
        execute_batch(store, engine, legacy, config, grant(store, task),
                      session=transport, sleeper=lambda _: None, synthetic=True)
    assert transport.calls == [] and not store.dataset('C')['enabled']
    engine.dispose()


def test_admission_checks_real_structure_before_enabling_and_initiating(tmp_path):
    store, config, engine, legacy, task = setup(tmp_path)
    store.set_dataset('C', enabled=False, priority=1)
    # Official-origin designation here is a SYNTHETIC isolated catalog fixture.
    with store.connect(write=True) as c:
        c.execute("UPDATE datasets SET origin='official_api'")
    transport = Transport(meta(), initiation(), ready(), meta(), Response(200, payload()))
    original = transport.request

    def inspected(method, url, **kwargs):
        enabled = store.dataset('C')['enabled']
        assert enabled == int(not url.endswith('/metadata') or len(transport.calls) > 0)
        return original(method, url, **kwargs)

    transport.request = inspected
    result = execute_batch(store, engine, legacy, config, grant(store, task),
                           session=transport, sleeper=lambda _: None, synthetic=True,
                           schema_preflight_task_ids=(task['id'],), maximum_requests_per_task=6)
    assert result['network_requests'] == 5
    assert result['outcomes'][0]['status'] == 'completed'
    assert store.dataset('C')['enabled'] and store.dataset('C')['schema_json']
    engine.dispose()


def test_incompatible_admission_does_not_enable_or_request_business_data(tmp_path):
    store, config, engine, legacy, task = setup(tmp_path)
    store.set_dataset('C', enabled=False, priority=1)
    with store.connect(write=True) as c:
        c.execute("UPDATE datasets SET origin='official_api'")
    transport = Transport(Response(200, b'{"data":{}}'))
    result = execute_batch(store, engine, legacy, config, grant(store, task),
                           session=transport, sleeper=lambda _: None, synthetic=True,
                           schema_preflight_task_ids=(task['id'],))
    assert result['network_requests'] == 1
    assert result['outcomes'][0]['error_code'] == 'metadata_schema'
    assert not store.dataset('C')['enabled'] and store.links() == []
    engine.dispose()


def test_admission_outside_grant_is_rejected_without_http(tmp_path):
    store, config, engine, legacy, task = setup(tmp_path)
    transport = Transport()
    with pytest.raises(ValueError, match='schema_admission_scope'):
        execute_batch(store, engine, legacy, config, grant(store, task),
                      session=transport, sleeper=lambda _: None, synthetic=True,
                      schema_preflight_task_ids=('unapproved-task',))
    assert transport.calls == []
    engine.dispose()


def test_per_task_budget_is_reserved_before_each_http(tmp_path):
    store, config, engine, legacy, task = setup(tmp_path)
    transport = Transport(meta(), initiation(), ready())
    result = execute_batch(store, engine, legacy, config, grant(store, task),
                           session=transport, sleeper=lambda _: None, synthetic=True,
                           maximum_requests_per_task=3)
    assert len(transport.calls) == len(store.calls()) == 3
    assert result['outcomes'][0]['error_code'] == 'task_request_limit'
    assert store.links() == []
    engine.dispose()


def trial_module(monkeypatch):
    monkeypatch.syspath_prepend(str(Path('scripts').resolve()))
    spec = importlib.util.spec_from_file_location('trial528', Path('scripts/task5_2_8_batch_trial.py'))
    module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
    return module


def test_trial_rejects_scope_expansion_and_reordering(tmp_path, monkeypatch):
    module = trial_module(monkeypatch); store, config = catalog(tmp_path)
    store.import_catalog([dict(shard='B', dataset_id=module.SCOPES[0][1],
        name="ACRA Information on Corporate Entities ('B')", source_version=None)],
        source='official_api', synthetic=True)
    plan = plan_selected(store, config, selections=['B:primary:23951', 'A:secondary:23951', 'C:primary:23959'],
                         max_tasks=3, request_budget=18)
    module.validate_plan(plan)
    plan['tasks'][0], plan['tasks'][1] = plan['tasks'][1], plan['tasks'][0]
    with pytest.raises(ValueError, match='trial_scope'):
        module.validate_plan(plan)


def test_trial_one_shot_guard_blocks_before_network_or_preflight(tmp_path, monkeypatch):
    module = trial_module(monkeypatch)
    monkeypatch.setattr(module, 'GUARD', tmp_path / 'claimed.json'); module.GUARD.write_text('{}')
    monkeypatch.setattr(module, 'verify', lambda **_: pytest.fail('guard must stop before verification'))
    with pytest.raises(ValueError, match='trial_already_claimed'):
        module.execute()


def test_trial_replay_preserves_both_stores(tmp_path, monkeypatch):
    from verdantrock_leads.b2b_sources.acra.batch import ingest_csv
    from test_task5_2_5_batch import NOW
    module = trial_module(monkeypatch); store, config, engine, legacy, task = setup(tmp_path)
    task['source_version'] = '2026-09-16T00:00:00+00:00'
    audit = {}; hook = module.replay_hook(ingest_csv, audit)
    stats = hook(store, engine, legacy, config, task, payload(), observed_at=NOW, synthetic=True)
    assert stats['new_candidates'] == 1
    assert audit[task['id']]['central_rows_exact'] and audit[task['id']]['task_rows_exact']
    assert audit[task['id']]['same_source_duplicates'] == 1
    assert audit[task['id']]['extra_http_requests'] == 0
    engine.dispose()


def test_new_metadata_version_keeps_admission_disabled_and_preserves_locked_plan(tmp_path):
    from test_task5_2_acra_adapter import metadata
    store, config, engine, legacy, task = setup(tmp_path)
    # Pin this fixture to the September release; the server has a new release.
    task['source_version'] = '2026-09-16T00:00:00+00:00'
    from verdantrock_leads.b2b_sources.acra.batch import encoded
    with store.connect(write=True) as c:
        c.execute("UPDATE datasets SET enabled=0,origin='official_api'")
        c.execute('UPDATE jobs SET plan_json=? WHERE id=?', (encoded(task), task['id']))
    changed = metadata(); changed['data']['lastUpdatedAt'] = '2026-10-14T09:16:54Z'
    transport = Transport(Response(200, json.dumps(changed).encode()))
    result = execute_batch(store, engine, legacy, config, grant(store, task),
                           session=transport, sleeper=lambda _: None, synthetic=True,
                           schema_preflight_task_ids=(task['id'],), maximum_requests_per_task=6)
    assert result['outcomes'][0]['error_code'] == 'source_version_changed_replan'
    assert len(transport.calls) == 1 and not store.dataset('C')['enabled']
    assert json.loads(store.job(task['id'])['plan_json'])['source_version'] == task['source_version']
    assert store.job(task['id'])['initiated_at'] is None and store.links() == []
    engine.dispose()
