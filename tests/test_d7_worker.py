from datetime import timedelta
import json
import sqlite3

import pytest
from test_m2_1_provider import environment
from test_m3_2_publication import publication
from test_d6_planning import source_request,compiler
from test_d7_ingress import setup_store
from test_d6_fields import review


def approved(p,source):
    from verdantrock_leads.worker.compiled_provider import OfflineCompiledProvider,OfflineCompiledRegistry
    from verdantrock_leads.management.publication import PublicationService,PublicationDraft
    from verdantrock_leads.management.contracts import AuthorizationRequest,ApprovalDecision
    worker=p['e']['service'];body=source_request(p,(source,))
    for original,destination in [(p['e']['adapter'].database,p['e']['tmp']/'leads.sqlite3'),(p['e']['tmp']/'map.sqlite3',p['e']['tmp']/'osm_leads.sqlite3')]:
        with sqlite3.connect(original) as old,sqlite3.connect(destination) as new:old.backup(new)
    store,_=setup_store(p['e']['tmp'])
    path=p['e']['tmp']/('osm_leads.sqlite3' if source=='osm' else 'leads.sqlite3')
    with sqlite3.connect(path) as c:
        grant=json.loads(c.execute('SELECT grant_json FROM test_ingress_grants WHERE provider=?',(source,)).fetchone()[0])
        grant['dataset_id']='d6-synthetic-osm-v1' if source=='osm' else '2026-09-23.1'
        c.execute('UPDATE test_ingress_grants SET grant_json=? WHERE provider=?',(json.dumps(grant),source))
    adapter=OfflineCompiledProvider(management=p['m'],config_dir=p['e']['adapter'].router.directory,database=p['e']['tmp']/'leads.sqlite3',ingress=store)
    worker.provider_registry=OfflineCompiledRegistry(adapter)
    service=PublicationService(p['m'],worker,isolated_root=p['e']['tmp'])
    compiled=compiler(p).compile(body,p['actors']['admin']);now=worker.clock()
    req=p['m'].request_authorization(p['actors']['researcher'],'d7-request',AuthorizationRequest(scope=compiled['scope'],valid_from=now-timedelta(seconds=1),valid_until=now+timedelta(days=4),maximum_requests=10,maximum_daily_requests=10,maximum_cost_microusd=0,minimum_interval_seconds=86400,source_version='discover_then_lock',license_reference='D7 synthetic test storage only no business grant'))
    p['m'].decision(p['actors']['admin'],'d7-approve',req['revision'],req['id'],ApprovalDecision(action='approve',reason='D7 isolated test only'))
    worker.set_source_policy(source,approved=True,license_version=adapter.permission_version)
    row=service.draft(p['actors']['researcher'],'d7-draft',PublicationDraft(configurations=body.configurations,authorization_request_id=req['id'],limits=body.limits))
    row=service.validate(p['actors']['researcher'],'d7-validate',row['id'],row['revision'])
    row=service.decide(p['actors']['admin'],'d7-decide',row['id'],row['revision'],'approve','Independent synthetic storage approval')
    row=service.publish(p['actors']['admin'],'d7-publish',row['id'],row['revision'])
    service.handoff(p['actors']['admin'],'d7-handoff',row['id'],row['revision'])
    p['e']['now'][0]+=timedelta(seconds=2);assert worker.tick()
    return worker,store


@pytest.mark.parametrize('source',['osm','overture'])
def test_approved_worker_commits_and_existing_api_queries_storage(publication,source):
    from verdantrock_leads.worker.runtime import Worker
    from verdantrock_leads.lead_collection.service import LeadCollectionService
    from verdantrock_leads.lead_collection.contracts import LeadQuery
    worker,store=approved(publication,source);assert Worker(worker).run_once()
    run=worker.history()[0];assert run['status']=='completed'
    result=worker.compiled_result(run['execution_id'])
    assert result['ingested'] and not result['business_ingested']
    receipt=store.receipt(source,run['execution_id']);assert receipt['lead_ids']
    app=LeadCollectionService(publication['e']['tmp']/'leads.sqlite3',publication['e']['tmp']/'osm_leads.sqlite3',test_ingress=True)
    rows=app.query(LeadQuery(country_code='SG',provider=source)).items
    assert set(receipt['lead_ids']) <= {r.id for r in rows}
    assert app.detail(receipt['lead_ids'][0]).storage_scope=='synthetic_test'
    admission=app.crm_projection(receipt['lead_ids'][0])
    assert not admission['eligible'] and admission['prefills']=={} and admission['blocked_reason']=='synthetic_test_not_business_eligible'
    from verdantrock_leads.api.app import create_app
    from verdantrock_leads.api.contracts import ApiSettings
    from verdantrock_leads.management.publication import PublicationService
    from fastapi.testclient import TestClient
    settings=ApiSettings(mode='development',isolated_root=publication['e']['tmp'],database=app.database,
        osm_database=app.osm_database,worker_database=worker.path,test_ingress=True)
    http=create_app(settings,management=publication['m'],publication=PublicationService(publication['m'],worker,isolated_root=publication['e']['tmp']))
    with TestClient(http,raise_server_exceptions=False) as client:
        headers={'Authorization':'Bearer '+publication['tokens']['researcher']}
        response=client.get('/v1/leads',params={'country_code':'SG','provider':source},headers=headers)
        assert response.status_code==200,response.text
        data=response.json()['data'];assert set(receipt['lead_ids'])<={r['id'] for r in data['items']}
        item=client.get('/v1/leads/'+receipt['lead_ids'][0],headers=headers).json()['data']
        assert item['storage_scope']=='synthetic_test' and item['persistence']['committed']
        assert client.get('/v1/leads',params={'country_code':'US'},headers=headers).status_code==403
        assert client.get('/v1/leads').status_code==401
        if source=='osm':assert item['fields']=={} and item['geometry'] is None
    normal=LeadCollectionService(app.database,app.osm_database)
    assert not ({r.id for r in normal.query(LeadQuery(provider=source)).items}&set(receipt['lead_ids']))
    assert not publication['e']['transport'].calls


def test_target_commit_then_worker_interruption_recovers_original_receipt(publication,monkeypatch):
    from verdantrock_leads.worker.runtime import Worker
    from verdantrock_leads.worker.contracts import WorkerError
    worker,store=approved(publication,'overture');original=worker.commit_step
    def interrupt(identity,token,key,checkpoint,count):
        if key=='test-ingress-complete':raise WorkerError('interrupted')
        return original(identity,token,key,checkpoint,count)
    monkeypatch.setattr(worker,'commit_step',interrupt);Worker(worker).run_once()
    run=worker.history()[0];assert run['status']=='queued'
    receipt=store.receipt('overture',run['execution_id']);assert receipt['committed']
    def no_rewrite(*args,**kwargs):raise AssertionError('must use original receipt, never resubmit')
    monkeypatch.setattr(store,'persist',no_rewrite);monkeypatch.setattr(worker,'commit_step',original)
    assert Worker(worker).run_once()
    final=worker.history()[0];assert final['status']=='completed'
    assert worker.compiled_result(final['execution_id'])['persistence']==receipt


def test_failed_commit_never_reports_ingested_or_retries_unknown(publication,monkeypatch):
    from verdantrock_leads.worker.runtime import Worker
    worker,store=approved(publication,'overture')
    def failed(*args,**kwargs):raise OSError('uncertain transport to local target')
    monkeypatch.setattr(store,'persist',failed);Worker(worker).run_once()
    run=worker.history()[0];assert run['status']=='needs_reconciliation'
    result=worker.compiled_result(run['execution_id']);assert result['ingested'] is False and result['persistence'] is None
    assert Worker(worker).run_once() is False
    assert store.views()==[]


def test_test_source_id_collision_cannot_reach_business_evidence(review):
    from verdantrock_leads.api.auth import ApiError
    from verdantrock_leads.enrichment.models import FieldAction
    from sqlalchemy import select
    s,company,website,row,actor,service=review
    row.storage_scope='synthetic_test';row.permitted_destinations=['synthetic_test_review']
    with pytest.raises(ApiError,match='synthetic_business_operation_denied'):service.read()
    assert company.email is None and not s.scalars(select(FieldAction)).all()
