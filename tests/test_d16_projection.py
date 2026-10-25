"""Synthetic-only D16 projection sealing; no real capture/authorization/network."""
from datetime import datetime,timedelta,timezone
from hashlib import sha256
import json
from uuid import uuid4
import pytest
from test_d12_reception import publication,environment
from test_d13_datastore import packet


def materials():
    raw,_=packet();value=json.loads(raw)
    # A real host discards raw; this distinct synthetic wire proves dual hashes.
    wire=b' '+raw;captured=datetime.now(timezone.utc)-timedelta(seconds=10)
    proof=dict(dataset_id='d_c0650f23e94c42e7a20921f4c5b75c24',wire_sha256=sha256(wire).hexdigest(),
        projection_sha256=sha256(raw).hexdigest(),request_sha256='11abaed12abeac4888a44344a03ba60fae0622041ab80d0a45684a1a9d7a741f',
        intent_sha256='1'*64,result_sha256='2'*64,host_sha256='3'*64,owner_approval_id=str(uuid4()),
        captured_at=captured.isoformat(),retention_until=(captured+timedelta(days=30)).isoformat())
    return raw,proof


def approve(p,raw,proof):
    from verdantrock_leads.lead_collection.acra_projection import synthetic_review_subject
    from verdantrock_leads.management.contracts import AuthorizationRequest,ApprovalDecision
    subject=synthetic_review_subject(raw,proof,config_dir='config');now=datetime.now(timezone.utc)
    request=AuthorizationRequest(scope=p['e']['spec'].scope,kind='one_time',valid_from=now,
        valid_until=now+timedelta(minutes=30),maximum_requests=0,maximum_daily_requests=0,
        maximum_cost_microusd=0,minimum_interval_seconds=1,source_version=subject['source_version'],
        license_reference='acra-projection-review-sha256:'+subject['sha256'])
    row=p['m'].request_authorization(p['actors']['researcher'],'d16-request',request)
    row=p['m'].decision(p['actors']['admin'],'d16-approve',row['revision'],row['id'],
        ApprovalDecision(action='approve',reason='SYNTHETIC projection review, no real authorization'))
    return subject,row


def seal(p,raw=None,proof=None,key='d16-seal'):
    from verdantrock_leads.lead_collection.acra_projection import receive_synthetic_projection
    if raw is None:raw,proof=materials()
    subject,approval=approve(p,raw,proof)
    result=receive_synthetic_projection(p['m'],p['actors']['admin'],key,projection=raw,proof=proof,
        authorization_id=approval['id'],authorization_revision=approval['revision'],config_dir='config')
    return result,raw,proof,approval


def test_projection_has_real_canonical_seal_and_same_key_receipt(publication):
    from verdantrock_leads.lead_collection.acra_projection import receive_synthetic_projection
    from verdantrock_leads.lead_collection.acra_reception import AcraReception,capture_receipt
    row,raw,proof,a=seal(publication);p=publication
    again=receive_synthetic_projection(p['m'],p['actors']['admin'],'d16-seal',projection=raw,proof=proof,
        authorization_id=a['id'],authorization_revision=a['revision'],config_dir='config')
    assert row==again and row['kind']=='acra_observation_seal'
    payload=row['value']['payload'];assert payload['protocol']=='datastore_reviewed_projection' and payload['synthetic']
    assert payload['source_version']=='datastore-observation-sha256:'+proof['wire_sha256']
    assert payload['projection_evidence']['wire_sha256']!=payload['projection_evidence']['projection_sha256']
    assert list(AcraReception(p['m'],row['id'],config_dir='config')._rows())[0][0].synthetic
    assert capture_receipt(p['m'],p['actors']['admin'],'d16-seal')['state']=='completed'
    with p['m'].connect() as con:
        assert con.execute("SELECT count(*) FROM objects WHERE kind='acra_observation_seal'").fetchone()[0]==1


@pytest.mark.parametrize('case',['hash','dataset','request','expired_capture','field','wrong_revision','expired_approval','wrong_reviewer','unauthorized','unknown_capture','rights'])
def test_invalid_projection_or_review_never_seals(publication,monkeypatch,case):
    from verdantrock_leads.lead_collection import acra_projection as b
    from verdantrock_leads.api.auth import ApiError
    p=publication;raw,proof=materials();_,a=approve(p,raw,proof);actor=p['actors']['admin'];revision=a['revision']
    if case=='hash':raw+=b' '
    if case=='dataset':proof['dataset_id']='wrong'
    if case=='request':proof['request_sha256']='0'*64
    if case=='expired_capture':proof['retention_until']='2000-01-01T00:00:00+00:00'
    if case=='field':
        v=json.loads(raw);v['result']['records'][0]['phone']='NOT PERMITTED';raw=json.dumps(v).encode();proof['projection_sha256']=sha256(raw).hexdigest()
    if case=='wrong_revision':revision='0'
    if case=='expired_approval':monkeypatch.setattr(b,'utcnow',lambda:datetime.now(timezone.utc)+timedelta(hours=1))
    if case=='wrong_reviewer':actor=p['actors']['researcher']
    if case=='unauthorized':actor=p['actors']['readonly']
    if case=='unknown_capture':proof['result_sha256']='9'*64
    if case=='rights':
        original=b.rights_for;monkeypatch.setattr(b,'rights_for',lambda *a:original(*a).model_copy(update={'fields':[]}))
    with pytest.raises((ValueError,ApiError)):
        b.receive_synthetic_projection(p['m'],actor,'d16-denied',projection=raw,proof=proof,
            authorization_id=a['id'],authorization_revision=revision,config_dir='config')
    assert p['m'].list('acra_observation_seal')['items']==[]


def test_transaction_rollback_and_original_key_lookup(publication,monkeypatch):
    from verdantrock_leads.lead_collection.acra_projection import receive_synthetic_projection
    from verdantrock_leads.lead_collection.acra_reception import capture_receipt
    p=publication;raw,proof=materials();_,a=approve(p,raw,proof);old=p['m']._insert
    def fail(con,kind,*args,**kw):
        value=old(con,kind,*args,**kw)
        if kind=='acra_observation_seal':raise RuntimeError('SYNTHETIC interrupted transaction')
        return value
    monkeypatch.setattr(p['m'],'_insert',fail)
    with pytest.raises(RuntimeError):receive_synthetic_projection(p['m'],p['actors']['admin'],'d16-rollback',
        projection=raw,proof=proof,authorization_id=a['id'],authorization_revision=a['revision'],config_dir='config')
    assert p['m'].list('acra_observation_seal')['items']==[]
    assert capture_receipt(p['m'],p['actors']['admin'],'d16-rollback')['state']=='not_found'


def test_revocation_blocks_existing_seal_but_receipt_is_readable(publication):
    from verdantrock_leads.management.contracts import ApprovalDecision
    from verdantrock_leads.lead_collection.acra_reception import AcraReception,capture_receipt
    p=publication;row,_,_,a=seal(p)
    p['m'].decision(p['actors']['admin'],'d16-revoke',a['revision'],a['id'],ApprovalDecision(action='revoke',reason='Synthetic grant revoked'))
    source=AcraReception(p['m'],row['id'],config_dir='config')
    assert source.summary()['allowed_fields']==[]
    assert capture_receipt(p['m'],p['actors']['admin'],'d16-seal')['state']=='completed'


def test_real_entry_without_a_capture_cannot_seal(publication):
    from verdantrock_leads.lead_collection.acra_projection import receive_pending_projection
    p=publication
    with pytest.raises(ValueError):receive_pending_projection(p['m'],p['actors']['admin'],'d16-no-capture',
        authorization_id=str(uuid4()),authorization_revision='1',config_dir='config')
    assert p['m'].list('acra_observation_seal')['items']==[]


def test_new_key_cannot_create_second_seal_for_same_capture(publication):
    from verdantrock_leads.lead_collection.acra_projection import receive_synthetic_projection
    from verdantrock_leads.api.auth import ApiError
    p=publication;_,raw,proof,a=seal(p)
    with pytest.raises(ApiError,match='duplicate_identity'):receive_synthetic_projection(p['m'],p['actors']['admin'],'d16-second-key',
        projection=raw,proof=proof,authorization_id=a['id'],authorization_revision=a['revision'],config_dir='config')
    assert len(p['m'].list('acra_observation_seal')['items'])==1


def test_worker_ingress_query_and_reopen_use_existing_interfaces(publication,monkeypatch):
    from verdantrock_leads.lead_collection.acra_reception import AcraReception
    from verdantrock_leads.lead_collection.service import LeadCollectionService
    from verdantrock_leads.lead_collection.contracts import LeadQuery
    from verdantrock_leads.worker.runtime import Worker
    import test_d12_worker
    p=publication
    def receive(p):
        row,*_=seal(p)
        return AcraReception(p['m'],row['id'],config_dir='config'),row
    monkeypatch.setattr(test_d12_worker,'receive',receive)
    worker,adapter,service=test_d12_worker.approved(p)
    assert Worker(worker).run_once();run=worker.history()[0];result=worker.compiled_result(run['execution_id'])
    assert run['status']=='completed' and run['receipt']['actual_requests']==0
    assert result['ingested'] and result['synthetic'] and not result['business_ingested']
    assert result['persistence']['counts']['created']==1
    from verdantrock_leads.lead_collection.business_ingress import BusinessIngress
    original=BusinessIngress(adapter.database,adapter.source).receipt('sg_acra',run['execution_id'])
    assert original['committed']
    leads=LeadCollectionService(adapter.database,p['e']['tmp']/'map.sqlite3',config_dir='config')
    rows=leads.query(LeadQuery(country_code='SG',provider='sg_acra')).items
    assert len(rows)==1 and rows[0].synthetic and rows[0].storage_scope=='synthetic_test'
    # New service objects read committed target/receipt, never replay writes.
    reopened=AcraReception(p['m'],adapter.source.capture_id,config_dir='config')
    assert list(reopened._rows())[0][0].source_version==adapter.source._payload()['payload']['source_version']
    assert BusinessIngress(adapter.database,reopened).receipt('sg_acra',run['execution_id'])==original
    assert not p['e']['transport'].calls


def test_approved_projection_available_through_desktop_query_api(publication,monkeypatch):
    from fastapi.testclient import TestClient
    from verdantrock_leads.api.app import create_app
    from verdantrock_leads.api.contracts import ApiSettings
    from verdantrock_leads.lead_collection.acra_reception import AcraReception
    from verdantrock_leads.worker.runtime import Worker
    import test_d12_worker
    p=publication
    def receive(p):
        row,*_=seal(p)
        return AcraReception(p['m'],row['id'],config_dir='config'),row
    monkeypatch.setattr(test_d12_worker,'receive',receive)
    worker,adapter,service=test_d12_worker.approved(p);assert Worker(worker).run_once()
    settings=ApiSettings(mode='development',isolated_root=p['e']['tmp'],database=adapter.database,
        osm_database=p['e']['tmp']/'map.sqlite3',worker_database=worker.path)
    with TestClient(create_app(settings,management=p['m'],publication=service)) as c:
        h={'Authorization':'Bearer '+p['tokens']['admin']}
        assert c.get('/v1/leads').status_code==401
        response=c.get('/v1/leads?country_code=SG&provider=sg_acra',headers=h)
        assert response.status_code==200,response.text
        rows=response.json()['data']['items'];assert len(rows)==1 and rows[0]['synthetic']
        detail=c.get('/v1/leads/'+rows[0]['id'],headers=h)
        assert detail.status_code==200,detail.text
        status=c.get('/v1/experience/acra-reception',headers=h)
        assert status.json()['data']['seal']['protocol']=='datastore_reviewed_projection'
        assert status.json()['data']['seal']['synthetic'] and not status.json()['data']['can_execute']


def test_processing_code_change_blocks_existing_seal(publication,monkeypatch):
    from verdantrock_leads.lead_collection import acra_projection as b
    from verdantrock_leads.lead_collection.acra_reception import AcraReception
    row,*_=seal(publication);monkeypatch.setattr(b,'processing_sha',lambda:'0'*64)
    assert AcraReception(publication['m'],row['id'],config_dir='config').summary()['allowed_fields']==[]


def test_unknown_capture_status_is_rejected_by_real_evidence_verifier(tmp_path,monkeypatch):
    from test_d14_capture import successful_capture
    from verdantrock_leads.lead_collection import acra_projection as b
    h,_,_,_=successful_capture(tmp_path,monkeypatch)
    result=h.load(h.OUT/'result.json');result['status']='interrupted_unknown_stopped'
    (h.OUT/'result.json').write_text(json.dumps(result))
    # Only the fixed capture SOURCE is replaced by the same real verifier over
    # synthetic host evidence. No bridge authenticity check is skipped.
    monkeypatch.setattr(b,'fixed_capture',lambda:(h.verified_projection()[0],{}))
    with pytest.raises(ValueError,match='capture_evidence_invalid'):b.pending_review_subject(config_dir='config')


def test_validation_failure_has_no_success_receipt_and_safe_failure_audit(publication):
    from verdantrock_leads.lead_collection.acra_projection import receive_synthetic_projection
    p=publication;raw,proof=materials();_,a=approve(p,raw,proof)
    with pytest.raises(ValueError):receive_synthetic_projection(p['m'],p['actors']['admin'],'d16-hash-failure',
        projection=raw+b' ',proof=proof,authorization_id=a['id'],authorization_revision=a['revision'],config_dir='config')
    with p['m'].connect() as con:
        rows=con.execute("SELECT result,detail FROM audit WHERE action='acra_projection_validation'").fetchall()
        assert len(rows)==1 and rows[0]['result']=='invalid_projection_or_review'
        assert '202600001A' not in rows[0]['detail']
        assert not con.execute("SELECT 1 FROM commands WHERE operation_id='d16-hash-failure'").fetchone()


def test_new_projection_worker_recovers_unknown_commit_by_original_receipt(publication,monkeypatch):
    from verdantrock_leads.lead_collection.acra_reception import AcraReception
    from verdantrock_leads.worker.runtime import Worker
    from verdantrock_leads.worker.contracts import WorkerError
    import test_d12_worker
    p=publication
    def receive(p):
        row,*_=seal(p)
        return AcraReception(p['m'],row['id'],config_dir='config'),row
    monkeypatch.setattr(test_d12_worker,'receive',receive)
    worker,adapter,_=test_d12_worker.approved(p);original=worker.commit_step
    def fail(identity,token,key,checkpoint,count):
        if key=='received-ingress-complete':raise WorkerError('interrupted')
        return original(identity,token,key,checkpoint,count)
    monkeypatch.setattr(worker,'commit_step',fail);Worker(worker).run_once();run=worker.history()[0]
    receipt=adapter.ingress.receipt('sg_acra',run['execution_id']);assert receipt['committed']
    monkeypatch.setattr(worker,'commit_step',original)
    monkeypatch.setattr(adapter.ingress,'persist',lambda *a,**k:pytest.fail('must not resend uncertain write'))
    Worker(worker).run_once()
    assert worker.run(run['execution_id'])['status']=='completed'
    assert worker.compiled_result(run['execution_id'])['persistence']==receipt


def test_processing_hash_covers_domain_adapter_and_rights_code(monkeypatch):
    from pathlib import Path
    from verdantrock_leads.lead_collection import acra_projection as b
    before=b.processing_sha();old=Path.read_bytes
    for suffix in ('b2b_sources/acra/adapter.py','b2b_sources/acra/service.py','b2b_sources/acra/config.py'):
        with monkeypatch.context() as patch:
            patch.setattr(Path,'read_bytes',lambda p:old(p)+(b'\n# synthetic drift' if p.as_posix().endswith(suffix) else b''))
            assert b.processing_sha()!=before,suffix


def test_revocation_cannot_commit_between_final_verify_and_target_commit(publication,monkeypatch):
    from concurrent.futures import ThreadPoolExecutor,TimeoutError
    from threading import Event
    from verdantrock_leads.lead_collection.acra_reception import AcraReception
    from verdantrock_leads.management.contracts import ApprovalDecision
    import test_d12_worker
    p=publication;review={}
    def receive(p):
        row,_,_,a=seal(p);review.update(a)
        return AcraReception(p['m'],row['id'],config_dir='config'),row
    monkeypatch.setattr(test_d12_worker,'receive',receive)
    worker,adapter,_=test_d12_worker.approved(p)
    spec=p['e']['spec'].model_copy(update={'limits':p['e']['spec'].limits.model_copy(update={'max_requests':0})})
    batch=adapter.batch(spec);started=Event();future=[]
    with ThreadPoolExecutor(max_workers=1) as pool:
        def revoke():
            started.set()
            return p['m'].decision(p['actors']['admin'],'d16-race-revoke',review['revision'],review['id'],
                ApprovalDecision(action='revoke',reason='SYNTHETIC concurrent revocation'))
        def point(name):
            if name!='before_commit':return
            future.append(pool.submit(revoke));assert started.wait(2)
            with pytest.raises(TimeoutError):future[0].result(timeout=.2)
        receipt=adapter.ingress.persist(batch,execution_id='d16-serialized-admission',plan_id='p',actor='fixture',countries=['SG'],failpoint=point)
        assert receipt['committed'] and future[0].result(timeout=5)['value']['status']=='revoked'
    assert adapter.source.summary()['allowed_fields']==[]
    assert adapter.ingress.receipt('sg_acra','d16-serialized-admission')==receipt


def test_real_host_evidence_rejection_is_audited_without_source_values(publication,monkeypatch):
    from verdantrock_leads.lead_collection import acra_projection as b
    monkeypatch.setattr(b,'fixed_capture',lambda:(_ for _ in ()).throw(ValueError('capture_evidence_invalid')))
    p=publication
    with pytest.raises(ValueError):b.receive_pending_projection(p['m'],p['actors']['admin'],'d16-invalid-host',
        authorization_id=str(uuid4()),authorization_revision='1',config_dir='config')
    with p['m'].connect() as con:
        assert con.execute("SELECT count(*) FROM audit WHERE action='acra_projection_validation'").fetchone()[0]==1
        assert not con.execute("SELECT 1 FROM commands WHERE operation_id='d16-invalid-host'").fetchone()


def test_configuration_policy_drift_blocks_prior_projection_review(publication,monkeypatch):
    from verdantrock_leads.lead_collection import acra_projection as b
    from verdantrock_leads.lead_collection.acra_reception import AcraReception
    row,*_=seal(publication);old=b.load_acra
    monkeypatch.setattr(b,'load_acra',lambda *a:old(*a).model_copy(update={'active_statuses':['Changed policy']}))
    assert AcraReception(publication['m'],row['id'],config_dir='config').summary()['allowed_fields']==[]
