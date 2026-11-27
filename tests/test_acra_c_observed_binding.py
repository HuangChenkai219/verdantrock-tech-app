from copy import deepcopy
from datetime import datetime, timedelta
import json
import sqlite3
from uuid import uuid4

import pytest
import requests

from test_acra_c_metadata import response_data
from test_m2_1_provider import acra_environment, count
from test_task5_2_5_batch import payload
from verdantrock_leads.worker.runtime import Worker
from verdantrock_leads.worker.service import WorkerService


@pytest.fixture(autouse=True)
def forbid_external_http(monkeypatch):
    def denied(*args,**kwargs):
        pytest.fail('synthetic ACRA test attempted external HTTP')
    monkeypatch.setattr(requests.Session,'request',denied)


def test_exact_metadata_observations():
    from verdantrock_leads.b2b_sources.acra.observed_binding import compare_observations, observe

    data = response_data()
    data['data']['measurement'] = 'DECIMAL'

    def raw(number, **kwargs):
        return json.dumps(data, **kwargs).replace('"DECIMAL"', number).encode()

    a = observe(raw('0.123456789012345678901'))
    b = observe(raw('0.1234567890123456789010', indent=2, sort_keys=True))
    assert a['raw_metadata_sha256'] != b['raw_metadata_sha256']
    assert compare_observations(a, b) == 'serialization_only'
    assert a['dataset_version'] is None
    assert compare_observations(a, observe(raw('0.123456789012345678902'))) == 'release_properties_changed'
    with pytest.raises(ValueError):
        observe(raw('NaN'))


class InterruptedProcess(BaseException):
    pass


@pytest.fixture
def observed(tmp_path):
    yield from observed_environment(tmp_path)


def observed_environment(tmp_path, *, start=None, provision_rights=None):
    from verdantrock_leads.worker.observed_acra import ObservedPilot
    for env in acra_environment(tmp_path, protocol='acra-c-pilot-protocol.sqlite3',
                                candidates='acra-c-pilot-candidates.sqlite3', start=start):
        service = env['service']
        spec = env['spec'].model_copy(update={'timeout_seconds':240})
        plan = service.create_plan(spec,enabled=True)
        grant = env['grant'].model_copy(update={'authorization_id':'m2_fixture_'+str(uuid4()),
            'scope_hash':plan['scope_hash'],'maximum_runs':1,'maximum_requests':6})
        service.install_authorization(grant)
        service.bind_authorization(plan['plan_id'],grant.authorization_id)
        op = str(uuid4())
        run = service.trigger(plan['plan_id'], op)
        scope = ObservedPilot.for_fixture(service, run, op, env['legacy'],
                                         expires_at=env['now'][0]+timedelta(hours=1))
        env['store'].initialize(observed=True)
        registry=None
        if provision_rights is not None:
            scope,registry=provision_rights(env,scope)
        env.update(run=run, scope=scope)
        def advance(seconds):
            env['now'][0] += timedelta(seconds=seconds+(.001 if seconds else 0))
        env['adapter'].configure_observed_fixture(service,scope,delay=advance,rights_registry=registry)
        metadata = json.dumps(response_data()).encode()
        env['transport'].replace([
            (200, metadata, 'application/json'), (201, b'{"code":0,"data":{"message":"started"}}'),
            (201, b'{"code":0,"data":{"status":"PROCESSING"}}'),
            (201, b'{"code":0,"data":{"status":"SUCCESS","url":"https://data.gov.sg/projected.csv"}}'),
            (200, payload(), 'text/csv'), (200, metadata, 'application/json'),
        ])
        yield env


def test_worker_observed_snapshot(observed):
    from verdantrock_leads.worker.observed_acra import read_receipt
    e = observed
    identity = e['run']['execution_id']
    assert Worker(e['service'],lease_seconds=90).run_once(execution_id=identity)
    result=e['service'].run(identity)
    assert result['status'] == 'completed',result['error_code']
    receipt = read_receipt(e['store'], identity)
    assert receipt['snapshot']['version_confidence'] == 'observed_metadata_stable'
    assert receipt['snapshot']['official_dataset_version'] is None
    assert receipt['snapshot']['row_count'] == 1
    assert receipt['candidate_contract']['accepted'] and not receipt['candidate_contract']['committed']
    assert e['service'].provider_status(identity)['settled_calls'] == 6
    assert len(e['transport'].calls) == 6
    starts = [datetime.fromisoformat(row['started_at']) for row in e['store'].calls()]
    assert all((b-a).total_seconds()>=13 for a,b in zip(starts,starts[1:]))
    assert (starts[-1]-starts[0]).total_seconds()>=65
    assert count(e) == 0
    assert not Worker(e['service']).run_once(execution_id=identity)
    with pytest.raises(sqlite3.IntegrityError,match='immutable observed snapshot'):
        with e['store'].connect(write=True) as con:
            con.execute("UPDATE observed_c_snapshots SET receipt_json='{}'")


@pytest.mark.parametrize('fault,after_calls',[
    ('before_checkpoint',6),('usage_settlement',6),('checkpoint_committed',6),
    ('after_reserved',5),('after_sent',6),('after_returned',6),
    ('snapshot_committed',6),
])
def test_directed_cold_start_preserves_original_calls(observed,monkeypatch,fault,after_calls):
    from verdantrock_leads.worker.observed_acra import AFTER, ObservedExecution, ObservedRequestAuthority, read_receipt
    from verdantrock_leads.worker.runtime import ExecutionContext
    from verdantrock_leads.worker.contracts import WorkerError
    e=observed
    identity=e['run']['execution_id']
    target={'before_checkpoint':'checkpoint_file','usage_settlement':'settle','checkpoint_committed':'observe',
            'after_reserved':'reserve','after_sent':'finish','after_returned':'finish',
            'snapshot_committed':'persist_receipt'}[fault]
    fired=[]
    owner=ObservedRequestAuthority if target=='settle' else ObservedExecution
    original=getattr(owner,target)

    def break_once(flow,*args,**kwargs):
        if (target in {'reserve','finish'} and flow.phase!=AFTER or target=='observe' and args[0]!=AFTER
                or target=='settle' and not flow.execution.file_checkpoint()):
            return original(flow,*args,**kwargs)
        if not fired:
            fired.append(True)
            if fault not in {'before_checkpoint','checkpoint_committed','after_sent','usage_settlement'}:
                original(flow,*args,**kwargs)
            if fault=='after_sent':
                # Reserve and start were durable; a timeout has no HTTP response.
                original(flow,args[0],**{**kwargs,'status':'network_error','http_status':None})
            raise InterruptedProcess
        return original(flow,*args,**kwargs)

    monkeypatch.setattr(owner,target,break_once)
    with pytest.raises(InterruptedProcess):
        Worker(e['service'],lease_seconds=90).run_once(execution_id=identity)
    old=e['service'].run(identity,internal=True)
    used=e['service'].budget()['requests']
    assert fired and used in (5,6)
    assert not Worker(e['service']).run_once(execution_id=identity,resume_observed=True)
    e['now'][0]=datetime.fromtimestamp(old['lease_until'],e['now'][0].tzinfo)+timedelta(seconds=1)
    stale=ExecutionContext(e['service'],old)
    with pytest.raises(WorkerError,match='lease_lost'):
        stale.check()
    reopened=WorkerService(e['service'].path,clock=lambda:e['now'][0],provider_registry=e['registry'])
    other=Worker(reopened,lease_seconds=90)
    assert other.run_once(execution_id=identity,resume_observed=True)
    result=reopened.run(identity)
    assert len(e['transport'].calls)==after_calls
    assert reopened.budget()['requests']==6
    if fault in {'after_reserved','after_sent','after_returned'}:
        assert result['status']=='needs_reconciliation'
        assert result['external_pending']
        assert read_receipt(e['store'],identity) is None
        assert other.run_once(execution_id=identity,resume_observed=True)
        assert len(e['transport'].calls)==after_calls and reopened.budget()['requests']==6
    else:
        assert result['status']=='completed',result
        assert read_receipt(e['store'],identity)['snapshot']['usage_id']==5
        assert reopened.provider_status(identity)['settled_calls']==6
        assert not other.run_once(execution_id=identity,resume_observed=True)


@pytest.mark.parametrize('change,reason',[
    ('time','release_time_changed'),('manager','dataset_manager_changed'),
    ('coverageEnd','release_properties_changed'),('unknown','release_properties_changed'),
    ('full','full_schema_changed'),('type','projection_changed'),
    ('id','metadata_dataset_identity'),('order','metadata_field_mapping'),
    ('count','metadata_full_schema_structure'),('zone','metadata_update_time'),
])
def test_observed_metadata_drift_aborts(change,reason):
    from verdantrock_leads.b2b_sources.acra.observed_binding import compare_observations, observe
    value=response_data()
    same=deepcopy(value)
    d=same['data']; schema=d['columnMetadata']
    if change=='time':d['lastUpdatedAt']='2026-11-02T00:00:00Z'
    if change=='manager':d['managedBy']='Accounting and Corporate Regulatory Authority'
    if change=='coverageEnd':d[change]='2026-11-01'
    if change=='unknown':d['foreign_key']={'data':1}
    if change=='full':schema['metaMapping']['address_type']['annotation']={'preserved':False}
    if change=='type':schema['metaMapping']['uen']['dataType']=2
    if change=='id':d['datasetId']='d_'+'a'*32
    if change=='order':schema['order']=schema['order'][::-1]
    if change=='count':schema['order']=schema['order'][1:]
    if change=='zone':d['lastUpdatedAt']='2026-11-01T00:00:00'
    a=observe(json.dumps(value).encode())
    if reason.startswith('metadata_'):
        with pytest.raises(ValueError,match=reason):observe(json.dumps(same).encode())
    else:
        assert compare_observations(a,observe(json.dumps(same).encode()))==reason


def test_metadata_duplicate_and_invalid_encoding():
    from verdantrock_leads.b2b_sources.acra.observed_binding import VersionConfidence, observe
    for raw in (b'{"code":0,"code":0}',b'{"x":"\xff"}'):
        with pytest.raises(ValueError,match='response_format'):observe(raw)
    assert [value.value for value in VersionConfidence if value.permits_candidate]==['official_version','observed_metadata_stable']


def test_legacy_migration_preserves_existing_tables_and_rows(tmp_path):
    from test_task5_2_5_batch import catalog
    store,_=catalog(tmp_path,'acra-c-pilot-protocol.sqlite3')
    with store.connect() as con:
        assert con.execute('SELECT version_num FROM alembic_version').fetchone()[0]=='acra_batch0002'
        old={name:[tuple(r) for r in con.execute(f'SELECT * FROM {name}')]
             for name in ('version_batches','version_calls','version_selections','datasets','calls')}
    assert store.initialize(observed=True)['revision']=='acra_batch0003'
    with store.connect() as con:
        assert con.execute('PRAGMA integrity_check').fetchone()[0]=='ok'
        assert not con.execute('PRAGMA foreign_key_check').fetchall()
        assert all([tuple(r) for r in con.execute(f'SELECT * FROM {name}')]==rows for name,rows in old.items())


@pytest.mark.parametrize('result,expected,calls',[
    ('drift','release_time_changed',6),('invalid_after','metadata_update_time',6),
    ('limited','api_http_error',6),('denied_projection','filter_unverified',5),
    ('zero','completed',6),('invalid_file','invalid_encoding',5),
])
def test_end_to_end_admission_boundary(observed,result,expected,calls):
    from verdantrock_leads.worker.observed_acra import read_receipt
    e=observed; identity=e['run']['execution_id']
    wire=list(e['transport'].responses)
    data=response_data()
    if result in {'drift','invalid_after'}:
        data['data']['lastUpdatedAt']='2026-11-25T01:00:00Z' if result=='drift' else '2026-11-25T01:00:00'
        wire[-1]=(200,json.dumps(data).encode(),{'Content-Type':'application/json'})
    if result=='limited':wire[-1]=(429,b'{}',{'Content-Type':'application/json'})
    if result=='denied_projection':wire[-2]=(200,payload(status='Struck Off'),{'Content-Type':'text/csv'})
    if result=='invalid_file':wire[-2]=(200,b'\xff',{'Content-Type':'text/csv'})
    if result=='zero':wire[-2]=(200,payload().splitlines(keepends=True)[0],{'Content-Type':'text/csv'})
    e['transport'].replace([(status,content,*([headers['Content-Type']] if headers else []))
                            for status,content,headers in wire])
    assert Worker(e['service'],lease_seconds=90).run_once(execution_id=identity)
    run=e['service'].run(identity)
    assert run['error_code']==expected,run
    assert len(e['transport'].calls)==calls and e['service'].budget()['requests']==calls
    r=read_receipt(e['store'],identity)
    if result=='zero':
        assert run['status']=='completed' and r['snapshot']['row_count']==0
    else:
        assert run['status']=='blocked' and r is None
    directory=e['store'].path.parent/'acra-c-file-evidence'
    if result in {'invalid_file','denied_projection'}:assert not directory.exists()
    assert count(e)==0


def test_file_expiry_and_failed_dpapi_readback_do_not_release_usage(observed,monkeypatch):
    from verdantrock_leads.b2b_sources.acra import pinned_csv_evidence
    from verdantrock_leads.worker.observed_acra import read_receipt
    from verdantrock_leads.b2b_sources.acra.filtered_transport import FilteredDownloadError

    e=observed; identity=e['run']['execution_id']
    decrypt=pinned_csv_evidence._unprotect
    def fail_readback(*_):raise ValueError('unreadable_ciphertext')
    monkeypatch.setattr(pinned_csv_evidence,'_unprotect',fail_readback)
    assert Worker(e['service'],lease_seconds=90).run_once(execution_id=identity)
    assert e['service'].run(identity)['status']=='needs_reconciliation'
    assert e['service'].budget()['requests']==len(e['transport'].calls)==5
    assert read_receipt(e['store'],identity) is None
    monkeypatch.setattr(pinned_csv_evidence,'_unprotect',decrypt)
    with pytest.raises(FilteredDownloadError,match='csv_evidence_expired'):
        pinned_csv_evidence.read_observed_response(e['store'].path,identity,now=e['scope'].expires_at)
    e['now'][0]=e['scope'].expires_at
    assert not Worker(e['service']).run_once(execution_id=identity)
    assert len(e['transport'].calls)==5


def test_preflight_controls_and_canonical_reservation_failure(observed,monkeypatch):
    from verdantrock_leads.multi_source.usage import UsageLedger
    from verdantrock_leads.worker.contracts import WorkerError

    e=observed; identity=e['run']['execution_id']
    with pytest.raises(WorkerError,match='real_network_disabled'):
        Worker(e['service']).run_once()
    with pytest.raises(WorkerError,match='real_network_disabled'):
        e['service'].tick()
    with pytest.raises(WorkerError,match='authorization_scope'):
        Worker(e['service']).run_once(execution_id=str(uuid4()))

    def deny(*args,**kwargs):raise WorkerError('request_budget')
    monkeypatch.setattr(UsageLedger,'reserve',deny)
    assert Worker(e['service']).run_once(execution_id=identity)
    assert e['service'].run(identity)['error_code']=='request_budget'
    assert not e['transport'].calls and e['service'].budget()['requests']==0


def test_persisted_mode_does_not_fall_back_to_legacy_on_cold_start(observed):
    from verdantrock_leads.worker.acra_provider import AcraProvider, OfflineAcraTransport, ProviderRegistry

    e=observed; identity=e['run']['execution_id']
    transport=OfflineAcraTransport([])
    legacy=AcraProvider(e['store'],e['engine'],e['legacy'],e['config'],transport=transport)
    restarted=WorkerService(e['service'].path,clock=lambda:e['now'][0],provider_registry=ProviderRegistry(legacy))
    assert not Worker(restarted).run_once(execution_id=identity)
    assert restarted.run(identity)['error_code']=='real_network_disabled'
    assert not transport.calls and restarted.budget()['requests']==0
