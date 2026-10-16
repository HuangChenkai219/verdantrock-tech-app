"""Task5.2.6 acceptance guards and same-observation replay, offline only."""
import importlib.util
from pathlib import Path
import pytest

from test_task5_2_5_batch import catalog,payload,NOW
from test_task5_2_acra_service import setup_db
from verdantrock_leads.b2b_sources.acra.batch import plan_batch,ingest_csv


def module(monkeypatch):
    monkeypatch.syspath_prepend(str(Path('scripts').resolve()))
    spec=importlib.util.spec_from_file_location('trial526',Path('scripts/task5_2_6_a_trial.py'))
    result=importlib.util.module_from_spec(spec);spec.loader.exec_module(result)
    return result


def test_scope_requires_one_a_primary_task_and_seven_requests(tmp_path,monkeypatch):
    m=module(monkeypatch);store,config=catalog(tmp_path)
    plan=plan_batch(store,config,shards=['A'],codes=['23951'],sides=['primary'],max_tasks=1,request_budget=7,include_discovery=True)
    m.validate_plan(plan)
    plan['tasks'][0]['side']='secondary'
    with pytest.raises(ValueError,match='trial_scope'):m.validate_plan(plan)


def test_one_shot_guard_prevents_even_a_second_preflight_or_http(tmp_path,monkeypatch):
    m=module(monkeypatch);monkeypatch.setattr(m,'GUARD',tmp_path/'claimed.json')
    m.GUARD.write_text('{}')
    monkeypatch.setattr(m,'verify',lambda **_:pytest.fail('must stop before verify/network'))
    with pytest.raises(ValueError,match='trial_already_claimed'):m.execute()


def test_replay_same_real_observation_uses_no_new_network_or_rows(tmp_path,monkeypatch):
    m=module(monkeypatch);store,config=catalog(tmp_path);engine,legacy,_=setup_db(tmp_path)
    plan=plan_batch(store,config,shards=['A'],codes=['23951'],sides=['primary'],max_tasks=1,request_budget=7,include_discovery=True)
    task=plan['tasks'][0];task['source_version']='2026-09-16T00:00:00+00:00';store.save_tasks(plan)
    audit={};hook=m.replay_hook(ingest_csv,audit)
    stats=hook(store,engine,legacy,config,task,payload(),observed_at=NOW,synthetic=True)
    assert stats['new_candidates']==1
    assert audit['database_rows_exact'] and audit['new_candidates']==0
    assert audit['same_source_duplicates']==1 and audit['extra_http_requests']==0
    engine.dispose()
