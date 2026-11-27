"""The production ACRA pipeline with inert wire responses and isolated stores."""
from datetime import date,datetime,timedelta,timezone
import hashlib
import json
from pathlib import Path

import pytest
from sqlalchemy import select,func
from sqlalchemy.orm import Session

from test_task5_2_5_batch import catalog,payload,C
from test_task5_2_acra_service import setup_db
from test_task5_2_acra_adapter import metadata
from test_task5_2_5_executor import initiation,ready,pending
from verdantrock_leads.worker.service import WorkerService
from verdantrock_leads.worker.runtime import Worker
from verdantrock_leads.worker.contracts import TaskSpec,StandingAuthorization,WorkerError
from verdantrock_leads.b2b_sources.acra.db import ACRACandidate


def wire(version='2026-10-14T09:16:54Z', *, drift=False,rows=None):
    def meta(v):
        p=metadata();p['data']['lastUpdatedAt']=v
        return (200,json.dumps(p).encode())
    url=b'{"code":0,"data":{"status":"SUCCESS","url":"https://data.gov.sg/test.csv"}}'
    return [meta(version),(201,b'{"code":0,"data":{"message":"started"}}'),(201,url),
        meta('2026-10-15T00:00:00Z' if drift else version),(200,rows or payload())]


@pytest.fixture
def environment(tmp_path):
    yield from acra_environment(tmp_path)


def acra_environment(tmp_path, *, protocol='batch.sqlite3', candidates='test.sqlite3', start=None):
    from verdantrock_leads.worker.acra_provider import AcraProvider,OfflineAcraTransport,ProviderRegistry
    store,config=catalog(tmp_path,protocol)
    with store.connect(write=True) as con:
        con.execute("UPDATE datasets SET origin='official_api'")
    engine,legacy,_=setup_db(tmp_path,candidates)
    current=[start or datetime(2026,10,15,1,0,tzinfo=timezone.utc)]
    transport=OfflineAcraTransport(wire())
    adapter=AcraProvider(store,engine,legacy,config,transport=transport)
    registry=ProviderRegistry(adapter)
    service=WorkerService.create(tmp_path/'worker.sqlite3',clock=lambda:current[0],provider_registry=registry)
    spec=TaskSpec(scope=dict(country_code='SG',region='sg_west_tile8',industries=['ready_mix_concrete_manufacturer'],
        purposes=['registry_identity'],providers=['sg_acra']),provider='sg_acra',handler='provider',
        acra_selection=dict(shard='C',dataset_id=C,side='primary',code='23951'),
        schedule=dict(timezone='Asia/Singapore',local_time='09:00:02',anchor_date=date(2026,10,15)),
        limits=dict(max_requests=6,max_records=20,max_bytes=2097152,max_cost_usd='0'))
    plan=service.create_plan(spec,enabled=True)
    service.set_source_policy('sg_acra',approved=True,license_version=adapter.permission_version)
    grant=StandingAuthorization(authority_id=service.authority_id,scope_hash=plan['scope_hash'],
        valid_from=current[0]-timedelta(seconds=1),valid_until=current[0]+timedelta(days=4),
        minimum_interval_seconds=1,maximum_runs=10,maximum_requests=20,maximum_requests_per_run=6,
        maximum_requests_per_day=10,maximum_cost_microusd=0,license_version=adapter.permission_version,
        actor='ISOLATED M2.1',reference='Synthetic protocol integration, no real HTTP authorization')
    service.install_authorization(grant);service.bind_authorization(plan['plan_id'],grant.authorization_id)
    yield dict(service=service,store=store,engine=engine,legacy=legacy,config=config,adapter=adapter,
        registry=registry,transport=transport,now=current,spec=spec,plan=plan,grant=grant,tmp=tmp_path)
    engine.dispose()


def run(e):
    e['now'][0]+=timedelta(seconds=2)
    assert len(e['service'].tick())==1
    assert Worker(e['service']).run_once()
    return e['service'].history()[0]


def count(e):
    with Session(e['engine']) as session:
        return session.scalar(select(func.count()).select_from(ACRACandidate))


def test_due_provider_uses_real_pipeline_and_one_spend_authority(environment):
    e=environment;r=run(e);s=e['service']
    assert r['status']=='completed' and r['receipt']['synthetic'] is True
    assert r['receipt']['actual_requests']==5 and r['receipt']['processed_records']==1
    assert s.budget()['requests']==5 and len(e['store'].calls())==5 and count(e)==1
    assert len(e['transport'].calls)==5
    state=s.provider_status(r['execution_id'])
    assert state['budget_authority']=='worker_usage_ledger' and state['mirrored_calls']==5
    assert state['reconciliation_required'] is False
    assert e['service'].tick()==[]
    assert e['store'].links()


def test_locked_version_drift_stops_before_download(environment):
    e=environment;e['transport'].replace(wire(drift=True));r=run(e)
    assert r['status']=='blocked' and r['error_code']=='source_version_changed'
    assert len(e['transport'].calls)==4 and count(e)==0


def test_budget_does_not_reset_between_child_grants(environment):
    e=environment;s=e['service']
    # A narrower new fixture grant; the installed grant is immutable.
    g=e['grant'].model_copy(update={'authorization_id':'m2_fixture_00000000-0000-0000-0000-000000000001',
        'maximum_requests':4,'maximum_requests_per_run':4,'maximum_requests_per_day':4})
    s.install_authorization(g);s.bind_authorization(e['plan']['plan_id'],g.authorization_id)
    r=run(e)
    assert r['status']=='blocked' and r['error_code']=='request_budget'
    assert s.budget()['requests']==4 and len(e['transport'].calls)==4 and count(e)==0


def test_unknown_request_crash_recovers_to_reconciliation_without_resend(environment):
    e=environment;s=e['service'];original=e['transport'].request
    class ProcessExit(BaseException):pass
    def crash(*a,**kw):
        if len(e['transport'].calls)==1:raise ProcessExit()
        return original(*a,**kw)
    e['transport'].request=crash
    with pytest.raises(ProcessExit):run(e)
    r=s.history()[0];assert r['external_pending']
    e['now'][0]+=timedelta(seconds=20)
    assert s.recover()==1 and s.run(r['execution_id'])['status']=='needs_reconciliation'
    assert Worker(s).run_once() is False
    assert s.budget()['requests']==2 and len(e['transport'].calls)==1
    with pytest.raises(WorkerError,match='unsafe_resume'):s.resume(r['execution_id'])


def test_complete_checkpoint_recovers_without_second_download(environment,monkeypatch):
    e=environment;s=e['service'];original=s.finish
    monkeypatch.setattr(s,'finish',lambda *a,**k:(_ for _ in ()).throw(SystemExit()))
    with pytest.raises(SystemExit):run(e)
    r=s.history()[0];assert not r['external_pending'] and count(e)==1
    monkeypatch.setattr(s,'finish',original);e['now'][0]+=timedelta(seconds=20)
    assert s.recover()==1
    Worker(s).run_once()
    assert s.run(r['execution_id'])['status']=='completed'
    assert len(e['transport'].calls)==5 and count(e)==1 and s.budget()['requests']==5


def test_waiting_does_not_reinitiate_or_replenish_poll_cap(environment):
    e=environment;e['transport'].replace(wire()[:2]+[(201,b'{"code":0,"data":{"status":"PROCESSING"}}')]*2)
    r=run(e);assert r['status']=='waiting'
    e['service'].resume(r['execution_id']);Worker(e['service']).run_once()
    assert e['service'].run(r['execution_id'])['status']=='waiting'
    assert len(e['transport'].calls)==4


def test_unbound_worker_and_real_transport_remain_blocked(environment):
    import requests
    from verdantrock_leads.worker.acra_provider import AcraProvider
    e=environment
    with pytest.raises(WorkerError,match='real_network_disabled'):
        AcraProvider(e['store'],e['engine'],e['legacy'],e['config'],transport=requests.Session())
    plain=WorkerService(e['service'].path)
    with pytest.raises(WorkerError,match='real_network_disabled'):plain.set_enabled(e['plan']['plan_id'],True)


def test_second_observation_unchanged_reuses_uen_and_old_job(environment):
    e=environment;first=run(e);e['now'][0]+=timedelta(days=1)
    e['transport'].replace(wire()[:1]);assert len(e['service'].tick())==1
    Worker(e['service']).run_once();r=e['service'].history()[0]
    assert r['status']=='skip_unchanged' and count(e)==1
    assert r['receipt']['actual_requests']==1 and r['receipt']['processed_records']==0
    assert e['service'].budget()['requests']==6


def test_partial_file_is_not_reported_as_complete(environment):
    e=environment;header,row=payload().decode().splitlines()
    data='\r\n'.join([header]+[row]*21).encode()
    e['transport'].replace(wire(rows=data));r=run(e)
    assert r['status']=='partial' and r['receipt']['processed_records']==20
    assert r['receipt']['known_total_records'] is None and count(e)==1


def test_revocation_between_requests_stops_and_keeps_evidence(environment):
    e=environment;original=e['transport'].request
    def revoke(*a,**kw):
        response=original(*a,**kw)
        if len(e['transport'].calls)==1:e['service'].revoke_authorization(e['grant'].authorization_id)
        return response
    e['transport'].request=revoke;r=run(e)
    assert r['status'] in {'blocked','needs_reconciliation'}
    assert len(e['transport'].calls)==1 and e['service'].budget()['requests']==1


def test_provider_errors_and_budget_are_readable_through_existing_m3(environment):
    from verdantrock_leads.api import create_app
    from verdantrock_leads.api.contracts import ApiSettings
    from verdantrock_leads.api.auth import Principal,DevelopmentIdentity
    from verdantrock_leads.multi_source.odbl_store import ODbLStore
    from fastapi.testclient import TestClient
    e=environment;r=run(e);osm=e['tmp']/'osm.sqlite3';ODbLStore(osm)
    identity=DevelopmentIdentity(token_sha256=hashlib.sha256(b'isolated-token-for-api-test-12345678').hexdigest(),
        principal=Principal(employee_id='fixture-admin',role='admin',countries=['SG']),
        expires_at=datetime.now(timezone.utc)+timedelta(hours=1))
    app=create_app(ApiSettings(mode='development',isolated_root=e['tmp'],database=Path(e['engine'].url.database),
        osm_database=osm,worker_database=e['service'].path),identities=[identity])
    c=TestClient(app);h={'Authorization':'Bearer isolated-token-for-api-test-12345678'}
    result=c.get('/v1/worker/runs/'+r['execution_id'],headers=h)
    assert result.status_code==200 and result.json()['data']['status']=='completed'
    assert 'lease_token' not in result.text and 'acra_database' not in result.text
    assert c.get('/v1/worker/budget',headers=h).json()['data']['requests']==5
    assert c.get('/v1/worker/logs',headers=h).status_code==200
    from test_m3_api import spec
    from verdantrock_leads.api.contracts import PlanBody
    from verdantrock_leads.lead_collection.contracts import fingerprint
    response=c.post('/v1/worker/plans',json=spec(),headers={**h,'Idempotency-Key':'legacy-command-shape'})
    assert response.status_code==201
    legacy_payload=PlanBody.model_validate(spec()).model_dump(mode='json',exclude={'acra_selection'})
    expected=fingerprint(dict(actor='fixture-admin',command='create',target_id=None,payload=legacy_payload,expected_revision=None))
    with e['service'].store.connect() as con:
        assert con.execute("SELECT payload_hash FROM worker_commands WHERE operation_id='legacy-command-shape'").fetchone()[0]==expected


def test_pinned_version_is_checked_before_initiate(environment):
    e=environment;s=e['service']
    g=e['grant'].model_copy(update={'authorization_id':'m2_fixture_00000000-0000-0000-0000-000000000002',
        'version_policy':'pinned','pinned_version':'2026-09-16T00:00:00+00:00'})
    s.install_authorization(g);s.bind_authorization(e['plan']['plan_id'],g.authorization_id)
    r=run(e)
    assert r['status']=='blocked' and r['error_code']=='source_version_changed'
    assert len(e['transport'].calls)==1


def test_delegated_acra_grant_cannot_spend_standalone(environment):
    from verdantrock_leads.b2b_sources.acra.batch import BatchStore
    from verdantrock_leads.b2b_sources.acra.version_binding import reserve_version_call
    from verdantrock_leads.b2b_sources.acra.filtered_transport import FilteredDownloadError
    e=environment;r=run(e);identity=e['service'].provider_status(r['execution_id'])['child_authorization_id']
    with pytest.raises(FilteredDownloadError,match='worker_authority_required'):
        reserve_version_call(BatchStore(e['store'].path),identity,0,'metadata',phase='discover',config=e['config'])
    assert e['service'].budget()['requests']==5


def test_same_csv_local_reimport_does_not_duplicate_enterprise(environment):
    from verdantrock_leads.b2b_sources.acra.batch import ingest_csv
    e=environment;r=run(e)
    task=json.loads(e['store'].jobs()[0]['plan_json'])
    result=ingest_csv(e['store'],e['engine'],e['legacy'],e['config'],task,payload(),
        observed_at=e['now'][0],synthetic=True)
    assert result['new_candidates']==0 and count(e)==1 and e['service'].budget()['requests']==5


def test_failed_processing_does_not_mark_zero_enterprises_as_success(environment):
    e=environment;responses=wire();responses[-1]=(200,b'unsafe,personal_name\nnot,allowed')
    e['transport'].replace(responses);r=run(e)
    assert r['status']=='blocked' and count(e)==0
    assert r['receipt']['processed_records']==0


def test_expired_grant_blocks_before_any_provider_request(environment):
    e=environment;e['now'][0]+=timedelta(days=5)
    e['service'].trigger(e['plan']['plan_id'],'expired')
    Worker(e['service']).run_once();r=e['service'].history()[0]
    assert r['status']=='blocked' and r['error_code']=='authorization_expired'
    assert e['transport'].calls==[]


def test_scope_cannot_select_another_shard_or_industry_without_binding(environment):
    e=environment;changed=e['spec'].model_copy(deep=True)
    changed.acra_selection.dataset_id='d_00000000000000000000000000000000'
    with pytest.raises(WorkerError,match='authorization_scope'):
        e['service'].create_plan(changed,enabled=True)


def test_formal_authorization_proposal_is_validated_but_never_executable(environment):
    from verdantrock_leads.worker.authorization_policy import ProviderAuthorizationProposal
    e=environment
    draft=ProviderAuthorizationProposal(kind='one_time',scope_hash=e['plan']['scope_hash'],
        authority_id=e['service'].authority_id,country_code='SG',region='sg_west_tile8',
        effective_source_scope='SG_registry_name_shard',selection=e['spec'].acra_selection,
        industry='ready_mix_concrete_manufacturer',valid_from=e['now'][0],valid_until=e['now'][0]+timedelta(days=1),
        license_snapshot=e['adapter'].permission_version,maximum_runs=1,maximum_requests=6,
        maximum_requests_per_run=6,maximum_requests_per_day=6,maximum_cost_microusd=0,minimum_interval_seconds=86400)
    assert draft.status=='draft_non_executable' and draft.executable is False
    with pytest.raises(ValueError):ProviderAuthorizationProposal.model_validate({**draft.model_dump(),'maximum_runs':2})
    with pytest.raises(ValueError):ProviderAuthorizationProposal.model_validate({**draft.model_dump(),'executable':True})
    with pytest.raises(ValueError):e['service'].install_authorization(draft)


def test_total_budget_spans_multiple_daily_delegations(environment):
    e=environment;s=e['service']
    g=e['grant'].model_copy(update={'authorization_id':'m2_fixture_00000000-0000-0000-0000-000000000003',
        'maximum_requests':6,'maximum_requests_per_day':6})
    s.install_authorization(g);s.bind_authorization(e['plan']['plan_id'],g.authorization_id)
    run(e)
    for day in range(2):
        e['now'][0]+=timedelta(days=1);e['transport'].replace(wire()[:1])
        s.tick();Worker(s).run_once()
    r=s.history()[0]
    assert r['status']=='blocked' and r['error_code']=='request_budget'
    assert len(e['transport'].calls)==6 and s.budget()['requests']==6 and count(e)==1


def test_cross_database_reservation_gap_never_sends_or_refunds(environment,monkeypatch):
    from verdantrock_leads.worker.provider_accounting import RequestAuthority
    e=environment;original=RequestAuthority.reserve
    class ProcessExit(BaseException):pass
    def crash(self,*args,**kwargs):
        original(self,*args,**kwargs)
        raise ProcessExit()
    monkeypatch.setattr(RequestAuthority,'reserve',crash)
    with pytest.raises(ProcessExit):run(e)
    s=e['service'];r=s.history()[0]
    assert s.budget()['requests']==1 and e['store'].calls()==[] and e['transport'].calls==[]
    assert s.provider_status(r['execution_id'])['mirrored_calls']==0
    e['now'][0]+=timedelta(seconds=20);s.recover()
    assert s.run(r['execution_id'])['status']=='needs_reconciliation'
    assert s.budget()['requests']==1


def test_permission_change_blocks_before_new_calls(environment):
    e=environment;e['legacy'].rights.retention='denied'
    e['now'][0]+=timedelta(seconds=2);e['service'].tick();Worker(e['service']).run_once()
    r=e['service'].history()[0]
    assert r['status']=='blocked' and r['error_code']=='source_rights'
    assert e['transport'].calls==[]


def test_unknown_initiation_ack_is_not_settled_as_a_known_failure(environment):
    e=environment;responses=wire();responses[1]=(201,b'{"code":0,"data":{}}')
    e['transport'].replace(responses);r=run(e)
    assert r['status']=='needs_reconciliation' and len(e['transport'].calls)==2
    assert count(e)==0


def test_uncertain_business_ingest_requires_reconciliation(environment,monkeypatch):
    from verdantrock_leads.b2b_sources.acra import batch_executor
    e=environment
    monkeypatch.setattr(batch_executor,'ingest_csv',lambda *a,**k:(_ for _ in ()).throw(RuntimeError('private-source-content')))
    r=run(e)
    assert r['status']=='needs_reconciliation' and e['service'].budget()['requests']==5
    assert 'private-source-content' not in json.dumps(r)
