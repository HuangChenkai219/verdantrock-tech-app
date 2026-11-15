"""D26.6.2 isolated fault injection; no production runtime modification."""
from contextlib import contextmanager
import hashlib
import importlib.util
import json
from pathlib import Path
import sqlite3
import subprocess
import sys
import types
from uuid import uuid4

import pytest
from test_d26_3_usage import env, binding, reserve, event, open_governance, NOW, RELEASE_DECISION, STAFF
from test_d26_4_fence import env as fence_env, claimed
from datetime import timedelta

ROOT = Path(__file__).resolve().parents[1]
E = ROOT / 'docs/d26/evidence/d26_6_2'


def record(name, data):
    target = E / (name + '.json')
    if target.exists():
        target = E / (name + '-' + str(uuid4()) + '.json')
    with target.open('x', encoding='utf-8') as stream:
        json.dump(data, stream, ensure_ascii=True, indent=2)


@pytest.fixture(scope='session')
def audit():
    spec = importlib.util.spec_from_file_location('d2661_readonly_helpers', ROOT/'scripts/d2661_migration_audit.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    def deny(*args, **kwargs):
        pytest.fail('D26.6.2 outbound forbidden')
    for name in ['connect', 'connect_ex', 'sendto']:
        monkeypatch.setattr('socket.socket.'+name, deny)
    monkeypatch.setattr('socket.getaddrinfo', deny)


@pytest.fixture(scope='session')
def lab(audit):
    prior = json.loads((ROOT/'docs/d26/evidence/d26_6_1/audit.json').read_text())
    root = ROOT/'data/test_tmp'/('d2662_'+str(uuid4()))
    root.mkdir()
    # The existing D26.6.1 helper restricts its immediate lab basename.
    target = root/'d2661_structure'
    target.mkdir()
    records = []
    for source, name in [(prior['backup_receipts'][0]['target'], 'worker.sqlite3'),
                         (prior['backup_receipts'][1]['target'], 'management.sqlite3')]:
        records.append(audit.backup_database(source, target/name, target))
    record('copies', {'lab':str(target), 'receipts':records,
        'snapshots':{n:audit.snapshot(target/n) for n in ['worker.sqlite3','management.sqlite3']},
        'identity':audit.probe_identity(target/'worker.sqlite3',target/'management.sqlite3',target)})
    return target


@pytest.mark.parametrize('fault', ['ddl_exception','precommit_exception','process_exit','postcommit_exit'])
def test_history_migration_faults(audit, lab, fault):
    target = lab/(fault+'.sqlite3')
    receipt = audit.backup_database(lab/'worker.sqlite3', target, lab)
    before = audit.snapshot(target)
    child = r"""
import sys,sqlite3,os
sys.path.insert(0,sys.argv[3])
def deny(event,args):
 if event in {'socket.connect','socket.getaddrinfo','socket.sendto'}:raise RuntimeError('outbound denied')
sys.addaudithook(deny)
import d2661_migration_audit as a
path,mode=sys.argv[1:3]
with sqlite3.connect(path) as con:
 con.execute('PRAGMA foreign_keys=ON')
 con.execute('BEGIN IMMEDIATE')
 for i,sql in enumerate(a._definitions()):
  con.execute(sql)
  if i==2 and mode=='ddl_exception':raise RuntimeError('injected_ddl_exception')
  if i==2 and mode=='process_exit':os._exit(77)
 if mode=='precommit_exception':raise RuntimeError('injected_precommit_exception')
 con.commit()
 os._exit(78)
"""
    result = subprocess.run([sys.executable,'-B','-c',child,str(target),fault,str(ROOT/'scripts')],
                            capture_output=True,text=True,timeout=30)
    assert result.returncode == (78 if fault=='postcommit_exit' else 77 if fault=='process_exit' else 1)
    # Normal SQLite recovery of a hot journal on this independent target only.
    with sqlite3.connect(target) as con:
        con.execute('SELECT count(*) FROM sqlite_schema').fetchone()
    after = audit.snapshot(target)
    assert audit.original_tables_equal(before, after)
    assert after['checks']=={'quick_check':['ok'],'foreign_key_check':[]}
    if fault=='postcommit_exit':
        assert len(after['tables'])==len(before['tables'])+9
        assert audit.structure_drill(target,lab)['created']==0
        assert audit.snapshot(target)==after
    else:
        assert before==after
    record(fault, {'receipt':receipt,'child_exit':result.returncode,'stderr':result.stderr,
        'before':before,'after':after,'original_rows_preserved':True,
        'classification':'committed_structure_retained' if fault=='postcommit_exit' else 'transaction_rolled_back',
        'store_activated':False,'new_usage':0})


def historical_module(relative, name):
    content = subprocess.check_output(['git','--no-optional-locks','show','bc68711:'+relative])
    module = types.ModuleType(name)
    module.__file__ = str(ROOT/relative)
    module.__package__ = name.rsplit('.',1)[0]
    exec(compile(content,module.__file__,'exec'),module.__dict__)
    return module, hashlib.sha256(content).hexdigest()


def test_verified_legacy_source_reads_and_copy_rejects(audit, lab):
    legacy, digest = historical_module('src/verdantrock_leads/multi_source/usage.py',
                                       'verdantrock_leads.multi_source._d2662_old_usage')
    ledger = legacy.UsageLedger(lab/'worker.sqlite3', initialize=False, clock=lambda:NOW)
    before=audit.snapshot(lab/'worker.sqlite3')
    summary=ledger.summary()
    assert summary['requests']==1 and summary['by_sku'][0]['status']=='reserved'
    # Original Store must still refuse to give this historical copy write authority.
    assert audit.probe_identity(lab/'worker.sqlite3',lab/'management.sqlite3',lab)['worker']=='authority_path_mismatch'
    assert audit.snapshot(lab/'worker.sqlite3')==before
    record('legacy_read', {'source_commit':'bc68711db4c53385f41844e71fd4bc2c710aaa35',
        'legacy_usage_sha256':digest,'summary':summary,'history':before,
        'read_scope':'historical UsageLedger source plus SQL plan/run/checkpoint snapshots',
        'binary_test':'BLOCKED','estimate_not_actual_bill':True})


@pytest.mark.parametrize('point',['before','after'])
def test_governed_reservation_commit_boundary(env,audit,point,monkeypatch):
    path, ledger=env
    key=str(uuid4())
    before=audit.snapshot(path)
    original=ledger.store.connect
    @contextmanager
    def interrupted(write=False):
        with original(write) as con:
            yield con
            if write and point=='before':raise RuntimeError('injected_before_commit')
        if write and point=='after':raise RuntimeError('injected_after_commit')
    with monkeypatch.context() as patch:
        patch.setattr(ledger.store,'connect',interrupted)
        with pytest.raises(RuntimeError,match='injected_'):
            reserve(ledger,binding(),key)
    if point=='before':
        assert audit.snapshot(path)==before
        record('reservation_before',{'rollback':True,'operation_id':key,'rows':0})
    else:
        with ledger.store.connect() as con:
            usage_id=con.execute('SELECT usage_id FROM usage_request_context WHERE operation_id=?',(key,)).fetchone()[0]
        recovered=open_governance(path).request(usage_id)
        assert reserve(open_governance(path),binding(),key)==recovered
        assert ledger.summary('company','company')['requests_charged']==1
        record('reservation_after',{'original_operation_id':key,'recovered':recovered,
            'after':audit.snapshot(path),'no_second_fact':True})


def test_unknown_consumption_and_old_writers_after_code_rollback(env,audit):
    from verdantrock_leads.multi_source.config import Limits
    from verdantrock_leads.multi_source.types import ProviderError
    from verdantrock_leads.worker.store import Store
    from verdantrock_leads.worker.contracts import WorkerError
    path,ledger=env
    first=reserve(ledger,binding())
    event(ledger,first,'SEND_INTENT');event(ledger,first,'HANDED_OFF')
    ledger.transition(first['usage_id'],'CONFIRMED',operation_id=first['operation_id'],
        evidence_sha256=hashlib.sha256((first['operation_id']+'CONFIRMED').encode()).hexdigest(),
        evidence_source='synthetic_transport',outcome='success')
    event(ledger,first,'SETTLED',source='synthetic_reconciler',amount=13)
    unknown=reserve(ledger,binding('MY',employee=STAFF,trigger='automatic',task='task-b',run='run-b'))
    ledger.clock=lambda:NOW+timedelta(seconds=2)
    event(ledger,unknown,'SEND_INTENT');event(ledger,unknown,'HANDED_OFF')
    event(ledger,unknown,'UNKNOWN',source='synthetic_reconciler')
    before=audit.snapshot(path)
    legacy,digest=historical_module('src/verdantrock_leads/multi_source/usage.py',
                                   'verdantrock_leads.multi_source._d2662_old_writer')
    legacy.time=types.SimpleNamespace(time=lambda:(NOW+timedelta(seconds=2)).timestamp())
    old=legacy.UsageLedger(path,initialize=False,clock=lambda:NOW)
    errors=[]
    for operation in [lambda:old.reserve('fixture','rekey-run','fixture_request','offline_simulation',0,
         Limits(max_requests_per_run=9,max_requests_per_day=9,monthly_budget_usd=1)),
         lambda:old.finish(unknown['usage_id'],'ok')]:
        with pytest.raises(sqlite3.DatabaseError) as error:operation()
        errors.append(str(error.value))
    with pytest.raises(ProviderError,match='release_evidence_required'):
        event(ledger,unknown,'RELEASED',source='synthetic_reconciler',decision=RELEASE_DECISION)
    with pytest.raises(ProviderError,match='unresolved_request'):
        reserve(ledger,binding(task='rekey-task',run='rekey-run'),request=unknown['operation_id'])
    assert audit.snapshot(path)==before
    # A new backup is evidence, not a second authority. Do not restore the earlier snapshot.
    copy=path.parent/'d2661_copy';copy.mkdir()
    receipt=audit.backup_database(path,copy/'worker.sqlite3',copy)
    with pytest.raises(WorkerError,match='authority_path_mismatch'):Store(copy/'worker.sqlite3')
    reopened=open_governance(path)
    assert reopened.request(unknown['usage_id'])['state']=='UNKNOWN'
    assert reopened.request(first['usage_id'])['state']=='SETTLED'
    summary=reopened.summary('company','company')
    assert summary['requests_charged']==2
    assert audit.snapshot(path)==before
    record('rollback_facts',{'source_sha256':digest,'states':[reopened.request(first['usage_id']),
        reopened.request(unknown['usage_id'])],'summary':summary,'legacy_errors':errors,
        'copy_receipt':receipt,'copy_authority_rejected':True,'before':before,
        'after':audit.snapshot(path),'restored_old_snapshot':False,
        'synthetic_only':True,'transport_calls':0})


def test_historical_worker_source_cannot_mutate_governed_queue(fence_env,audit):
    owner,service,fence,transport,_,_=fence_env
    context=claimed(fence_env)
    ticket=fence.prepare(context)
    owner.now+=timedelta(seconds=31)
    old,digest=historical_module('src/verdantrock_leads/worker/service.py',
                                'verdantrock_leads.worker._d2662_old_service')
    legacy=old.WorkerService(service.path,clock=lambda:owner.now)
    results=[]
    before=audit.snapshot(service.path)
    for name,call in [('tick',legacy.tick),('claim',lambda:legacy.claim('old-source-worker')),('recover',legacy.recover)]:
        try:
            call()
            code='returned'
        except Exception as error:
            code=type(error).__name__+':'+str(error)
        after=audit.snapshot(service.path)
        results.append({'action':name,'result':code,'unchanged':after==before})
        if after!=before:break
    record('historical_worker',{'source_commit':'bc68711','source_sha256':digest,
        'actions':results,'before':before,'after':after,'transport_count':transport.count,
        'run_id':context.execution_id,'usage_id':ticket.usage_id,
        'scope':'historical WorkerService source with current imported dependency modules; not old EXE'})
    assert all(v['unchanged'] for v in results), 'historical Worker source changed governed state'
    assert transport.count==0
