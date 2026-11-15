import pytest,hashlib,json
from test_d19_csv import publication, environment
from verdantrock_leads.api.auth import ApiError
from verdantrock_leads.worker.service import WorkerService
from verdantrock_leads.worker.runtime import ExecutionContext
from verdantrock_leads.worker.contracts import TaskSpec
from verdantrock_leads.worker.batch_commit import recover_committed_batch

@pytest.fixture
def owner_env(publication):
    from datetime import datetime,timedelta,timezone
    from uuid import uuid4
    import json,hmac,hashlib
    from test_d19_csv import pending
    from verdantrock_leads.management.owner_business import OwnerBusiness
    from verdantrock_leads.management.owner_runtime import OwnerRuntime,HostBinding
    from verdantrock_leads.config import load_config
    from verdantrock_leads.multi_source.service import migrate
    from verdantrock_leads.worker.runtime import Worker
    from verdantrock_leads.worker.service import WorkerService
    from verdantrock_leads.api.auth import ApiError
    p=publication;m=p['m'];original=pending(p);root=m.path.parent
    database=root/'leads.sqlite3'
    cfg=load_config('config');cfg.app.database_url='sqlite:///'+database.as_posix();migrate(cfg)
    business=OwnerBusiness(m,config_dir='config',pending_id=original['id'])
    key=b'z'*32
    runtime=OwnerRuntime(m,HostBinding(key,root,'a'*64,'b'*64),business,
                         policy_document_sha256='c'*64,code_sha256='d'*64)
    business.runtime=runtime
    token=None
    def call(operation,**kwargs):
        body=dict(operation=operation,**kwargs);raw=json.dumps(body).encode()
        sig=hmac.new(key,b'POST\n/v1/owner/control\n'+raw,hashlib.sha256).hexdigest()
        return runtime.control(body,sig,raw,token)
    def apply(action,payload,fail_final_receipt=False):
        op=str(uuid4());challenge=call('challenge',action=action,operation_id=op,payload=payload)
        old=runtime._record
        def fail(con,actor,key,digest,selected,result,**extra):
            if selected==action:raise ApiError('synthetic_final_journal_failure',503)
            return old(con,actor,key,digest,selected,result,**extra)
        if fail_final_receipt:runtime._record=fail
        try:
            result=call('apply',action=action,operation_id=op,payload=payload,challenge_id=challenge['challenge_id'],nonce=challenge['nonce'],
                        proof=dict(sid_sha256='a'*64,native_exe_sha256='b'*64,credential_verified=True))
        except ApiError:
            if not fail_final_receipt:raise
            runtime._record=old
            result=call('receipt',operation_id=op)
            assert result.get('recovered') is True
        finally:runtime._record=old
        return result
    enrollment=apply('enroll',dict(display_name='SYNTHETIC test-only Owner'))
    claim=enrollment['session_claim'];token=hmac.new(key,('owner-session\n'+claim['operation_id']+'|'+claim['sid_sha256']+'|'+claim['expires_at']).encode(),hashlib.sha256).hexdigest()
    until=(datetime.now(timezone.utc)+timedelta(minutes=30)).isoformat()
    reason='SYNTHETIC isolated approval; no actual source rights or human decision'
    apply('activate_policy',dict(document_sha256='c'*64,reason=reason,valid_until=until,external_requirement='no_external_dual_identified'))
    migrated=apply('migrate',dict(pending_id=original['id'],pending_revision=original['revision'],reason=reason),True)['result']
    base=dict(subject_id=migrated['id'],subject_sha256=migrated['value']['subject_sha256'],subject_revision=migrated['revision'],reason=reason,valid_until=until)
    review=apply('source_review',dict(base,lawful_use_confirmed=True,manual_source_review=True,external_requirement='no_external_dual_identified'))['result']
    seal_decision=apply('seal',base)['result']
    sealed=apply('execute_seal',dict(base,decision_id=seal_decision['id']))['result']
    assert sealed['value']['payload']['synthetic'] is True
    assert sealed['value']['payload']['protocol']=='official_csv_single_owner.v1'
    worker_decision=apply('worker_execution',dict(base,configuration_refs=business._configuration_refs()))['result']

    actor=runtime._actor(token)
    return dict(business=business,runtime=runtime,actor=actor,policy=runtime.require_policy(actor),
        payload=dict(base,decision_id=worker_decision['id']),management=m,apply=apply,call=call)

def queued(e):
    return e['business']._worker(e['actor'],e['payload'],e['policy'])

def projection(e):
    return e['business'].recover(e['actor'],'execute_worker',dict(e['payload'],operation_id='original-key'),e['policy'])

@pytest.mark.parametrize('state',['failed','needs_reconciliation'])
def test_actual_worker_state_not_queued(owner_env,state):
    e=owner_env;q=queued(e);w=WorkerService(e['business'].root/'worker.sqlite3',provider_registry=e['business'].worker_registry())
    r=w.claim('test');w.finish(r['execution_id'],r['lease_token'],state)
    v=projection(e)
    assert v['state']=='UNKNOWN' and v['worker_status']==state and v['usage'] is None

def test_partial_publication_without_binding_is_read_only(owner_env,monkeypatch):
    e=owner_env;m=e['management'];original=m._command
    def stop(actor,key,revision,action,*a,**kw):
        if action=='owner_worker_binding':raise ApiError('synthetic_boundary',503)
        return original(actor,key,revision,action,*a,**kw)
    with monkeypatch.context() as patch:
        patch.setattr(m,'_command',stop)
        with pytest.raises(ApiError):queued(e)
    root=e['business'].root;before={p:hashlib.sha256((root/p).read_bytes()).hexdigest() for p in ['management.sqlite3','worker.sqlite3']}
    v=projection(e)
    assert v['state']=='UNKNOWN' and v['reason']=='owner_binding_missing'
    assert v['publication']['worker_plan'] and v['publication']['worker_binding']
    assert before=={p:hashlib.sha256((root/p).read_bytes()).hexdigest() for p in before}
    from verdantrock_leads.management import owner_recovery
    def unavailable(*a,**kw):raise OSError('synthetic evidence unavailable')
    monkeypatch.setattr(owner_recovery,'publication_progress',unavailable)
    assert projection(e)['state']=='UNKNOWN'

def test_verified_target_pending_then_settled(owner_env,monkeypatch):
    e=owner_env;q=queued(e);w=WorkerService(e['business'].root/'worker.sqlite3',provider_registry=e['business'].worker_registry())
    run=w.claim('test');c=ExecutionContext(w,run);a=w.provider_registry.adapter
    b=a.batch(TaskSpec.model_validate(run['spec']));c.lock_version(a.source.observation_id)
    a.ingress.persist(b,execution_id=c.execution_id,plan_id=run['plan_id'],actor='synthetic-test',countries=['SG'])
    v=projection(e)
    assert v['state']=='COMMITTED_RECEIPT_PENDING',v
    before=hashlib.sha256(a.database.read_bytes()).hexdigest()
    monkeypatch.setattr(a.ingress,'persist',lambda *args,**kw:pytest.fail('no repeated ingress'))
    recover_committed_batch(c,b,a.ingress,prefix='received-ingress');recover_committed_batch(c,b,a.ingress,prefix='received-ingress')
    w.finish(c.execution_id,c.token,'completed')
    assert projection(e)['state']=='SETTLED'
    assert hashlib.sha256(a.database.read_bytes()).hexdigest()==before and w.budget()['requests']==0


def test_cached_queue_acknowledgment_refreshes_without_rewrite(owner_env,monkeypatch):
    e=owner_env;result=e['apply']('execute_worker',e['payload'])
    w=WorkerService(e['business'].root/'worker.sqlite3',provider_registry=e['business'].worker_registry())
    run=w.claim('test');w.finish(run['execution_id'],run['lease_token'],'needs_reconciliation')
    before=hashlib.sha256(e['management'].path.read_bytes()).hexdigest()
    receipt=e['call']('receipt',operation_id=result['operation_id'])
    assert receipt['result']['state']=='UNKNOWN' and receipt['result']['worker_status']=='needs_reconciliation'
    assert receipt['original_effect_result']['state']=='queued'
    assert hashlib.sha256(e['management'].path.read_bytes()).hexdigest()==before
    with e['management'].connect() as con:
        row=con.execute("SELECT * FROM objects WHERE kind='owner_action_intent' AND natural_key=?",(result['operation_id'],)).fetchone()
        intent=e['management']._row(row)
    monkeypatch.setattr(e['runtime'],'_record',lambda *a,**kw:pytest.fail('partial progress must not be finalized'))
    assert e['runtime']._recover_intent(intent,e['actor'])['state']=='unknown'


@pytest.mark.parametrize('field',['execution_id','plan_id','content_hash'])
def test_corrupt_target_receipt_remains_unknown(owner_env,field):
    import sqlite3
    e=owner_env;queued(e);w=WorkerService(e['business'].root/'worker.sqlite3',provider_registry=e['business'].worker_registry())
    run=w.claim('test');c=ExecutionContext(w,run);a=w.provider_registry.adapter
    b=a.batch(TaskSpec.model_validate(run['spec']));c.lock_version(a.source.observation_id)
    receipt=a.ingress.persist(b,execution_id=c.execution_id,plan_id=run['plan_id'],actor='synthetic-test',countries=['SG'])
    bad=dict(receipt);bad[field]='synthetic-corrupt'
    with sqlite3.connect(a.database) as con:con.execute('UPDATE business_ingress_receipts SET receipt_json=? WHERE execution_id=?',(json.dumps(bad),c.execution_id))
    result=projection(e)
    assert result['state']=='UNKNOWN' and not result['worker_committed']


def test_actual_revocation_blocks_repair_but_keeps_target(owner_env):
    e=owner_env;queued(e);w=WorkerService(e['business'].root/'worker.sqlite3',provider_registry=e['business'].worker_registry())
    run=w.claim('test');c=ExecutionContext(w,run);a=w.provider_registry.adapter
    b=a.batch(TaskSpec.model_validate(run['spec']));c.lock_version(a.source.observation_id)
    a.ingress.persist(b,execution_id=c.execution_id,plan_id=run['plan_id'],actor='synthetic-test',countries=['SG'])
    decision=e['management'].get(e['payload']['decision_id'])
    e['apply']('revoke',dict(target_id=decision['id'],revision=decision['revision'],reason='synthetic revocation'))
    before=hashlib.sha256(a.database.read_bytes()).hexdigest()
    with pytest.raises(Exception):recover_committed_batch(c,b,a.ingress,prefix='received-ingress')
    result=projection(e)
    assert result['state']=='UNKNOWN' and result['completion_blocked'] and result['target_receipt_present']
    assert hashlib.sha256(a.database.read_bytes()).hexdigest()==before
