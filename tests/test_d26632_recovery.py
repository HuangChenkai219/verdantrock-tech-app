import pytest
from verdantrock_leads.management.owner_recovery import classify

@pytest.mark.parametrize('status',['failed','needs_reconciliation','queued','running'])
def test_absence_is_unknown(status):
    v=classify({'id':'run','status':status},None,False)
    assert v['state']=='UNKNOWN' and v['worker_status']==status

@pytest.mark.parametrize('status,expected',[('running','COMMITTED_RECEIPT_PENDING'),('completed','SETTLED')])
def test_verified_receipt_classifies(status,expected):
    assert classify({'id':'run','status':status,'completion_verified':True}, {'committed':True},True)['state']==expected

def test_unverified_receipt_never_confirms():
    assert classify({'id':'run','status':'completed'},{'committed':True},False)['state']=='UNKNOWN'

from test_d12_reception import publication, environment
from test_d12_worker import approved
from verdantrock_leads.worker.runtime import ExecutionContext
from verdantrock_leads.worker.batch_commit import recover_committed_batch, verify_committed_receipt
from verdantrock_leads.worker.contracts import TaskSpec, WorkerError
from verdantrock_leads.lead_collection.contracts import fingerprint
from contextlib import contextmanager


def material(p,*,lease_seconds=30):
    worker,adapter,_=approved(p)
    run=worker.claim('recovery-test',lease_seconds=lease_seconds)
    context=ExecutionContext(worker,run)
    batch=adapter.batch(TaskSpec.model_validate(run['spec']))
    context.lock_version(adapter.source.observation_id)
    receipt=adapter.ingress.persist(batch,execution_id=context.execution_id,plan_id=run['plan_id'],
        actor='synthetic recovery fixture',countries=['SG'])
    return worker,adapter,context,batch,receipt


@pytest.mark.parametrize('field',['execution_id','plan_id','content_hash','snapshot_id'])
def test_mismatched_receipt_rejected(publication,field):
    w,a,c,b,receipt=material(publication)
    bad=dict(receipt);bad[field]='wrong'
    with pytest.raises(WorkerError):verify_committed_receipt(bad,b,execution_id=c.execution_id,
        plan_id=c.run['plan_id'],source=a.source,source_version=a.source.observation_id)


def test_repair_only_worker_no_target_write_and_idempotent(publication,monkeypatch):
    w,a,c,b,receipt=material(publication)
    import hashlib
    before=hashlib.sha256(a.database.read_bytes()).hexdigest()
    monkeypatch.setattr(a.ingress,'persist',lambda *args,**kw:pytest.fail('persist forbidden'))
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(max_workers=2) as pool:
        results=list(pool.map(lambda _:recover_committed_batch(c,b,a.ingress,prefix='received-ingress'),range(2)))
    assert results==[receipt,receipt]
    assert hashlib.sha256(a.database.read_bytes()).hexdigest()==before
    assert w.effects(c.execution_id)==len(b.records) and len(w.history())==1
    assert w.budget()['requests']==0


@pytest.mark.parametrize('blocked',['lease','rights'])
def test_invalid_authority_cannot_repair(publication,monkeypatch,blocked):
    w,a,c,b,receipt=material(publication)
    with w.store.connect() as con:before=con.execute('SELECT count(*) FROM worker_steps').fetchone()[0]
    if blocked=='lease':c.token='expired-token'
    else:
        @contextmanager
        def reject():raise ValueError('rights_revoked');yield
        monkeypatch.setattr(a.source,'admission_guard',reject)
    with pytest.raises((WorkerError,ValueError)):recover_committed_batch(c,b,a.ingress,prefix='received-ingress')
    with w.store.connect() as con:assert con.execute('SELECT count(*) FROM worker_steps').fetchone()[0]==before


def test_expired_lease_preserves_committed_target(publication,monkeypatch):
    from datetime import datetime,timezone
    import hashlib
    w,a,c,b,receipt=material(publication,lease_seconds=1)
    before=hashlib.sha256(a.database.read_bytes()).hexdigest()
    expired=datetime.fromtimestamp(c.run['lease_until']+.01,timezone.utc)
    monkeypatch.setattr(w,'clock',lambda:expired)
    with pytest.raises(WorkerError) as error:
        recover_committed_batch(c,b,a.ingress,prefix='received-ingress')
    assert error.value.code=='lease_lost'
    assert hashlib.sha256(a.database.read_bytes()).hexdigest()==before
    assert w.budget()['requests']==0
