"""D26.5.2 deterministic original Worker and opt-in second fixture checks."""
from datetime import timedelta
import importlib
import json
from pathlib import Path
import threading

import pytest

from test_d18_autonomy import env, grant, create
from verdantrock_leads.api.auth import ApiError
from verdantrock_leads.worker.autonomy import CollectionControlService
from verdantrock_leads.worker.autonomy_contracts import EmergencyBody, TaskAction
from verdantrock_leads.worker.contracts import WorkerError
from verdantrock_leads.worker.runtime import Worker


@pytest.fixture
def acceptance(monkeypatch):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[1]/'scripts'))
    return importlib.import_module('d2652_acceptance')


def test_second_fixture_is_opt_in_and_real_providers_remain_denied(env):
    grant(env)
    with pytest.raises(ApiError,match='real_network_disabled'):
        create(env,provider_ids=['fixture_b'])
    with pytest.raises(WorkerError,match='real_network_disabled'):
        env['worker'].set_source_policy('fixture_b',approved=True,license_version='fixture-v1')
    assert [p['id'] for p in env['control'].catalog(env['actors']['admin'])['providers'] if p['allowed']]==['fixture']


def dual(env):
    control=CollectionControlService(env['worker'],env['management'],fixture_providers=['fixture','fixture_b'])
    env['control']=control
    env['worker'].set_source_policy('fixture_b',approved=True,license_version='fixture-v1')
    grant(env,provider_ids=['fixture','fixture_b'])
    return control


def test_dual_source_emergency_is_scoped_and_idempotent(env):
    control=dual(env);actor=env['actors']['admin']
    stopped=control.emergency(actor,'stop-a',EmergencyBody(provider='fixture',stopped=True,reason='A stopped'),'0')
    assert control.emergency(actor,'stop-a',EmergencyBody(provider='fixture',stopped=True,reason='A stopped'),'0')==stopped
    with pytest.raises(ApiError,match='emergency_stopped'):create(env,key='denied-a')
    task=create(env,key='allowed-b',provider_ids=['fixture_b'])['resource']
    assert Worker(env['worker']).run_once() and Worker(env['worker']).run_once()
    assert all(env['worker'].run(r['run_id'])['status']=='completed' for r in task['children'])
    control.emergency(actor,'open-a',EmergencyBody(provider='fixture',stopped=False,reason='A reopened'),'1')
    assert create(env,key='allowed-a')['resource']['definition']['provider_ids']==['fixture']
    assert env['worker'].emergency_state('fixture_b')['stopped'] is False


def test_original_run_barrier_pause_restart_continue_stop(env,acceptance):
    grant(env);task=create(env,targets=[dict(country_code='SG',regions=[])])['resource']
    identity=task['children'][0]['run_id'];service=env['worker'];root=env['root']
    clock=root/'fixture-clock.json';clock.write_text(json.dumps({'now':env['now'][0].isoformat()}))
    permit=root/'fixture-permits.json';permit.write_text(json.dumps({identity:1}))
    controller=acceptance.FixtureControl(root);arrival=threading.Event();seen=[]
    original=controller.record
    def record(event,**value):
        original(event,**value)
        if event=='step_arrival':
            seen.append(value)
            if value['step']>=2:arrival.set()
    controller.record=record
    runner=acceptance.AcceptanceWorker(service,fixture_control=controller)
    resumed=None
    thread=threading.Thread(target=runner.run_once);thread.start()
    try:
        assert arrival.wait(10)
        assert service.run(identity)['status']=='running' and service.run(identity)['checkpoint']=={'step':1}
        paused=env['control'].action(env['actors']['researcher'],'pause',task['task_id'],task['revision'],'pause',TaskAction())
        thread.join(10);assert not thread.is_alive()
        assert service.run(identity)['status']=='paused' and service.effects(identity)==1
        # Re-open the same authority and controller, as a process would do.
        from verdantrock_leads.worker.service import WorkerService
        restarted=WorkerService(service.path,clock=service.clock)
        restored=CollectionControlService(restarted,env['management'],bind=False)
        continued=restored.action(env['actors']['researcher'],'continue',task['task_id'],paused['revision'],'continue',TaskAction())
        permit.write_text(json.dumps({identity:2}));arrival.clear()
        def resumed_record(event,**value):
            original(event,**value)
            if event=='step_arrival' and value['step']==3:arrival.set()
        controller.record=resumed_record
        resumed_worker=acceptance.AcceptanceWorker(restarted,fixture_control=controller,stop_event=runner.stop)
        resumed=threading.Thread(target=resumed_worker.run_once);resumed.start()
        assert arrival.wait(10)
        assert restarted.run(identity)['status']=='running' and restarted.run(identity)['checkpoint']=={'step':2}
        restored.action(env['actors']['researcher'],'stop',task['task_id'],continued['revision'],'stop',TaskAction())
        resumed.join(10);assert not resumed.is_alive()
        assert restarted.run(identity)['status']=='cancelled' and restarted.effects(identity)==2
        with service.store.connect() as con:
            assert con.execute('SELECT count(*) FROM provider_usage WHERE run_id=?',(identity,)).fetchone()[0]==1
        assert len(restarted.history())==1
    finally:
        runner.stop.set();thread.join(10)
        if resumed is not None:resumed.join(10)


def test_global_emergency_preserves_due_slot_and_reopens_once(env):
    dual(env);service=env['worker'];actor=env['actors']['admin'];control=env['control']
    task=create(env,targets=[dict(country_code='SG',regions=[])],schedule=dict(enabled=True,timezone='UTC',local_times=['09:00:00']))['resource']
    assert Worker(service).run_once()
    control.emergency(actor,'stop-global',EmergencyBody(stopped=True,reason='Global stopped'),'0')
    env['now'][0]+=timedelta(hours=8)
    assert service.tick()==[] and len(service.history())==1
    with pytest.raises(ApiError,match='emergency_stopped'):create(env,key='denied-manual')
    control.emergency(actor,'open-global',EmergencyBody(stopped=False,reason='Global reopened'),'1')
    dispatched=service.tick();assert len(dispatched)==1 and service.tick()==[]
    assert service.run(dispatched[0])['plan_id']==task['children'][0]['plan_id']


def test_legacy_pending_remains_reconciliation_under_global_stop(env):
    from verdantrock_leads.worker.runtime import ExecutionContext
    grant(env);task=create(env,targets=[dict(country_code='SG',regions=[])])['resource']
    service=env['worker'];run=service.claim('pending');context=ExecutionContext(service,run)
    usage=context.reserve_request('fixture_request',0)
    env['control'].emergency(env['actors']['admin'],'stop-global',EmergencyBody(stopped=True,reason='Synthetic handoff'),'0')
    service.finish(context.execution_id,context.token,'waiting','emergency_stopped')
    assert service.run(context.execution_id)['status']=='needs_reconciliation'
    assert service.run(context.execution_id)['external_pending']==1
    with service.store.connect() as con:
        assert con.execute('SELECT status FROM provider_usage WHERE id=?',(usage,)).fetchone()[0]=='reserved'
    env['control'].emergency(env['actors']['admin'],'open-global',EmergencyBody(stopped=False,reason='Reopened safely'),'1')
    assert Worker(service).run_once() is False
    assert len(service.history())==1


def test_daily_workspace_cannot_be_selected_for_inflight(env,acceptance,monkeypatch):
    directory=env['root']/'d1_3_12345678-1234-4234-8234-123456789abc'
    monkeypatch.setattr(acceptance.ws,'read_json',lambda path:{'workspace_id':directory.name[5:]})
    monkeypatch.setattr(acceptance.ws,'workspace_path',lambda identity:directory)
    with pytest.raises(ValueError,match='acceptance_workspace_scope_mismatch'):
        acceptance.validate_workspace(directory)
