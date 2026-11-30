"""The attended wiring with isolated stores and an inert HTTP boundary."""
from datetime import datetime, timedelta, timezone
from hashlib import sha256
import json
from uuid import uuid4

import pytest
import requests

from test_acra_c_metadata import response_data
from test_acra_c_observed_binding import forbid_external_http
from test_task5_2_5_batch import payload
from test_task5_2_acra_service import setup_db
from verdantrock_leads.api.auth import Principal
from verdantrock_leads.b2b_sources.acra import isolated_candidates
from verdantrock_leads.b2b_sources.acra.batch import BatchStore,load_batch_config
from verdantrock_leads.b2b_sources.acra.filtered_transport import DATASET_ID,download_body
from verdantrock_leads.b2b_sources.acra.isolated_candidates import CandidateError,CandidateStore,FILENAME
from verdantrock_leads.b2b_sources.acra.observed_stores import describe
from verdantrock_leads.b2b_sources.acra.rights_revisions import ReviewTerms,RightsRegistry
from verdantrock_leads.management.contracts import EmployeeWrite
from verdantrock_leads.management.service import ManagementService
from verdantrock_leads.worker.acra_provider import OfflineAcraTransport,ProviderRegistry
from verdantrock_leads.worker.contracts import WorkerError
from verdantrock_leads.worker.observed_acra import read_receipt
from verdantrock_leads.worker.observed_live import (
    COMMAND,GRANT_KIND,ObservedLiveApproval,approved_store_seal,preview,
)
from verdantrock_leads.worker.runtime import ExecutionContext,Worker
from verdantrock_leads.worker.service import WorkerService


@pytest.fixture
def bridge(tmp_path,monkeypatch):
    from alembic import command
    from alembic.config import Config

    now=[datetime.now(timezone.utc)-timedelta(days=1)]
    store=BatchStore(tmp_path/'acra-c-pilot-protocol.sqlite3')
    store.initialize()
    cfg=Config()
    cfg.set_main_option('script_location','acra_batch_migrations')
    cfg.set_main_option('sqlalchemy.url','sqlite:///'+store.path.as_posix())
    command.upgrade(cfg,'acra_batch0003')
    store.import_catalog([dict(dataset_id=DATASET_ID,shard='C',
        name="ACRA Information on Corporate Entities ('C')",source_version=None)],source='official_page')
    engine,legacy,_=setup_db(tmp_path,FILENAME)
    target=CandidateStore.initialize_fixture(tmp_path/FILENAME)
    monkeypatch.setattr(isolated_candidates,'DATA_ROOT',tmp_path)

    service=WorkerService.create(tmp_path/'worker.sqlite3',clock=lambda:now[0])
    management=ManagementService.create(tmp_path/'management.sqlite3',isolated_root=tmp_path)
    employee=management.bootstrap_employee(EmployeeWrite(issuer='https://owner.fixture.invalid',subject='test-owner',
        display_name='Fixture Owner',role='admin',countries=['SG']))
    actor=Principal(employee_id=employee['id'],role='admin',countries=['SG'])
    binding=dict(workspace_id=str(uuid4()),candidate=str(target.path),protocol=str(store.path),
        candidate_authority=target.installed(),worker_authority=service.authority_id)
    rights=RightsRegistry(management,binding,clock=lambda:now[0])
    rights.approve(actor,str(uuid4()),ReviewTerms(processing_country='CN',storage_country='CN',
        local_only_attested=True),verify_owner=lambda con:management.get(employee['id'],con=con))
    draft=preview(rights,now[0])
    operation=draft['operation_id']
    hashes={name+'_sha256':sha256(path.read_bytes()).hexdigest()
            for name,path in [('candidate',target.path),('protocol',store.path)]}
    proof=dict(draft=draft,store_seal=describe(target.path,store.path,target.installed()),
               provisioned_hashes=hashes)
    session=[True]
    approval=ObservedLiveApproval(management,employee['id'],operation,rights,lambda con,at:session[0])
    registry=ProviderRegistry.for_acra_c_pilot(store,engine,legacy,load_batch_config('config'),approval)
    service.provider_registry=registry

    def approve():
        def write(con,_):
            record=dict(payload=proof,authorization_id=approval.grant_id,issued_at=now[0].isoformat(),
                        valid_until=(now[0]+timedelta(minutes=10)).isoformat())
            item=management._insert(con,GRANT_KIND,employee['id'],record,natural=operation)
            return dict(record,id=item['id'])
        management._command(actor,operation,None,COMMAND,None,proof,write,admin=True)
        registry.adapter.observed_store_seal=approved_store_seal(rights,hashes)

    def advance(context, seconds):
        now[0]+=timedelta(seconds=seconds+(.005 if seconds else 0))
        context.check()

    monkeypatch.setattr(ExecutionContext,'delay',advance)
    yield service,store,target,rights,draft,approval,approve,hashes,session
    engine.dispose()


@pytest.mark.parametrize('case',['candidate','zero','quota_error','unsafe_fields','bad_ssic'])
def test_attended_run_uses_original_ledger_and_sealed_targets(bridge,monkeypatch,case):
    from verdantrock_leads.worker import observed_acra

    service,store,target,rights,draft,approval,approve,hashes,_=bridge
    with pytest.raises(WorkerError,match='authorization_missing'):
        approval.stage(service)
    assert service.history()==[] and service.budget()['requests']==0
    with pytest.raises(CandidateError,match='candidate_store_read_only'),target.connect(write=True):
        pytest.fail('unsealed write')
    approve()
    identity=approval.stage(service)
    assert identity==draft['execution_id']
    with pytest.raises(WorkerError,match='authorization_scope'):
        approval.stage(service)
    with pytest.raises(WorkerError,match='real_network_disabled'):
        Worker(service).run_once()
    meta=json.dumps(response_data()).encode()
    csv=payload(secondary='n.a.')
    if case=='zero':
        csv=csv.splitlines(keepends=True)[0]
    elif case=='unsafe_fields':
        csv=payload(name='FAKE ORDINARY info@example.invalid PTE LTD')
    elif case=='bad_ssic':
        csv=payload(secondary=' 23951.0')+payload(uen='202612346A').splitlines(keepends=True)[1]
    responses=[
        (200,meta,'application/json'),(201,b'{"code":0,"data":{"message":"started"}}'),
        (201,b'{"code":0,"data":{"status":"PROCESSING"}}'),
        (201,b'{"code":0,"data":{"status":"SUCCESS","url":"https://data.gov.sg/test.csv"}}'),
        (200,csv,'text/csv'),(200,meta,'application/json'),
    ]
    if case=='quota_error':
        responses=[(429,b'{"code":429}')]
    offline=OfflineAcraTransport(responses)
    calls=[]

    def fake_http(session, method,url,**options):
        assert not session.trust_env and options['verify'] and not options['allow_redirects']
        assert session.get_adapter('https://data.gov.sg').max_retries.total==0
        assert options['json']==(download_body(live_company_only=True) if '-download' in url else None)
        with service.store.connect() as con:
            latest=con.execute('SELECT status FROM worker_provider_calls ORDER BY usage_id DESC LIMIT 1').fetchone()
            assert latest[0]=='sending'
        calls.append(url.rsplit('/',1)[-1])
        return offline.request(method,url,**options)

    monkeypatch.setattr(requests.Session,'request',fake_http)
    parse_structure=observed_acra.inspect_csv_structure

    def structure_after_receive(raw,*args,**kwargs):
        with store.connect() as con:
            checkpoint=json.loads(con.execute("SELECT diagnostic_json FROM calls WHERE operation='download_file'").fetchone()[0])
        received=checkpoint['response_received']
        assert received['execution_id']==identity and received['usage_id']>0
        assert received['contract_version']=='source_response_fingerprint.v1'
        assert received['content_type']=='text/csv' and received['http_status']==200
        assert received['body_bytes']==len(raw) and received['body_sha256']==sha256(raw).hexdigest()
        assert 'csv_structure' not in checkpoint
        return parse_structure(raw,*args,**kwargs)

    monkeypatch.setattr(observed_acra,'inspect_csv_structure',structure_after_receive)
    execute=Worker.execute

    def diagnose(worker, context):
        try:
            return execute(worker,context)
        except WorkerError:
            raise
        except Exception as error:
            pytest.fail(str(error))

    monkeypatch.setattr(Worker,'execute',diagnose)
    assert Worker(service,lease_seconds=250).run_once(execution_id=identity)
    state=service.run(identity)
    accounting=service.provider_status(identity)
    expected={'candidate':6,'zero':6,'quota_error':1,'unsafe_fields':5,'bad_ssic':5}[case]
    assert len(calls)==accounting['canonical_reservations']==accounting['settled_calls']==expected,(state,accounting)
    assert not Worker(service).run_once(execution_id=identity)
    received=target.receipt(identity)
    if case in {'quota_error','unsafe_fields','bad_ssic'}:
        assert state['status']=='blocked' and not received and not read_receipt(store,identity)
        if case=='bad_ssic':
            with store.connect() as con:
                marker=json.loads(con.execute("SELECT diagnostic_json FROM calls WHERE operation='download_file'").fetchone()[0])
            assert marker['csv_structure']==dict(encoding='utf-8',header='matched',header_columns=9,
                actual_rows=2,observed_rows=2,known_field_types={name:'str' for name in observed_acra.COLUMNS},
                missing_fields=[],unrecognized_field_count=0)
            assert marker['rejection']==dict(stage='field_type',line=2,field='secondary_ssic_code',
                actual_fields=9,expected_fields=9,value_shape=dict(length=8,empty=False,blank=False,
                    known_missing_marker=False,five_ascii_digits=False,anomalous_whitespace=True,
                    unknown_format=True),secondary_pair_missing=False)
            assert marker['raw_sha256']==sha256(csv).hexdigest()
            assert '23951.0' not in json.dumps(marker)
        if case=='unsafe_fields':
            with store.connect() as con:
                marker=json.loads(con.execute("SELECT diagnostic_json FROM calls WHERE operation='download_file'").fetchone()[0])
            assert marker['rejection']['line']==2
            assert marker['rejection']['field']=='entity_name'
            assert marker['csv_structure']['actual_rows']==1
            assert 'example.invalid' not in json.dumps(marker)
    else:
        assert state['status']=='completed',state
        assert calls==['metadata','initiate-download','poll-download','poll-download','test.csv','metadata']
        assert received['committed'] and received['candidate_count']==int(case=='candidate')
        assert received['owner_scope_sha256']==draft['owner_scope_sha256']
        assert approved_store_seal(rights,hashes)
        result=read_receipt(store,identity)
        assert result['snapshot']['version_confidence']=='observed_metadata_stable'
        assert not result['source_receipt']['synthetic']  # Production-shaped path over inert HTTP.


def test_session_and_schema_are_required(bridge):
    service,_,target,rights,_,approval,approve,hashes,session=bridge
    approve()
    session[0]=False
    with pytest.raises(WorkerError,match='authorization_expired'):
        approval.stage(service)
    session[0]=True
    import sqlite3
    with sqlite3.connect(target.path) as connection:
        connection.execute('CREATE TABLE unexpected_schema(id)')
    with pytest.raises(ValueError,match='acra_review_binding_mismatch'):
        approved_store_seal(rights,hashes)
    assert service.history()==[]


def test_expired_rights_block_content_but_not_sealed_expiry_cleanup(bridge):
    _,protocol,target,rights,_,_,approve,hashes,_=bridge
    approve()
    sealed=CandidateStore(target.path,clock=lambda:rights.clock()+timedelta(days=91),
        observed_seal=approved_store_seal(rights,hashes),
        require_revision=lambda revision:rights.require(revision).revision_id)
    active_clock=rights.clock
    rights.clock=lambda:active_clock()+timedelta(days=91)
    with pytest.raises(CandidateError,match='acra_candidate_rights_unverified'):
        sealed.list()
    key=str(uuid4())
    result=sealed.cleanup(protocol,operation_id=key)
    assert result['status']=='completed' and sealed.cleanup(protocol,operation_id=key)==result


@pytest.mark.parametrize('code,description,accepted',[
    ('N/A','N.A.',True),('','',True),('23951','PRODUCTION OF CONCRETE',True),
    ('2395','',False),('MYSTERY','',False),('N/A','UNEXPECTED CONTENT',False),
])
def test_only_recognized_secondary_absence_is_normalized(code,description,accepted):
    from verdantrock_leads.b2b_sources.acra.pinned_csv import COLUMNS,CsvRejected,validate_rows

    csv=payload(secondary=code).removesuffix(b',\r\n')+b','+description.encode()+b'\r\n'
    if accepted:
        row=validate_rows(csv,COLUMNS,2*1024*1024,20,allow_missing_secondary_markers=True)[0]
        assert (row['secondary_ssic_code'],row['secondary_ssic_description'])==(
            ('','') if code in {'N/A',''} else (code,description))
    else:
        with pytest.raises(CsvRejected,match='invalid_ssic'):
            validate_rows(csv,COLUMNS,2*1024*1024,20,allow_missing_secondary_markers=True)


def test_csv_diagnostic_counts_only_complete_bounded_records():
    from verdantrock_leads.b2b_sources.acra.pinned_csv import COLUMNS,inspect_csv_structure

    content=payload()
    header, row=content.splitlines(keepends=True)
    def inspect(raw):
        return inspect_csv_structure(raw,COLUMNS,2*1024*1024,20)
    assert inspect(b'\xef\xbb\xbf'+header)==dict(encoding='utf-8-bom',header='matched',
        header_columns=9,actual_rows=0,observed_rows=0,known_field_types={name:'str' for name in COLUMNS},
        missing_fields=[],unrecognized_field_count=0)
    limited=inspect(header+row*21)
    assert limited['actual_rows'] is None and limited['observed_rows']==21
    bad_header=inspect(header.replace(b'entity_name',b'unverified_name'))
    assert bad_header['header']=='projection_mismatch' and bad_header['header_columns']==9
    assert bad_header['actual_rows'] is None
    assert bad_header['missing_fields']==['entity_name'] and bad_header['unrecognized_field_count']==1
    assert 'unverified_name' not in json.dumps(bad_header)
    assert inspect(content+b'\xff')['encoding']=='invalid_utf8'
