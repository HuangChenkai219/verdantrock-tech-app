"""Synthetic CSV receiver regressions; no network or source rights issued."""
import csv,io,json
from datetime import datetime,timezone,timedelta
import pytest
from test_d12_reception import publication,environment
from test_d13_datastore import packet


def metadata():
    from verdantrock_leads.lead_collection.acra_csv import DATASET_ID,SOURCE_URL,LICENSE_URL
    return dict(dataset_id=DATASET_ID,source_url=SOURCE_URL,license_url=LICENSE_URL,
        downloaded_at=datetime.now(timezone.utc).isoformat(),source_version='synthetic-current-C',classification='synthetic_fixture')


def content(extra=False):
    value=json.loads(packet()[0]);row=value['result']['records'][0]
    if extra:row['private_phone']='DO NOT RETAIN'
    out=io.StringIO();w=csv.DictWriter(out,fieldnames=list(row));w.writeheader();w.writerow(row)
    return out.getvalue().encode('utf-8-sig')


def test_inspection_projects_and_bounds_stream():
    from verdantrock_leads.lead_collection.acra_csv import inspect_csv
    class Guard(io.BytesIO):
        def read(self,n=-1):
            assert 0<n<=65536
            return super().read(n)
    result=inspect_csv(Guard(content(True)),metadata(),config_dir='config')
    assert len(result['rows'])==1 and result['synthetic']
    assert 'DO NOT RETAIN' not in str(result) and 'private_phone' not in str(result)
    assert result['file_sha256']!=result['projection_sha256']
    assert result['statistics']['unknown_columns']==1


def test_pending_does_not_seal(publication):
    from verdantrock_leads.lead_collection.acra_csv import receive_csv,csv_receipt
    p=publication;row=receive_csv(p['m'],p['actors']['admin'],'csv-pending',stream=io.BytesIO(content()),metadata=metadata(),config_dir='config')
    assert row['kind']=='acra_csv_pending'
    assert p['m'].list('acra_observation_seal')['items']==[]
    assert csv_receipt(p['m'],p['actors']['admin'],'csv-pending')['state']=='completed'

def pending(p):
    from verdantrock_leads.lead_collection.acra_csv import receive_csv
    return receive_csv(p['m'],p['actors']['admin'],'csv-receive',stream=io.BytesIO(content()),metadata=metadata(),config_dir='config')


def approved(p,row):
    from verdantrock_leads.lead_collection.acra_csv import csv_review_subject
    from verdantrock_leads.management.contracts import AuthorizationRequest,ApprovalDecision
    subject=csv_review_subject(p['m'],p['actors']['admin'],row['id'],'config');now=datetime.now(timezone.utc)
    request=AuthorizationRequest(scope=p['e']['spec'].scope,kind='one_time',valid_from=now,valid_until=now+timedelta(minutes=30),
        maximum_requests=0,maximum_daily_requests=0,maximum_cost_microusd=0,minimum_interval_seconds=1,
        source_version=subject['source_version'],license_reference='acra-csv-review-sha256:'+subject['sha256'])
    approval=p['m'].request_authorization(p['actors']['researcher'],'csv-request',request)
    approval=p['m'].decision(p['actors']['admin'],'csv-approve',approval['revision'],approval['id'],
        ApprovalDecision(action='approve',reason='SYNTHETIC CSV review no real authority issued'))
    return approval


def seal(p):
    from verdantrock_leads.lead_collection.acra_csv import receive_reviewed_csv
    row=pending(p);a=approved(p,row)
    return receive_reviewed_csv(p['m'],p['actors']['admin'],'csv-seal',pending_id=row['id'],authorization_id=a['id'],
        authorization_revision=a['revision'],config_dir='config'),a


def test_review_seal_revoke_and_original_receipt(publication):
    from verdantrock_leads.lead_collection.acra_csv import CsvReception,csv_receipt
    from verdantrock_leads.management.contracts import ApprovalDecision
    p=publication;row,a=seal(p);source=CsvReception(p['m'],row['id'],config_dir='config')
    assert len(list(source._rows()))==1 and source.synthetic
    assert source.summary()['protocol']=='official_csv_reviewed'
    p['m'].decision(p['actors']['admin'],'csv-revoke',a['revision'],a['id'],ApprovalDecision(action='revoke',reason='SYNTHETIC CSV revocation'))
    assert source.summary()['allowed_fields']==[]
    assert csv_receipt(p['m'],p['actors']['admin'],'csv-seal')['state']=='completed'


@pytest.mark.parametrize('case',['encoding','header','long_row','extra_cells','bad_uen','inactive','date','out_of_scope','conflict','inactive_conflict'])
def test_parser_invalid_and_conflicts(case):
    from verdantrock_leads.lead_collection.acra_csv import inspect_csv
    raw=content();value=json.loads(packet()[0])['result']['records'][0];rows=[value]
    if case=='encoding':raw=b'\xff\xfe'+raw
    elif case=='header':raw=b'uen,private\n202600001A,SECRET\n'
    elif case=='long_row':raw+=b'"'+b'X'*65537+b'"\n'
    else:
        if case=='extra_cells':raw=raw.rstrip()+b',PRIVATE\n'
        else:
            if case=='bad_uen':value['uen']='bad'
            if case=='inactive':value['entity_status_description']='Struck Off'
            if case=='date':value['registration_incorporation_date']='invalid'
            if case=='out_of_scope':value['primary_ssic_code']='00000'
            if case=='conflict':rows.append(dict(value,entity_name='SYNTHETIC CONFLICT'))
            if case=='inactive_conflict':rows.append(dict(value,entity_status_description='Struck Off'))
            out=io.StringIO();w=csv.DictWriter(out,fieldnames=list(value));w.writeheader();w.writerows(rows);raw=out.getvalue().encode()
    if case in {'encoding','header','long_row'}:
        with pytest.raises(ValueError):inspect_csv(io.BytesIO(raw),metadata(),'config')
    else:
        result=inspect_csv(io.BytesIO(raw),metadata(),'config');assert result['rows']==[]
        assert result['statistics']['server_total'] is None
        if case in {'conflict','inactive_conflict'}:assert result['statistics']['conflicts']==1


def test_pending_retry_identity_and_rollback(publication,monkeypatch):
    from verdantrock_leads.lead_collection.acra_csv import receive_csv,csv_receipt
    p=publication;meta=metadata();raw=content()
    row=receive_csv(p['m'],p['actors']['admin'],'retry',stream=io.BytesIO(raw),metadata=meta,config_dir='config')
    assert row==receive_csv(p['m'],p['actors']['admin'],'retry',stream=io.BytesIO(raw),metadata=meta,config_dir='config')
    original=p['m']._insert
    def fail(*args,**kwargs):original(*args,**kwargs);raise RuntimeError('interrupted')
    monkeypatch.setattr(p['m'],'_insert',fail)
    changed=dict(meta,source_version='another-version')
    with pytest.raises(RuntimeError):receive_csv(p['m'],p['actors']['admin'],'rollback',stream=io.BytesIO(raw),metadata=changed,config_dir='config')
    assert csv_receipt(p['m'],p['actors']['admin'],'rollback')['state']=='not_found'


@pytest.mark.parametrize('case',['revision','reviewer','expiry','rights','subject','role'])
def test_current_review_denials(publication,monkeypatch,case):
    from verdantrock_leads.lead_collection import acra_csv as b
    from verdantrock_leads.api.auth import ApiError
    p=publication;row=pending(p);a=approved(p,row);actor=p['actors']['admin'];revision=a['revision']
    if case=='revision':revision='0'
    if case=='reviewer':actor=p['actors']['researcher']
    if case=='expiry':monkeypatch.setattr(b,'utcnow',lambda:datetime.now(timezone.utc)+timedelta(hours=2))
    if case=='rights':
        original=b.rights_for
        monkeypatch.setattr(b,'rights_for',lambda *a:original(*a).model_copy(update={'fields':[]}))
        # Compare current config-derived rights inside existing shared enforcement.
        from verdantrock_leads.lead_collection import acra_reception
        monkeypatch.setattr(acra_reception,'rights_for',b.rights_for)
    if case=='subject':monkeypatch.setattr(b,'processing_sha',lambda:'changed')
    if case=='role':
        with p['m'].connect(True) as con:
            e=p['m'].get(actor.employee_id,con=con);p['m']._update(con,e,dict(e['value'],enabled=False))
    with pytest.raises((ValueError,ApiError)):
        b.receive_reviewed_csv(p['m'],actor,'denied',pending_id=row['id'],authorization_id=a['id'],authorization_revision=revision,config_dir='config')
    assert p['m'].list('acra_observation_seal')['items']==[]

def test_csv_worker_commit_query_reopen_and_closed_type(publication):
    from verdantrock_leads.worker.csv_acra_provider import CsvAcraProvider,CsvAcraRegistry
    from verdantrock_leads.lead_collection.acra_csv import CsvReception
    from verdantrock_leads.lead_collection.business_ingress import BusinessIngress
    from verdantrock_leads.management.publication import PublicationService,PublicationDraft
    from verdantrock_leads.management.contracts import ConfigurationWrite,ConfigRef
    from verdantrock_leads.config import load_config
    from verdantrock_leads.multi_source.service import migrate
    from verdantrock_leads.worker.runtime import Worker
    from verdantrock_leads.worker.contracts import WorkerError
    from verdantrock_leads.lead_collection.service import LeadCollectionService
    from verdantrock_leads.lead_collection.contracts import LeadQuery
    p=publication;row,_=seal(p);root=p['e']['tmp'];database=root/'leads.sqlite3'
    source=CsvReception(p['m'],row['id'],config_dir='config')
    config=load_config('config');config.app.database_url='sqlite:///'+database.as_posix();migrate(config)
    class Fake(CsvReception):pass
    fake=Fake(p['m'],row['id'],config_dir='config')
    with pytest.raises(ValueError,match='received_isolated_source_required'):BusinessIngress.initialize(database,source.snapshot_id,received_source=fake)
    BusinessIngress.initialize(database,source.snapshot_id,received_source=source)
    worker=p['e']['service'];adapter=CsvAcraProvider(management=p['m'],database=database,config_dir='config',capture_id=row['id'])
    class FakeProvider(CsvAcraProvider):pass
    with pytest.raises(WorkerError):CsvAcraRegistry(object.__new__(FakeProvider))
    worker.provider_registry=CsvAcraRegistry(adapter);worker.set_source_policy('sg_acra',approved=True,license_version=adapter.permission_version)
    old=next(r for r in p['records'] if r['kind']=='configuration:execution_policy')
    change=p['m'].configuration(p['actors']['admin'],'csv-zero-budget',[ConfigurationWrite(kind='execution_policy',value=dict(old['value'],requests_per_run=0,requests_per_day=0))],old['id'],old['revision'])
    refs=[ConfigRef(id=r['id'],revision=r['revision']) for r in p['records'] if r['id']!=old['id']]+[ConfigRef(id=change['id'],revision=change['revision'])]
    service=PublicationService(p['m'],worker,isolated_root=root)
    draft=PublicationDraft(configurations=refs,authorization_request_id=p['approval']['id'],selection=p['draft'].selection,limits=p['draft'].limits.model_copy(update={'max_requests':0}))
    row=service.draft(p['actors']['researcher'],'csv-draft',draft)
    row=service.validate(p['actors']['researcher'],'csv-validate',row['id'],row['revision'])
    assert row['value']['snapshot']['execution_mode']=='isolated_reviewed_csv_test'
    row=service.decide(p['actors']['admin'],'csv-pub-approve',row['id'],row['revision'],'approve','Independent synthetic CSV Worker approval')
    row=service.publish(p['actors']['admin'],'csv-publish',row['id'],row['revision']);service.handoff(p['actors']['admin'],'csv-handoff',row['id'],row['revision'])
    p['e']['now'][0]+=timedelta(seconds=2);assert worker.tick();assert Worker(worker).run_once()
    run=worker.history()[0];assert run['status']=='completed',run
    result=worker.compiled_result(run['execution_id']);assert result['persistence']['counts']['created']==1
    assert result['synthetic'] and not result['business_ingested'] and run['receipt']['actual_requests']==0
    items=LeadCollectionService(database,root/'map.sqlite3',config_dir='config').query(LeadQuery(country_code='SG')).items
    assert len(items)==1 and items[0].synthetic and items[0].storage_scope=='synthetic_test'
    reopened=CsvReception(p['m'],adapter.source.capture_id,config_dir='config')
    assert len(list(reopened._rows()))==1
    assert BusinessIngress(database,reopened).receipt('sg_acra',run['execution_id'])==result['persistence']
    assert not p['e']['transport'].calls

def test_full_hash_and_ten_candidate_cap():
    from hashlib import sha256
    from verdantrock_leads.lead_collection.acra_csv import inspect_csv
    base=json.loads(packet()[0])['result']['records'][0];rows=[dict(base,uen=f'{202600000+n}A') for n in range(12)]
    out=io.StringIO();w=csv.DictWriter(out,fieldnames=list(base));w.writeheader();w.writerows(rows);raw=out.getvalue().encode()
    result=inspect_csv(io.BytesIO(raw),metadata(),'config')
    assert len(result['rows'])==10 and result['statistics']['scanned']==12
    assert result['file_sha256']==sha256(raw).hexdigest() and result['bytes']==len(raw)
    assert result['statistics']['sample_truncated'] and result['statistics']['server_total'] is None


def test_file_and_cpu_limits_fail_closed(monkeypatch):
    from verdantrock_leads.lead_collection import acra_csv as b
    monkeypatch.setattr(b,'MAX_BYTES',30)
    with pytest.raises(ValueError,match='csv_file_limit'):b.inspect_csv(io.BytesIO(content()),metadata(),'config')
    monkeypatch.setattr(b,'MAX_BYTES',128*1024*1024)
    ticks=iter([0,121]);monkeypatch.setattr(b.time,'monotonic',lambda:next(ticks))
    with pytest.raises(ValueError,match='csv_time_limit'):b.inspect_csv(io.BytesIO(content()),metadata(),'config')


def test_reviewed_same_key_replay_after_revocation(publication):
    from verdantrock_leads.lead_collection.acra_csv import receive_reviewed_csv
    from verdantrock_leads.management.contracts import ApprovalDecision
    p=publication;row,a=seal(p)
    p['m'].decision(p['actors']['admin'],'csv-revoke-replay',a['revision'],a['id'],ApprovalDecision(action='revoke',reason='SYNTHETIC revocation before replay'))
    again=receive_reviewed_csv(p['m'],p['actors']['admin'],'csv-seal',pending_id=row['value']['payload']['source_request_id'],
        authorization_id=a['id'],authorization_revision=a['revision'],config_dir='config')
    assert again==row

def test_csv_revocation_serializes_with_target_commit(publication):
    from concurrent.futures import ThreadPoolExecutor,TimeoutError
    from threading import Event
    from verdantrock_leads.worker.csv_acra_provider import CsvAcraProvider
    from verdantrock_leads.lead_collection.acra_csv import CsvReception
    from verdantrock_leads.lead_collection.business_ingress import BusinessIngress
    from verdantrock_leads.management.contracts import ApprovalDecision
    from verdantrock_leads.config import load_config
    from verdantrock_leads.multi_source.service import migrate
    p=publication;row,a=seal(p);database=p['e']['tmp']/'leads.sqlite3'
    source=CsvReception(p['m'],row['id'],config_dir='config')
    config=load_config('config');config.app.database_url='sqlite:///'+database.as_posix();migrate(config)
    BusinessIngress.initialize(database,source.snapshot_id,received_source=source)
    adapter=CsvAcraProvider(management=p['m'],database=database,config_dir='config',capture_id=row['id'])
    spec=p['e']['spec'].model_copy(update={'limits':p['e']['spec'].limits.model_copy(update={'max_requests':0})})
    batch=adapter.batch(spec);started=Event();future=[]
    with ThreadPoolExecutor(max_workers=1) as pool:
        def revoke():
            started.set()
            return p['m'].decision(p['actors']['admin'],'csv-race-revoke',a['revision'],a['id'],
                ApprovalDecision(action='revoke',reason='SYNTHETIC CSV concurrent revocation'))
        def point(name):
            if name!='before_commit':return
            future.append(pool.submit(revoke));assert started.wait(2)
            with pytest.raises(TimeoutError):future[0].result(timeout=.2)
        receipt=adapter.ingress.persist(batch,execution_id='csv-serialized-admission',plan_id='p',actor='fixture',countries=['SG'],failpoint=point)
        assert receipt['committed'] and future[0].result(timeout=5)['value']['status']=='revoked'
    assert adapter.source.summary()['allowed_fields']==[]
    assert adapter.ingress.receipt('sg_acra','csv-serialized-admission')==receipt
