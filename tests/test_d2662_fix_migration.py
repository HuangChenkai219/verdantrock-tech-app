"""P0 queue protection upgrade and independent-process checks."""
import json
from pathlib import Path
import sqlite3
import subprocess
import sys
import pytest
from test_d26_4_fence import env
from test_d2662_rollback import audit, historical_module
from test_d2662_fix import save_record
from verdantrock_leads.worker.store import Store


def test_install_fault_rolls_back_and_conflict_is_not_overwritten(tmp_path,audit,monkeypatch):
    from verdantrock_leads.worker import queue_guard as guard
    path=tmp_path/'worker.sqlite3';store=Store.create(path)
    before=audit.snapshot(path)
    original=guard.QueueConnection.execute
    count=[0]
    def interrupted(self,sql,*args,**kwargs):
        answer=original(self,sql,*args,**kwargs)
        if str(sql).startswith('CREATE TRIGGER queue_v1_'):
            count[0]+=1
            if count[0]==2:raise RuntimeError('injected_guard_install_failure')
        return answer
    with monkeypatch.context() as patch:
        patch.setattr(guard.QueueConnection,'execute',interrupted)
        with pytest.raises(RuntimeError,match='injected_guard_install_failure'):
            store.install_usage_governance(synthetic_company='company')
    assert count[0]==2 and audit.snapshot(path)==before
    store.install_usage_governance(synthetic_company='company')
    installed=audit.snapshot(path)
    store.install_usage_governance(synthetic_company='company')
    assert audit.snapshot(path)==installed
    # Explicit isolated corruption fixture: never repair/overwrite a conflicting definition.
    with sqlite3.connect(path) as con:
        con.execute('DROP TRIGGER queue_v1_worker_runs_update')
        con.execute("CREATE TRIGGER queue_v1_worker_runs_update BEFORE UPDATE ON worker_runs BEGIN SELECT 1; END")
    conflict=audit.snapshot(path)
    with pytest.raises(Exception,match='queue_guard_definition_conflict'):
        store.install_usage_governance(synthetic_company='company')
    assert audit.snapshot(path)==conflict
    save_record('installation',{'before':before,'installed':installed,'conflicting_definition':conflict,
        'after_conflict':audit.snapshot(path),'fault_after_created_triggers':count[0],
        'rollback_snapshot_equal':True,'idempotent_snapshot_equal':True})


def test_independent_old_process_denied_then_current_worker_runs(env,audit):
    from verdantrock_leads.worker.runtime import Worker
    owner,service,fence,transport,plan,_=env
    before=audit.snapshot(service.path)
    code=r"""
import sys,json,importlib.util,subprocess,types
from datetime import datetime
from pathlib import Path
root=Path(sys.argv[1]);sys.path.insert(0,str(root/'src'))
def deny(event,args):
 if event in {'socket.connect','socket.getaddrinfo','socket.sendto'}:raise RuntimeError('outbound denied')
sys.addaudithook(deny)
def load(rel,name):
 raw=subprocess.check_output(['git','--no-optional-locks','show','bc68711:'+rel],cwd=root)
 m=types.ModuleType(name);m.__file__=str(root/rel);m.__package__=name.rsplit('.',1)[0]
 exec(compile(raw,m.__file__,'exec'),m.__dict__);return m
oldstore=load('src/verdantrock_leads/worker/store.py','verdantrock_leads.worker._old_native_store')
oldservice=load('src/verdantrock_leads/worker/service.py','verdantrock_leads.worker._old_native_service')
oldservice.Store=oldstore.Store
service=oldservice.WorkerService(sys.argv[2],clock=lambda:datetime.fromisoformat(sys.argv[3]))
try:
 service.tick();print(json.dumps({'denied':False}))
except Exception as error:print(json.dumps({'denied':True,'error':str(error),'type':type(error).__name__}))
"""
    root=Path(__file__).resolve().parents[1]
    run=subprocess.run([sys.executable,'-B','-c',code,str(root),str(service.path),owner.now.isoformat()],
                        capture_output=True,text=True,timeout=40)
    assert run.returncode==0,run.stderr
    result=json.loads(run.stdout)
    assert result['denied'] and 'd2662_queue_write' in result['error']
    assert audit.snapshot(service.path)==before
    task=service.trigger(plan,'current-after-old-failure')
    assert Worker(service).run_once()
    assert service.run(task['execution_id'])['status']=='completed' and transport.count==1
    save_record('process',{
        'old_process':result,'current_run_id':task['execution_id'],'current_status':'completed',
        'synthetic_transport_count':transport.count,'scope':'historical Store+Service source; other dependencies current, not old EXE'})


def test_idle_install_stays_idle_on_repeat(tmp_path,audit):
    store=Store.create(tmp_path/'idle.sqlite3')
    store.install_usage_governance()
    before=audit.snapshot(store.path)
    store.install_usage_governance()
    assert audit.snapshot(store.path)==before
    with store.connect(True) as con:
        con.execute("INSERT INTO worker_meta VALUES('old-mode-probe','synthetic')")
        assert not con.execute("SELECT 1 FROM sqlite_schema WHERE name='worker_queue_guard'").fetchone()


def test_automatic_rollback_cannot_reuse_scope(env):
    _,service,_,_,plan,_=env
    with service.store.queue_write('configure') as con:
        with pytest.raises(sqlite3.IntegrityError):
            con.execute('INSERT OR ROLLBACK INTO worker_plans SELECT * FROM worker_plans')
        assert not con.in_transaction
        con.execute('BEGIN IMMEDIATE')
        with pytest.raises(sqlite3.DatabaseError):
            con.execute('UPDATE worker_plans SET enabled=0 WHERE id=?',(plan,))


@pytest.mark.parametrize('change',['version','digest'])
def test_unknown_guard_version_or_manifest_is_rejected(env,audit,monkeypatch,change):
    from verdantrock_leads.worker import queue_guard as guard
    _,service,_,_,_,_=env
    before=audit.snapshot(service.path)
    if change=='version':monkeypatch.setattr(guard,'VERSION','unknown-guard.v999')
    else:monkeypatch.setattr(guard,'manifest_digest',lambda:'f'*64)
    with pytest.raises(Exception,match='queue_guard_'):
        with service.store.queue_write('dispatch'):pass
    assert audit.snapshot(service.path)==before


def test_sql_cursor_cannot_commit_a_scoped_transaction(env):
    _,service,_,_,_,_=env
    with service.store.queue_write('configure') as con:
        with pytest.raises(sqlite3.DatabaseError):con.cursor().execute('COMMIT')
        assert con.in_transaction


def test_registry_schema_conflict_rejected_without_repair(env,audit):
    _,service,_,_,_,_=env
    with sqlite3.connect(service.path) as con:
        con.execute('ALTER TABLE worker_queue_guard ADD COLUMN incompatible TEXT')
    before=audit.snapshot(service.path)
    with pytest.raises(Exception,match='queue_guard_definition_conflict'):
        service.store.install_usage_governance(synthetic_company='company')
    assert audit.snapshot(service.path)==before


def test_historical_sources_still_read_governed_history(env,audit):
    from test_d26_4_fence import claimed
    _,service,fence,_,plan,_=env
    context=claimed(env);ticket=fence.prepare(context)
    oldstore,_=historical_module('src/verdantrock_leads/worker/store.py',
                                'verdantrock_leads.worker._readonly_old_store')
    oldservice,_=historical_module('src/verdantrock_leads/worker/service.py',
                                  'verdantrock_leads.worker._readonly_old_service')
    oldusage,_=historical_module('src/verdantrock_leads/multi_source/usage.py',
                                'verdantrock_leads.multi_source._readonly_old_usage')
    oldservice.Store=oldstore.Store
    before=audit.snapshot(service.path)
    legacy=oldservice.WorkerService(service.path,clock=service.clock)
    assert legacy.plan(plan)['plan_id']==plan
    assert legacy.run(context.execution_id)['execution_id']==context.execution_id
    assert len(legacy.history())==1
    summary=oldusage.UsageLedger(service.path,initialize=False).summary()
    assert summary['requests']==1 and summary['by_sku'][0]['status']=='reserved'
    assert audit.snapshot(service.path)==before
    save_record('legacy-read',{'run_id':context.execution_id,'usage_id':ticket.usage_id,
        'plan_id':plan,'old_plan_run_history_usage_read':True,'snapshot_unchanged':True,
        'binary_test':'BLOCKED'})
