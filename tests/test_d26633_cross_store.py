"""Actual service/database/process boundaries; no network or original workspace."""
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict
from datetime import datetime,timedelta,timezone
import hashlib
import json
import os
from pathlib import Path
import re
import sqlite3
import subprocess
import sys
import time
from uuid import uuid4

import pytest
from test_d26632_owner import owner_env,publication,environment
from test_d26_4_fence import env as standing_env,claimed
from verdantrock_leads.worker.service import WorkerService
from verdantrock_leads.worker.runtime import Worker,ExecutionContext
from verdantrock_leads.worker.contracts import WorkerError
from verdantrock_leads.management.publication import PublicationService
from verdantrock_leads.multi_source.types import ProviderError

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'docs/d26/evidence/d26_6_3_3'


def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()


def snapshot(root):
    result={}
    for name in ['management.sqlite3','management/management.db','worker.sqlite3','leads.sqlite3']:
        p=root/name
        if not p.exists():continue
        with sqlite3.connect(p.resolve().as_uri()+'?mode=ro',uri=True) as con:
            con.row_factory=sqlite3.Row;con.execute('PRAGMA query_only=ON')
            tables={r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            data=dict(path=str(p),sha256=sha(p),quick_check=con.execute('PRAGMA quick_check').fetchone()[0],
                foreign_key_check=[list(r) for r in con.execute('PRAGMA foreign_key_check')])
            for table in ['objects','commands','audit','worker_plans','worker_runs','worker_steps','worker_commands',
                          'worker_events','provider_usage','usage_request_context','usage_request_buckets',
                          'usage_request_events','worker_execution_refs','business_ingress_receipts','acra_candidates']:
                if table not in tables:continue
                rows=[dict(r) for r in con.execute('SELECT * FROM '+table)]
                if table=='objects':
                    rows=[dict(id=r['id'],kind=r['kind'],revision=r['revision'],
                        value_sha256=hashlib.sha256(r['value'].encode()).hexdigest(),
                        status=json.loads(r['value']).get('status')) for r in rows]
                elif table=='commands':
                    rows=[dict(actor=r['actor'],operation_id=r['operation_id'],digest=r['digest'],
                        result_sha256=hashlib.sha256(r['result'].encode()).hexdigest()) for r in rows]
                elif table=='acra_candidates':rows=[dict(id=r['id']) for r in rows]
                for r in rows:
                    r.pop('lease_token',None);r.pop('intent_sha256',None)
                data[table]=rows
            result[name]=data
    return result


class Evidence:
    def __init__(self,request):
        self.name=re.sub('[^a-zA-Z0-9_-]','_',request.node.name)
        folder=OUT/Path(request.config.option.basetemp).name
        folder.mkdir(exist_ok=True)
        self.path=folder/(self.name+'.json');assert not self.path.exists()
        self.data=dict(node=request.node.nodeid,synthetic=True,real_network=False,steps=[])
    def add(self,point,**data):self.data['steps'].append(dict(point=point,**data))
    def state(self,point,root):self.add(point,databases=snapshot(root))
    def save(self):self.path.write_text(json.dumps(self.data,indent=2)+'\n',encoding='utf-8')


@pytest.fixture
def evidence(request,monkeypatch):
    def forbidden(*a,**kw):raise AssertionError('d26633_network_forbidden')
    monkeypatch.setattr('socket.socket.connect',forbidden)
    monkeypatch.setattr('socket.socket.connect_ex',forbidden)
    monkeypatch.setattr('socket.create_connection',forbidden)
    value=Evidence(request)
    try:yield value
    finally:value.save()


def owner_request(e,mode,**extra):
    return dict(safety='synthetic-only-d26633',kind='owner',root=str(e['business'].root),
        pending_id=e['business'].pending_id,actor=e['actor'].model_dump(mode='json'),
        clock=datetime.now(timezone.utc).isoformat(),mode=mode,payload=e['payload'],**extra)


def launch(q,tmp_path,name,evidence,*,wait=True,expected=73):
    q=dict(q);claim=q.pop('claimed',None)
    p=tmp_path/(name+'.request.json');p.write_text(json.dumps(q),encoding='utf-8')
    assert p.resolve().is_relative_to(ROOT/'.pytest-tmp')
    process=subprocess.Popen([sys.executable,'-B','-X','utf8',str(ROOT/'scripts/d26633_fault_probe.py'),str(p)],
        cwd=ROOT,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,encoding='utf-8',
        creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    if claim is not None:process.stdin.write(json.dumps(claim))
    process.stdin.close();process.stdin=None
    if not wait:return process,p
    finish_probe(process,p,evidence,expected)
    return p


def finish_probe(process,p,evidence,expected):
    stdout,stderr=process.communicate(timeout=60)
    trace=p.with_suffix('.trace.jsonl')
    events=[json.loads(line) for line in trace.read_text().splitlines()] if trace.exists() else []
    evidence.add('subprocess_exit',pid=process.pid,exit_code=process.returncode,expected=expected,
        events=events,stdout=stdout,stderr=stderr)
    assert process.returncode==expected,stderr
    if expected==73:assert any(v.get('exit_code')==73 for v in events)
    return events


def await_point(p,point):
    until=time.monotonic()+45
    while time.monotonic()<until:
        trace=p.with_suffix('.trace.jsonl')
        if trace.exists() and any(json.loads(line)['point']==point for line in trace.read_text().splitlines()):return
        time.sleep(.02)
    raise AssertionError('deterministic_barrier_not_reached')


def worker(e,clock):
    return WorkerService(e['business'].root/'worker.sqlite3',provider_registry=e['business'].worker_registry(),clock=lambda:clock)


def execute(e):
    r=e['apply']('execute_worker',e['payload'])
    return r['operation_id'],r['result']['run_id']


def assert_no_new_usage(w,run_id):
    assert len(w.history())==1
    assert w.history()[0]['execution_id']==run_id
    assert w.budget()['requests']==0


def test_A_owner_decision_crash_before_management_commit(owner_env,tmp_path,evidence):
    e=owner_env;root=e['business'].root;key=str(uuid4())
    payload=dict(e['payload'],configuration_refs=e['business']._configuration_refs())
    payload.pop('decision_id')
    before=snapshot(root);evidence.add('A/before',operation_id=key,run_id=None,usage_id='N/A',databases=before)
    q=owner_request(e,'management-before-commit',operation_id=key);q['payload']=payload
    launch(q,tmp_path,'A',evidence)
    after=snapshot(root);evidence.add('A/reopened',databases=after,recovery='NOT_COMMITTED_proven_by_transaction_rollback')
    for db in before:
        for table in ['objects','commands','audit','worker_runs','worker_steps','provider_usage','business_ingress_receipts']:
            assert after[db].get(table)==before[db].get(table)
    with e['management'].connect() as con:assert con.execute('SELECT 1 FROM commands WHERE operation_id=?',(key,)).fetchone() is None


@pytest.mark.parametrize('boundary',['before-worker','after-worker','after-bind','owner-journal'])
def test_B_publication_and_owner_journal_crash_original_keys(owner_env,tmp_path,evidence,boundary):
    e=owner_env;root=e['business'].root;key=str(uuid4())
    evidence.state('B/before',root)
    launch(owner_request(e,boundary,operation_id=key),tmp_path,'B',evidence)
    evidence.state('B/after_crash_reopened',root)
    progress=e['call']('receipt',operation_id=key)
    assert progress['state']=='unknown' and progress['result']['state']=='UNKNOWN'
    pub=progress['result']['publication'];assert pub
    evidence.add('B/read_only_recovery',operation_id=key,usage_id='N/A',projection=progress)
    # The ordinary Worker intentionally stays unassembled before Owner binding.
    # Explicit Publication recovery uses the same reviewed capture as _worker,
    # not a fallback fixture registry or a new execution authority.
    from verdantrock_leads.worker.owner_csv_provider import OwnerCsvProvider,OwnerCsvRegistry
    seal=e['business']._valid_seals(e['payload']['subject_id'])[-1]
    assert seal['value']['payload']['synthetic'] is True
    adapter=OwnerCsvProvider(management=e['management'],database=root/'leads.sqlite3',config_dir=ROOT/'config',
        capture_id=seal['id'],runtime=e['runtime'])
    adapter.source.execution_decision_id=e['payload']['decision_id']
    w=WorkerService(root/'worker.sqlite3',provider_registry=OwnerCsvRegistry(adapter))
    original_count=len(w.plans())
    publication=PublicationService(e['management'],w,isolated_root=root)
    row=e['management'].get(pub['id'])
    # Explicit fixed-Key handoff repair, never invoked by the query above.
    if row['value']['status']=='publishing':publication.reconcile(e['actor'],row['id'])
    if pub['worker_binding'] and not row['value'].get('handoff'):
        from verdantrock_leads.lead_collection.contracts import fingerprint
        handoff_key='owner-publish-'+e['payload']['decision_id']+'-handoff'
        with e['management'].connect() as con:
            prior=con.execute('SELECT digest,result FROM commands WHERE actor=? AND operation_id=?',
                (e['actor'].employee_id,handoff_key)).fetchone()
        # M3 _update increments once in the committed intent. Reconstruct only
        # if the ORIGINAL command digest proves the exact previous If-Match.
        original_revision=str(int(json.loads(prior['result'])['revision'])-1)
        assert prior['digest']==fingerprint(dict(action='handoff_intent',target=row['id'],payload={},revision=original_revision))
        publication.handoff(e['actor'],handoff_key,row['id'],original_revision)
        evidence.add('B/original_handoff_request_replayed',operation_id=handoff_key,expected_revision=original_revision,
            digest_verified=True)
    result=e['business']._worker(e['actor'],e['payload'],e['policy'])
    again=e['business']._worker(e['actor'],e['payload'],e['policy'])
    assert result['run_id']==again['run_id']
    assert len(w.plans())==original_count+(1 if boundary=='before-worker' else 0)
    assert_no_new_usage(w,result['run_id'])
    assert Worker(w).run_once()
    receipt=e['call']('receipt',operation_id=key)
    assert receipt['result']['state']=='SETTLED' and receipt['operation_id']==key
    assert e['call']('receipt',operation_id=key)['result']['run_id']==result['run_id']
    evidence.add('B/recovered_original_operation',operation_id=key,run_id=result['run_id'],usage_id='N/A',receipt=receipt)
    evidence.state('B/final',root)


@pytest.mark.parametrize('boundary',['target-after-record','target-before-commit'])
def test_C_local_target_uncommitted_process_crash_is_not_retried(owner_env,tmp_path,evidence,boundary):
    e=owner_env;key,run_id=execute(e);q=owner_request(e,boundary,run_id=run_id)
    evidence.add('C/local_before',operation_id=key,run_id=run_id,usage_id='N/A')
    evidence.state('C/local_before_databases',e['business'].root)
    launch(q,tmp_path,'C-local',evidence)
    w=worker(e,datetime.fromisoformat(q['clock'])+timedelta(seconds=6));adapter=w.provider_registry.adapter
    assert adapter.ingress.receipt('sg_acra',run_id) is None
    assert w.run(run_id)['checkpoint']['step']==0
    progress=e['call']('receipt',operation_id=key)
    assert progress['result']['state']=='UNKNOWN'
    # Even though this injected crash rolled back, the normal runtime has no receipt proof.
    assert w.recover()==1
    assert Worker(w).run_once()
    assert w.run(run_id)['status']=='needs_reconciliation'
    assert adapter.ingress.receipt('sg_acra',run_id) is None
    assert_no_new_usage(w,run_id)
    evidence.add('C/local_unknown',projection=progress)
    evidence.state('C/local_final',e['business'].root)


@pytest.mark.parametrize('boundary',['target-after-commit','target-step-uncommitted','target-step-committed'])
def test_D_target_committed_reopen_and_two_process_repairs(owner_env,tmp_path,evidence,boundary):
    e=owner_env;key,run_id=execute(e);q=owner_request(e,boundary,run_id=run_id)
    evidence.add('D/original_ids',operation_id=key,run_id=run_id,usage_id='N/A')
    evidence.state('D/before_crash',e['business'].root)
    launch(q,tmp_path,'D-crash',evidence)
    w=worker(e,datetime.fromisoformat(q['clock']));adapter=w.provider_registry.adapter
    receipt=adapter.ingress.receipt('sg_acra',run_id);assert receipt and receipt['execution_id']==run_id
    progress=e['call']('receipt',operation_id=key)
    assert progress['result']['state']=='COMMITTED_RECEIPT_PENDING'
    before=snapshot(e['business'].root);target_before=sha(adapter.database)
    evidence.add('D/target_committed',projection=progress,databases=before)
    restarted_clock=datetime.fromisoformat(q['clock'])+timedelta(seconds=6)
    w=worker(e,restarted_clock);assert w.recover()==1
    claim=w.claim('restarted-worker',lease_seconds=30);assert claim['execution_id']==run_id
    repair=dict(q,mode='repair',clock=restarted_clock.isoformat(),claimed=claim)
    children=[launch(repair,tmp_path,'D-repair-'+str(i),evidence,wait=False) for i in range(2)]
    for child,path in children:finish_probe(child,path,evidence,0)
    assert sha(adapter.database)==target_before
    run=w.run(run_id);assert run['checkpoint']['step']==1
    w.finish(run_id,claim['lease_token'],'completed')
    assert e['call']('receipt',operation_id=key)['result']['state']=='SETTLED'
    assert_no_new_usage(w,run_id)
    with w.store.connect() as con:
        assert con.execute("SELECT count(*) FROM worker_steps WHERE run_id=? AND step_key='received-ingress-complete'",(run_id,)).fetchone()[0]==1
    evidence.state('D/final_reopened',e['business'].root)


@pytest.mark.parametrize('block',['lease','owner-revoked'])
def test_D_authority_changes_at_management_admission_barrier(owner_env,tmp_path,evidence,block):
    e=owner_env;key,run_id=execute(e);q=owner_request(e,'target-after-commit',run_id=run_id)
    launch(q,tmp_path,'D-block-crash',evidence)
    restarted_clock=datetime.fromisoformat(q['clock'])+timedelta(seconds=6)
    w=worker(e,restarted_clock);assert w.recover()==1
    claim=w.claim('restarted-worker',lease_seconds=5);assert claim['execution_id']==run_id
    before=w.run(run_id)['checkpoint']
    target_before=sha(w.provider_registry.adapter.database)
    repair=dict(q,mode='repair-barrier',expect_block=True,clock=restarted_clock.isoformat(),claimed=claim)
    child,path=launch(repair,tmp_path,'D-block-repair',evidence,wait=False)
    await_point(path,'worker_locked_before_management_admission')
    if block=='owner-revoked':
        decision=e['management'].get(e['payload']['decision_id'])
        e['apply']('revoke',dict(target_id=decision['id'],revision=decision['revision'],reason='SYNTHETIC revoke during recovery'))
    path.with_suffix('.go').write_text(json.dumps(dict(advance_seconds=6 if block=='lease' else 0)))
    events=finish_probe(child,path,evidence,0)
    assert any(r['point']=='repair_blocked' for r in events)
    if block=='lease':assert events[-1]['code']=='lease_lost'
    assert w.run(run_id)['checkpoint']==before and sha(w.provider_registry.adapter.database)==target_before
    assert_no_new_usage(w,run_id)
    evidence.add('D/blocked',operation_id=key,run_id=run_id,usage_id='N/A',reason=block)
    evidence.state('D/blocked_reopened',e['business'].root)


def test_two_worker_processes_only_one_claim(owner_env,tmp_path,evidence):
    e=owner_env;key,run_id=execute(e);q=owner_request(e,'claim',run_id=run_id)
    children=[launch(q,tmp_path,'claim-'+str(i),evidence,wait=False) for i in range(2)]
    for _,path in children:path.with_suffix('.go').write_text('{}')
    claims=[event for child,path in children for event in finish_probe(child,path,evidence,0) if event['point']=='claim']
    assert [r['run_id'] for r in claims].count(run_id)==1
    assert [r['run_id'] for r in claims].count(None)==1
    w=worker(e,datetime.fromisoformat(q['clock']));assert_no_new_usage(w,run_id)
    evidence.add('two_workers',operation_id=key,run_id=run_id,usage_id='N/A',claims=claims)
    evidence.state('two_workers/reopened',e['business'].root)


@pytest.mark.parametrize('boundary',['reserved','intent','handoff-uncommitted','handed-off','confirmed'])
def test_C_E_governed_usage_process_crash_preserves_original_fact(standing_env,tmp_path,evidence,boundary):
    m,service,fence,transport,plan,_=standing_env
    context=claimed(standing_env,key='d26633-usage-original')
    root=service.path.parent
    q=dict(safety='synthetic-only-d26633',kind='fence',root=str(root),clock=m.now.isoformat(),mode=boundary,
        manifest=m.manifest,route=asdict(fence.route),run_id=context.execution_id,claimed=context.run)
    evidence.state('C_E/before',root)
    launch(q,tmp_path,'C-E',evidence)
    original=fence.receipt(context.execution_id)['request'];usage_id=original['usage_id']
    operation_id=original['operation_id']
    assert original['state']=={'reserved':'RESERVED','intent':'SEND_INTENT','handoff-uncommitted':'SEND_INTENT','handed-off':'HANDED_OFF','confirmed':'CONFIRMED'}[boundary]
    with service.store.connect() as con:
        first=[tuple(r) for r in con.execute('SELECT * FROM provider_usage')]
    evidence.add('C_E/original_ids',operation_id=operation_id,run_id=context.execution_id,usage_id=usage_id,
        target='NOT_APPLICABLE_no_BusinessIngress_in_fence_route',request=original)
    from verdantrock_leads.worker.execution_fence import ExecutionFence,SyntheticTransport
    reopened=WorkerService(service.path,clock=lambda:m.now)
    restarted=ExecutionFence(reopened,m.open_runtime(),fence.route,SyntheticTransport())
    assert restarted.receipt(context.execution_id)['request']==original
    m.now+=timedelta(seconds=31)
    assert reopened.recover()==1
    if boundary=='reserved':
        assert restarted.ledger.request(usage_id)['state']=='RESERVED'
        assert Worker(reopened).run_once()
        assert restarted.ledger.request(usage_id)['state']=='CONFIRMED' and restarted.transport.count==1
    elif boundary=='confirmed':
        assert reopened.run(context.execution_id)['status']=='completed'
        assert not Worker(reopened).run_once() and restarted.transport.count==0
    else:
        assert reopened.run(context.execution_id)['status']=='needs_reconciliation'
        request=restarted.ledger.request(usage_id);assert request['state']=='UNKNOWN'
        # Budget occupancy and concurrency are checked in the same authoritative ledger.
        with reopened.store.connect() as con:
            assert restarted.ledger._bucket_totals(con,'company','company',m.now)['concurrency']==1
            bound=json.loads(con.execute('SELECT binding_json FROM usage_request_context WHERE usage_id=?',(usage_id,)).fetchone()[0])
        summary=restarted.ledger.summary('company','company')
        assert summary['requests_charged']==1 and summary['released']==0
        assert not Worker(reopened).run_once()
        old_lease=ExecutionContext(reopened,context.run)
        with pytest.raises(WorkerError,match='lease_lost'):restarted.handoff(old_lease,None)
        with pytest.raises(ProviderError,match='release_evidence_required'):
            restarted.ledger.transition(usage_id,'RELEASED',operation_id=operation_id,evidence_sha256='f'*64,evidence_source='synthetic_reconciler')
        bound.update(task='rekey-task',run='rekey-run')
        with pytest.raises(ProviderError,match='unresolved_request'):
            restarted.ledger.reserve(bound,operation_id=str(uuid4()),operation='query',sku='query',
                request_sha256=restarted.receipt(context.execution_id)['reference']['normalized_request_hash'])
        assert restarted.ledger.request(usage_id)['state']=='UNKNOWN' and restarted.transport.count==0
    assert len(reopened.history())==1 and reopened.run(context.execution_id)['execution_id']==context.execution_id
    with reopened.store.connect() as con:assert [tuple(r) for r in con.execute('SELECT * FROM provider_usage')]==first
    evidence.add('C_E/reopened',operation_id=operation_id,run_id=context.execution_id,usage_id=usage_id,
        receipt=restarted.receipt(context.execution_id),transport_calls_after_restart=restarted.transport.count)
    evidence.state('C_E/final',root)
