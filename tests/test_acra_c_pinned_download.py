import csv
import io
import json
from datetime import datetime,timedelta,timezone
from hashlib import sha256
from uuid import uuid4

import pytest
import requests

from test_owner_dev_bootstrap import dev_owner, workspace
from test_acra_c_metadata import response_data
from verdantrock_leads.api.auth import Principal
from verdantrock_leads.b2b_sources.acra.batch import BatchStore, load_batch_config
from verdantrock_leads.b2b_sources.acra.config import load_acra
from verdantrock_leads.lead_collection.contracts import fingerprint
from verdantrock_leads.storage import make_engine
from verdantrock_leads.worker.acra_pilot import DOWNLOAD_COMMAND, PinnedPilotAuthority
from verdantrock_leads.worker.acra_provider import ProviderRegistry
from verdantrock_leads.worker.contracts import AcraCDownloadAuthorization, WorkerError
from verdantrock_leads.worker import acra_metadata, runtime
from verdantrock_leads.worker.service import WorkerService


@pytest.fixture
def pinned(workspace, monkeypatch):
    import dev_acra_c_readiness as readiness
    from dev_acra_c_pilot import confirm
    from verdantrock_leads.worker import acra_pilot

    directory,mgmt,employees,_=workspace
    worker=WorkerService.create(directory/'worker.sqlite3')
    monkeypatch.setattr(readiness,'OWNER_ID',employees['admin'])
    monkeypatch.setattr(acra_pilot,'current_windows_sid_sha256',lambda:'a'*64)
    owner=dev_owner(monkeypatch)(directory); connection=readiness.validate_local(directory)
    connection.update(owner.session(connection))
    scope,_=readiness.prepare(owner,connection)
    confirm(owner,connection,scope,fingerprint(scope))
    monkeypatch.setattr(acra_metadata.UsageLedger,'wait_seconds',lambda self,i:0)
    monkeypatch.setattr(acra_metadata.time,'sleep',lambda _:None)
    monkeypatch.setattr(runtime.ExecutionContext,'delay',lambda self,delay:self.check())
    official=response_data()
    def reply(status, body, content_type='application/json'):
        resp=requests.Response(); resp.status_code=status; resp.headers['Content-Type']=content_type
        resp.raw=io.BytesIO(body if isinstance(body,bytes) else json.dumps(body).encode()); return resp
    monkeypatch.setattr(requests.Session,'get',lambda *a,**k:reply(200,official))
    store=BatchStore(scope['protocol_path']); config=load_batch_config('config')
    budget=config.model_copy(update=dict(max_download_bytes=2*1024*1024,max_records_per_task=20,min_interval_seconds=13))
    grant=dict(grant_id='acra_batch_metadata_'+str(uuid4()),issued_at=datetime.now(timezone.utc).isoformat())
    bound=acra_metadata.discover(worker,store,budget,scope,grant,lambda:None,directory/'mock-raw.json')
    assert bound['snapshot']
    engine=make_engine('sqlite:///'+scope['candidate_path'].replace('\\','/'))
    live_grant=bind_download(worker,mgmt,scope,store,engine,bound)
    yield worker,scope,live_grant,store,engine,official,reply
    engine.dispose()


def bind_download(worker, mgmt, scope, store, engine, bound):
    employee=scope['owner_employee_id']
    operation=str(uuid4()); authority=PinnedPilotAuthority(mgmt,employee,scope['operation_id'],operation)
    payload=dict(plan_id=scope['plan_id'],execution_id=scope['execution_id'],scope_sha256=fingerprint(scope),
        snapshot_id=bound['snapshot']['snapshot_id'],binding_sha256=bound['binding_sha256'],retention_until=scope['retention_until'],
        requests={'initiate_download':1,'poll_download':2,'metadata':1,'download_file':1})
    actor=Principal(employee_id=employee,role='admin',countries=['SG'])
    now=datetime.now(timezone.utc)
    def save(con,_):
        value=dict(payload=payload,authorization_id=authority.grant_id,issued_at=now.isoformat(),valid_until=(now+timedelta(minutes=5)).isoformat())
        row=mgmt._insert(con,'acra_c_pinned_download_grant',actor.employee_id,value,natural=operation)
        return value | {'id':row['id']}
    mgmt._command(actor,operation,None,DOWNLOAD_COMMAND,None,payload,save,admin=True)
    registry=ProviderRegistry.for_acra_c_pilot(store,engine,load_acra('config'),load_batch_config('config'),authority)
    worker.provider_registry=registry
    return AcraCDownloadAuthorization(authorization_id=authority.grant_id,authority_id=worker.authority_id,
        scope_hash=scope['worker_scope_hash'],valid_from=now,valid_until=now+timedelta(minutes=5),
        license_version=registry.adapter.permission_version,version_policy='pinned',pinned_version=bound['binding_sha256'],
        actor=actor.employee_id,reference='Synthetic isolated ACRA C pinned protocol fixture')


@pytest.mark.parametrize('case,expected,state',[
    ('ready',4,'completed'),('second_ready',5,'completed'),('waiting',3,'waiting'),('version',3,'blocked'),
    ('schema',3,'blocked'),('identity',3,'blocked'),('header',4,'blocked'),('filters',4,'blocked'),
    ('rows',4,'blocked'),('bytes',4,'blocked'),('duplicate',4,'blocked'),('file_failure',4,'needs_reconciliation'),
    ('rollback',4,'needs_reconciliation'),('empty',4,'completed'),
    ('capture_failure',4,'blocked'),('evidence_mismatch',4,'blocked'),
    ('non_csv',4,'blocked'),('invalid_encoding',4,'blocked'),('zero_bytes',4,'blocked'),
    ('exact_bytes',4,'blocked'),('stream_oversize',4,'blocked'),
])
def test_pinned_worker_run(case,expected,state,pinned,monkeypatch):
    exercise_pinned_worker_run(case,expected,state,pinned,monkeypatch)


def exercise_pinned_worker_run(case,expected,state,pinned,monkeypatch):
    from sqlalchemy import text
    from verdantrock_leads.b2b_sources.acra import batch, batch_executor, pinned_csv_evidence
    from verdantrock_leads.b2b_sources.acra.filtered_transport import FilteredDownloadError
    from verdantrock_leads.b2b_sources.acra.service import ACRAService

    worker,scope,grant,store,engine,official,reply=pinned
    calls=[]; polls=0
    names=list(scope['columns']); rows=[['202612345A','SYNTHETIC PTE LTD','Local Company','Live Company','2026-01-02','23951','Description','00123','Secondary']]
    if case=='header':names[0],names[1]=names[1],names[0]
    if case=='filters':rows[0][5]='99999'
    if case=='rows':rows=[[f'{202612345+i}A',*rows[0][1:]] for i in range(21)]
    if case=='duplicate':rows*=2
    if case=='empty':rows=[]
    if case=='rollback':
        rows.append(['202612346A',*rows[0][1:]])
        stage=ACRAService.stage
        def fail_second(self,record,*args,**kwargs):
            if record.registration_number=='202612346A':raise RuntimeError('isolated transactional failure')
            return stage(self,record,*args,**kwargs)
        monkeypatch.setattr(ACRAService,'stage',fail_second)
    stream=io.StringIO(); writer=csv.writer(stream); writer.writerow(names);writer.writerows(rows)
    body=stream.getvalue().encode()
    media='text/csv'
    if case=='non_csv':
        body=b'{"synthetic":"not a CSV"}'
        media='application/json'
    if case=='invalid_encoding':
        body=b'\xff'+body
    if case=='zero_bytes':
        body=b''
    if case in {'exact_bytes','stream_oversize'}:
        body=b'<' + b' '*(2*1024*1024-int(case=='exact_bytes'))
    if case=='capture_failure':
        def fail(*args):
            raise FilteredDownloadError('csv_evidence_unavailable')
        monkeypatch.setattr(batch_executor,'retain_response',fail)
    if case=='evidence_mismatch':
        open_capsule=pinned_csv_evidence._unprotect
        monkeypatch.setattr(pinned_csv_evidence,'_unprotect',
                            lambda ciphertext,entropy:open_capsule(ciphertext,entropy)+b'!')
    ingest=batch.ingest_pinned_csv
    parsed=[]
    def verify_before_parse(engine,legacy,config,task,content,observed,rights,scope,usage,*,evidence,synthetic):
        path=store.path.parent/'acra-c-file-evidence'/evidence['evidence_file']
        assert path.is_file()
        manifest,header,sealed=pinned_csv_evidence._read_capsule(path,datetime.now(timezone.utc))
        assert manifest['http_status']==200 and manifest['file_bytes']==len(body)
        assert manifest['worker_scope_sha256']==scope['worker_scope_hash']
        assert pinned_csv_evidence._unprotect(sealed,b'VerdantRock.Acra.C.Response.v1\x00'+header)==body
        assert content==body and evidence['csv_sha256']==sha256(body).hexdigest()
        assert not body or body not in path.read_bytes()
        parsed.append(True)
        return ingest(engine,legacy,config,task,content,observed,rights,scope,usage,evidence=evidence,synthetic=synthetic)
    monkeypatch.setattr(batch,'ingest_pinned_csv',verify_before_parse)
    def send(session,method,url,**kwargs):
        nonlocal polls
        calls.append(url)
        assert method=='GET' and not session.trust_env and kwargs['verify'] and not kwargs['allow_redirects']
        if url.endswith('initiate-download'):return reply(201,{'code':0,'data':{'message':'started'}})
        if url.endswith('poll-download'):
            polls+=1
            if case=='waiting' or case=='second_ready' and polls==1:return reply(201,{'code':0,'data':{'status':'PENDING'}})
            return reply(201,{'code':0,'data':{'status':'SUCCESS','url':'https://data.gov.sg/test.csv'}})
        if url==acra_metadata.ENDPOINT:
            if case=='version':official['data']['lastUpdatedAt']='2026-11-16T00:00:00Z'
            if case=='schema':official['data']['columnMetadata']['extra']='changed'
            if case=='identity':official['data']['datasetId']='d_'+'a'*32
            return reply(200,official)
        assert url=='https://data.gov.sg/test.csv'
        if case=='file_failure':raise requests.exceptions.ReadTimeout()
        response=reply(200,body,media)
        if case=='bytes':response.headers['Content-Length']=str(2*1024*1024+1)
        return response
    monkeypatch.setattr(requests.Session,'request',send)
    before=worker.budget()['requests']
    worker.stage_pinned_acra_download(scope['plan_id'],scope['execution_id'],grant)
    assert runtime.Worker(worker).run_once(execution_id=scope['execution_id'])
    run=worker.run(scope['execution_id'])
    assert run['status']==state,(run,store.jobs())
    assert len(calls)==expected and worker.budget()['requests']==before+expected
    accounting=run['receipt']['acra_pinned']
    assert accounting['prior_api_reservations']==1
    assert accounting['execution_api_reservations']+accounting['execution_file_reservations']==expected
    assert accounting['execution_http_responses']==expected-int(case=='file_failure')
    assert accounting['worker_scope_sha256']==run['receipt']['scope_hash']
    assert accounting['owner_scope_sha256']==fingerprint(scope)
    assert accounting['remaining_api']==4-accounting['execution_api_reservations']
    assert accounting['remaining_file']==1-accounting['execution_file_reservations']
    assert calls[0].endswith('initiate-download') and calls.count(acra_metadata.ENDPOINT)<=1
    assert not runtime.Worker(worker).run_once(execution_id=scope['execution_id'])
    assert store.dataset('C')['enabled']==0
    with store.connect() as con:
        job_id=con.execute('SELECT s.job_id FROM version_selections s JOIN version_batches b '
            'ON b.authorization_id=s.authorization_id WHERE b.execution_id=?',
            (acra_metadata.stable_id('acra-c-download-protocol-view',scope['execution_id']),)).fetchone()[0]
    job=store.job(job_id) if job_id else None
    expected_error={'header':'unsafe_projection','filters':'filter_unverified','rows':'row_limit',
                    'duplicate':'duplicate_uen','rollback':'local_processing_error',
                    'invalid_encoding':'invalid_encoding','zero_bytes':'invalid_header',
                    'non_csv':'non_csv_response','exact_bytes':'non_csv_response',
                    'capture_failure':'csv_evidence_unavailable','evidence_mismatch':'csv_evidence_mismatch',
                    'bytes':'file_size_limit','stream_oversize':'file_size_limit'}.get(case)
    reached_parser=case in {'ready','second_ready','header','filters','rows','duplicate','rollback',
                            'empty','non_csv','invalid_encoding','zero_bytes','exact_bytes'}
    scope_refused=(scope['pilot']=='OSS-01.5.2.7' and case in {'header','filters','rows',
                   'non_csv','invalid_encoding','zero_bytes','exact_bytes'})
    reached_parser=reached_parser and not scope_refused
    assert bool(parsed)==reached_parser
    if expected_error:
        assert job['error_code']==expected_error
        stats=json.loads(job['statistics_json'])
        rejection=stats['csv_rejection']
        assert rejection['code']==expected_error and rejection['expected_fields']==9
        if reached_parser:
            assert rejection['csv_sha256']==sha256(body).hexdigest() and rejection['file_bytes']==len(body)
        if scope_refused:
            assert rejection['csv_sha256']==sha256(body).hexdigest() and rejection['raw_retained'] is False
            assert not (store.path.parent/'acra-c-file-evidence'/
                        (scope['execution_id']+'.acra-response.dpapi')).exists()
        if state=='blocked':
            assert run['error_code']==expected_error
    with engine.connect() as con:
        wanted=int(case in {'ready','second_ready'})
        for table in ('acra_candidates','acra_observations','review_queue'):
            assert con.execute(text(f'SELECT count(*) FROM {table}')).scalar()==wanted
        assert con.execute(text('SELECT count(*) FROM companies')).scalar()==0


@pytest.mark.parametrize('variant', ['utf8', 'bom', 'lf', 'crlf_quotes', 'twenty', 'header_only'])
def test_pinned_csv_accepts_valid_shapes(variant):
    from verdantrock_leads.b2b_sources.acra.pinned_csv import COLUMNS, validate_rows

    count=0 if variant=='header_only' else 20 if variant=='twenty' else 1
    buffer=io.StringIO(newline='')
    writer=csv.writer(buffer,lineterminator='\r\n' if variant=='crlf_quotes' else '\n')
    writer.writerow(COLUMNS)
    for index in range(count):
        writer.writerow([f'00{index:06}A','合成, "Company"','Local Company','Live Company',
                         '2026-01-02','23951','Synthetic','00123',''])
    data=buffer.getvalue().encode('utf-8-sig' if variant=='bom' else 'utf-8')
    parsed=validate_rows(data,COLUMNS,2*1024*1024,20)
    assert len(parsed)==count
    if parsed:
        assert parsed[0]['uen']=='00000000A' and parsed[0]['entity_name']=='合成, "Company"'
        assert parsed[0]['secondary_ssic_code']=='00123'


@pytest.mark.parametrize('suffix,code,field,count', [
    (b'202612345A,SYNTHETIC\n','invalid_row_shape',None,2),
    (b'"unclosed','invalid_csv_syntax',None,None),
    (b'202612345A,SYNTHETIC,Partnership,Live Company,,23951,,,\n','filter_unverified','entity_type_description',9),
    (b'202612345A,SYNTHETIC,Local Company,Ceased,,23951,,,\n','filter_unverified','entity_status_description',9),
    (b'202612345A,SYNTHETIC,Local Company,Live Company,,23952,,,\n','filter_unverified','primary_ssic_code',9),
    (b'202612345A,SYNTHETIC,Local Company,Live Company,2026-02-30,23951,,,\n','invalid_registry_date','registration_incorporation_date',9),
])
def test_pinned_csv_safe_row_diagnostics(suffix,code,field,count):
    from verdantrock_leads.b2b_sources.acra.pinned_csv import COLUMNS, CsvRejected, validate_rows

    content=(','.join(COLUMNS)+'\n').encode()+suffix
    with pytest.raises(CsvRejected,match=f'^{code}$') as caught:
        validate_rows(content,COLUMNS,2*1024*1024,20)
    assert caught.value.rejection['line']==2
    assert caught.value.rejection['field']==field
    assert caught.value.rejection['actual_fields']==count
    assert 'SYNTHETIC' not in str(caught.value.rejection)


@pytest.mark.parametrize('content,media,encoding,code', [
    (b'202612345A,SYNTHETIC,Local Company,Live Company,,23951,,,\n',None,'','invalid_header'),
    (b'<html>synthetic error</html>',None,'','non_csv_response'),
    (b'csv','application/octet-stream','gzip','unsupported_encoding'),
])
def test_pinned_csv_rejects_non_csv_and_missing_header(content,media,encoding,code):
    from verdantrock_leads.b2b_sources.acra.pinned_csv import COLUMNS, CsvRejected, validate_rows
    with pytest.raises(CsvRejected,match=f'^{code}$'):
        validate_rows(content,COLUMNS,2*1024*1024,20,media=media,encoding=encoding)


def test_csv_capsule_access_and_cleanup_stop_at_rights_expiry(pinned):
    from pathlib import Path
    from verdantrock_leads.b2b_sources.acra.pilot_rights import CandidateObservationRights
    from verdantrock_leads.b2b_sources.acra import pinned_csv_evidence as evidence
    from verdantrock_leads.b2b_sources.acra.filtered_transport import FilteredDownloadError

    _,scope,_,store,*_=pinned
    rights=CandidateObservationRights.model_validate(scope['observation_rights'])
    expires=datetime.now(timezone.utc)+timedelta(minutes=1)
    rights.grant.expires_at=expires
    snapshot={'dataset_id':scope['dataset_id'],'snapshot_id':str(uuid4()),'scope_sha256':fingerprint(scope)}
    scope=scope | {'pinned_snapshot':snapshot,'binding_sha256':'a'*64}
    response={'http_status':200,'content_type':'text/csv','content_encoding':'identity',
              'downloaded_at':datetime.now(timezone.utc).isoformat()}
    content, manifest=evidence.retain_response(store.path,scope,rights,response,b'synthetic')
    path=Path(store.path).parent/'acra-c-file-evidence'/manifest['evidence_file']
    assert content==b'synthetic' and manifest['retention_until']==expires.isoformat()
    with pytest.raises(FilteredDownloadError,match='csv_evidence_unavailable'):
        evidence.retain_response(store.path,scope,rights,response,b'no overwrite')
    with pytest.raises(FilteredDownloadError,match='csv_evidence_expired'):
        evidence._read_capsule(path,expires)
    assert evidence.prune_expired(store.path,now=expires-timedelta(seconds=1))==0
    assert evidence.prune_expired(store.path,now=expires)==1
    assert not path.exists()


def test_expired_grant_cannot_stage(pinned):
    worker,scope,grant,*_=pinned
    past=grant.valid_from-timedelta(seconds=1)
    grant=grant.model_copy(update=dict(valid_from=past-timedelta(minutes=2),valid_until=past))
    with pytest.raises(WorkerError,match='authorization_scope'):
        worker.stage_pinned_acra_download(scope['plan_id'],scope['execution_id'],grant)
    assert not worker.history()


def test_unexpected_prior_budget_cannot_stage(pinned):
    from verdantrock_leads.multi_source.usage import insert_usage, timestamp
    worker,scope,grant,*_=pinned
    with worker.store.connect(True) as con:
        insert_usage(con,'sg_acra',scope['execution_id'],timestamp(),'unexpected_fixture_usage','acra_free_api',0,0)
    with pytest.raises(WorkerError,match='request_budget'):
        worker.stage_pinned_acra_download(scope['plan_id'],scope['execution_id'],grant)
    assert not worker.history()


def test_successor_preview_stages_only_new_disabled_plan_in_isolation(pinned, monkeypatch):
    import dev_acra_c_readiness as readiness
    from dev_acra_c_pilot import confirm
    from verdantrock_leads.worker.contracts import TaskSpec, task_hash

    worker, previous, _, store, *_ = pinned
    directory = worker.path.parent
    owner = dev_owner(monkeypatch)(directory)
    connection = readiness.validate_local(directory)
    connection.update(owner.session(connection))
    previous_plan = worker.plan(previous['plan_id'])
    proposal = readiness.successor_proposal(owner, connection, str(uuid4()))
    draft = proposal['scope']
    assert draft['plan_id'] != previous['plan_id'] and draft['execution_id'] != previous['execution_id']
    assert proposal['scope_sha256'] == fingerprint(draft)
    assert draft['worker_scope_hash'] == task_hash(TaskSpec.model_validate(proposal['task_spec']))
    assert proposal['budget']['remaining'] == {'api': 5, 'file': 1}
    assert not proposal['can_execute'] and readiness.locked_metadata(owner, draft) is None
    assert worker.plans() == [previous_plan] and worker.history() == []
    assert readiness.validate_successor(owner, connection, proposal) == draft
    worker.stage_acra_c_readiness(datetime.fromisoformat(draft['issued_at']).date(), pilot=draft['pilot'])
    receipt = confirm(owner, connection, draft, fingerprint(draft))
    assert len(receipt['decisions']) == 3 and not receipt['send_enabled']
    assert worker.plan(previous['plan_id']) == previous_plan
    assert not worker.plan(draft['plan_id'])['enabled'] and worker.history() == []
    with pytest.raises(WorkerError, match='authorization_scope'):
        worker.set_enabled(draft['plan_id'], True)
    with store.connect() as con:
        assert con.execute('SELECT count(*) FROM calls').fetchone()[0] == 1


@pytest.mark.parametrize('successor_case',['ready','header'])
def test_successor_uses_new_discovery_and_job_with_same_official_release(pinned, monkeypatch, successor_case):
    import dev_acra_c_readiness as readiness
    from dev_acra_c_pilot import confirm

    worker,previous,_,store,engine,official,reply=pinned
    with monkeypatch.context() as trial:
        exercise_pinned_worker_run('header',4,'blocked',pinned,trial)
    previous_job=store.jobs()[0]
    directory=worker.path.parent
    owner=dev_owner(monkeypatch)(directory)
    connection=readiness.validate_local(directory)
    connection.update(owner.session(connection))
    previous_snapshot=readiness.locked_metadata(owner,previous)
    prior_run=worker.run(previous['execution_id'])
    proposal=readiness.successor_proposal(owner,connection,str(uuid4()))
    scope=readiness.validate_successor(owner,connection,proposal)
    assert proposal['owner_review']['execution']['execution_policy']['mode']=='manual_once'
    assert list(proposal['owner_review']['data_scope']['storage_policy']['candidate_fields'])==scope['columns']
    worker.stage_acra_c_readiness(datetime.fromisoformat(scope['issued_at']).date(),pilot=scope['pilot'])
    confirm(owner,connection,scope,fingerprint(scope))
    # Reach a fresh UTC quota window in this temporary database only.
    old=(datetime.now(timezone.utc)-timedelta(days=1)).isoformat()
    with worker.store.connect(True) as con:
        con.execute('UPDATE provider_usage SET created_at=? WHERE run_id=?',(old,previous['execution_id']))
        assert not con.execute('SELECT 1 FROM provider_usage WHERE run_id=?',(scope['execution_id'],)).fetchone()
    monkeypatch.setattr(requests.Session,'get',lambda *args,**options:reply(200,official))
    config=load_batch_config('config').model_copy(update=dict(max_records_per_task=20,min_interval_seconds=13))
    metadata_grant=dict(grant_id='acra_batch_metadata_'+str(uuid4()),issued_at=datetime.now(timezone.utc).isoformat())
    bound=acra_metadata.discover(worker,store,config,scope,metadata_grant,lambda:None,directory/'next-mock-raw.json')
    assert bound['snapshot']['execution_id']==scope['execution_id']
    assert bound['snapshot']['timestamps']['lastUpdatedAt']==previous_snapshot['timestamps']['lastUpdatedAt']
    assert bound['snapshot']['snapshot_id']!=previous_snapshot['snapshot_id']
    assert bound['snapshot']['usage_ledger_call_id']!=previous_snapshot['usage_ledger_call_id']
    grant=bind_download(worker,owner.service,scope,store,engine,bound)
    exercise_pinned_worker_run(successor_case,4,'completed' if successor_case=='ready' else 'blocked',
                               (worker,scope,grant,store,engine,official,reply),monkeypatch)
    assert len(store.jobs())==2
    assert store.job(previous_job['id'])==previous_job
    assert worker.run(previous['execution_id'])==prior_run


def test_successor_quota_does_not_open_ledger_before_utc_rollover(monkeypatch):
    import dev_acra_c_readiness as readiness

    def unexpected(*args,**kwargs):
        pytest.fail('quota was read before the authorized time')
    monkeypatch.setattr(readiness.sqlite3,'connect',unexpected)
    observed=datetime(2026,11,24,23,59,59,tzinfo=timezone.utc)
    receipt=readiness.successor_quota({},now=observed)
    assert receipt['status']=='DEFERRED_TIME_GATE' and receipt['daily_reservations'] is None


def test_failed_cleanup_stops_directed_worker_before_protocol_reservation(pinned, monkeypatch):
    worker,scope,grant,store,*_=pinned
    directory=store.path.parent/'acra-c-file-evidence'
    directory.write_text('not a directory',encoding='utf-8')
    monkeypatch.setattr(requests.Session,'request',lambda *a,**k:pytest.fail('unexpected HTTP'))
    worker.stage_pinned_acra_download(scope['plan_id'],scope['execution_id'],grant)
    assert runtime.Worker(worker).run_once(execution_id=scope['execution_id'])
    run=worker.run(scope['execution_id'])
    assert run['status']=='blocked' and run['error_code']=='csv_evidence_cleanup_failed'
    assert worker.budget()['requests']==1 and not store.jobs()
    receipt=json.loads((store.path.parent/'acra-c-evidence-maintenance.jsonl').read_text().splitlines()[-1])
    assert receipt['failure']=='unsafe_evidence_directory' and receipt['removed_count']==0
    assert receipt['execution_id']==scope['execution_id'] and receipt['finished_at']>=receipt['started_at']


def test_cleanup_rejects_modified_expiry_and_reports_partial_count(pinned):
    from pathlib import Path
    from verdantrock_leads.b2b_sources.acra.pilot_rights import CandidateObservationRights
    from verdantrock_leads.b2b_sources.acra import pinned_csv_evidence as evidence
    from verdantrock_leads.b2b_sources.acra.filtered_transport import FilteredDownloadError

    _,scope,_,store,*_=pinned
    rights=CandidateObservationRights.model_validate(scope['observation_rights'])
    snapshot={'dataset_id':scope['dataset_id'],'snapshot_id':str(uuid4()),'scope_sha256':fingerprint(scope)}
    scope=scope | {'pinned_snapshot':snapshot,'binding_sha256':'a'*64}
    response={'http_status':200,'content_type':'text/csv','content_encoding':'identity',
              'downloaded_at':datetime.now(timezone.utc).isoformat()}
    _, manifest=evidence.retain_response(store.path,scope,rights,response,b'synthetic')
    path=Path(store.path).parent/'acra-c-file-evidence'/manifest['evidence_file']
    raw=path.read_bytes()
    path.write_bytes(raw.replace(manifest['retention_until'].encode(),b'2000-01-01T00:00:00+00:00',1))
    with pytest.raises(FilteredDownloadError, match='csv_evidence_cleanup_failed') as caught:
        evidence.maintain_directory(store.path, execution_id=scope['execution_id'])
    assert path.exists() and caught.value.receipt['removed_count']==0
    assert caught.value.receipt['failure']=='unverified_capsule'
    foreign=store.path.parent/'other.sqlite3'
    foreign.touch()
    with pytest.raises(FilteredDownloadError,match='csv_evidence_cleanup_failed') as denied:
        evidence.maintain_directory(foreign,execution_id=scope['execution_id'])
    assert denied.value.receipt['failure']=='protocol_path_denied' and path.exists()
