"""Queue guard P0 tests; synthetic authority only."""
from contextlib import contextmanager
import json
import sqlite3
import subprocess
import sys
from uuid import uuid4
from pathlib import Path
import pytest
from test_d26_4_fence import env, claimed
from test_d26_3_usage import env as budget_env
from test_d2662_rollback import audit, historical_module


def save_record(name,data):
    target=Path('docs/d26/evidence/d26_6_2_fix')/(name+'.json')
    if target.exists():target=target.with_name(name+'-'+str(uuid4())+'.json')
    with target.open('x') as stream:json.dump(data,stream)


def test_plain_connection_has_no_queue_permission(env):
    _,service,_,_,plan,_=env
    with pytest.raises(sqlite3.DatabaseError):
        with service.store.connect(True) as con:
            con.execute('UPDATE worker_plans SET enabled=0 WHERE id=?',(plan,))


def test_guard_is_atomic_idempotent_and_conflicts(env,audit,monkeypatch):
    from verdantrock_leads.worker import queue_guard as guard
    _,service,_,_,_,_=env
    before=audit.snapshot(service.path)
    service.store.install_usage_governance(synthetic_company='company')
    assert audit.snapshot(service.path)==before
    with pytest.raises(sqlite3.DatabaseError):
        with service.store.connect(True) as con:
            con.execute("UPDATE worker_meta SET value='inactive' WHERE key='usage_governance_v1'")
    assert audit.snapshot(service.path)==before


def test_scope_expires_and_wrong_operation_denies(env):
    _,service,_,_,plan,_=env
    with service.store.queue_write('checkpoint') as con:
        with pytest.raises(sqlite3.DatabaseError):
            con.execute('UPDATE worker_plans SET enabled=0 WHERE id=?',(plan,))
    with service.store.connect(True) as con:
        with pytest.raises(sqlite3.DatabaseError):
            con.execute('UPDATE worker_plans SET enabled=0 WHERE id=?',(plan,))


def test_old_source_actions_are_rejected_individually(env,audit):
    owner,service,fence,transport,plan,_=env
    context=claimed(env);fence.prepare(context)
    from datetime import timedelta
    owner.now+=timedelta(seconds=31)
    old,_=historical_module('src/verdantrock_leads/worker/service.py',
                           'verdantrock_leads.worker._fix_old_service')
    legacy=old.WorkerService(service.path,clock=lambda:owner.now)
    before=audit.snapshot(service.path)
    results=[]
    for name,call in [('tick',legacy.tick),('claim',lambda:legacy.claim('old')),
                      ('recover',legacy.recover),
                      ('heartbeat',lambda:legacy.heartbeat(context.execution_id,context.token))]:
        try:call();result='no_write'
        except Exception as error:result=type(error).__name__+':'+str(error)
        results.append({'action':name,'result':result,'unchanged':audit.snapshot(service.path)==before})
        assert results[-1]['unchanged'],results
    save_record('old-actions',results)
    assert transport.count==0


def test_original_failed_tick_case_now_passes(env,audit,monkeypatch):
    import test_d2662_rollback as original
    def save(name,data):
        save_record(name+'-original-retest',data)
    monkeypatch.setattr(original,'record',save)
    original.test_historical_worker_source_cannot_mutate_governed_queue(env,audit)


def test_current_governed_pause_checkpoint_continue_stop_and_emergency(env):
    owner,service,fence,transport,plan,_=env
    context=claimed(env)
    service.commit_step(context.execution_id,context.token,'fixture-step',{'step':1},1)
    service.pause_run(context.execution_id)
    service.finish(context.execution_id,context.token,'partial')
    assert service.run(context.execution_id)['status']=='paused'
    assert service.run(context.execution_id)['checkpoint']=={'step':1}
    service.continue_run(context.execution_id)
    run=service.claim('resumed-current')
    assert run['execution_id']==context.execution_id
    service.cancel(context.execution_id)
    service.finish(context.execution_id,run['lease_token'],'partial')
    assert service.run(context.execution_id)['status']=='cancelled'
    for provider in ['*','fixture']:
        state=service.control_emergency(provider,True,'fixture-admin','test guard',0)
        assert state['stopped']
        service.control_emergency(provider,False,'fixture-admin','reopen',1)
    assert transport.count==0 and service.effects(context.execution_id)==1


def test_capability_does_not_survive_transaction_end(env):
    _,service,_,_,plan,_=env
    with service.store.queue_write('configure') as con:
        con.commit()
        con.execute('BEGIN IMMEDIATE')
        with pytest.raises(sqlite3.DatabaseError):
            con.execute('UPDATE worker_plans SET enabled=0 WHERE id=?',(plan,))


def test_old_raw_connections_cannot_change_each_state_surface(env,audit):
    _,service,_,transport,_,_=env
    context=claimed(env)
    service.commit_step(context.execution_id,context.token,'original-step',{'step':1},1)
    before=audit.snapshot(service.path)
    statements=[
        'UPDATE worker_plans SET enabled=0',
        "UPDATE worker_runs SET heartbeat_at='changed',lease_until=0",
        "UPDATE worker_runs SET checkpoint_json='{}'",
        "UPDATE worker_steps SET checkpoint_json='{}'",
        "UPDATE worker_meta SET value='inactive' WHERE key='usage_governance_v1'",
        'INSERT INTO worker_commands SELECT * FROM worker_commands',
    ]
    results=[]
    for sql in statements[:-1]:
        with sqlite3.connect(service.path) as con:
            with pytest.raises(sqlite3.DatabaseError,match='d2662_queue_write'):
                con.execute(sql)
        assert audit.snapshot(service.path)==before
        results.append({'statement':sql,'denied':True})
    # Negative receipt-write attempt: trigger must deny before a null-field constraint.
    with sqlite3.connect(service.path) as con:
        columns=con.execute('PRAGMA table_info(worker_commands)').fetchall()
        with pytest.raises(sqlite3.DatabaseError,match='d2662_queue_write'):
            con.execute('INSERT INTO worker_commands VALUES('+','.join('NULL' for _ in columns)+')')
    assert audit.snapshot(service.path)==before and transport.count==0
    save_record('negative-surfaces',results)


def test_committed_usage_unknown_and_original_ids_remain(budget_env,audit,monkeypatch):
    import test_d2662_rollback as original
    monkeypatch.setattr(original,'record',lambda name,data:save_record(name+'-guarded',data))
    original.test_unknown_consumption_and_old_writers_after_code_rollback(budget_env,audit)
