"""Retained REAL source through actual publication/Worker/canonical API path."""
from datetime import timedelta
import pytest
from test_m2_1_provider import environment
from test_m3_2_publication import publication
from test_d8_retained import prepared


def approved(p):
    from verdantrock_leads.worker.retained_provider import RetainedAcraProvider,RetainedRegistry
    from verdantrock_leads.management.publication import PublicationService,PublicationDraft
    from verdantrock_leads.management.contracts import ConfigurationWrite,ConfigRef
    source,store=prepared(p['e']['tmp'])
    worker=p['e']['service'];adapter=RetainedAcraProvider(management=p['m'],database=store.database,config_dir='config')
    worker.provider_registry=RetainedRegistry(adapter)
    worker.set_source_policy('sg_acra',approved=True,license_version=adapter.permission_version)
    old=next(r for r in p['records'] if r['kind']=='configuration:execution_policy')
    changed=p['m'].configuration(p['actors']['admin'],'zero-budget',[ConfigurationWrite(kind='execution_policy',value=dict(old['value'],requests_per_run=0,requests_per_day=0))],old['id'],old['revision'])
    refs=[ConfigRef(id=r['id'],revision=r['revision']) for r in p['records'] if r['id']!=old['id']]+[ConfigRef(id=changed['id'],revision=changed['revision'])]
    service=PublicationService(p['m'],worker,isolated_root=p['e']['tmp'])
    draft=PublicationDraft(configurations=refs,authorization_request_id=p['approval']['id'],selection=p['draft'].selection,limits=p['draft'].limits.model_copy(update={'max_requests':0}))
    row=service.draft(p['actors']['researcher'],'d8-draft',draft)
    row=service.validate(p['actors']['researcher'],'d8-validate',row['id'],row['revision'])
    row=service.decide(p['actors']['admin'],'d8-approve',row['id'],row['revision'],'approve','Independent retained-source isolated replay')
    row=service.publish(p['actors']['admin'],'d8-publish',row['id'],row['revision'])
    assert row['value']['snapshot']['execution_mode']=='isolated_retained_acra_replay'
    service.handoff(p['actors']['admin'],'d8-handoff',row['id'],row['revision'])
    p['e']['now'][0]+=timedelta(seconds=2);assert worker.tick()
    return worker,adapter.ingress,service


def test_publication_worker_real_candidate_and_http_read(publication):
    from verdantrock_leads.worker.runtime import Worker
    from verdantrock_leads.api.app import create_app
    from verdantrock_leads.api.contracts import ApiSettings
    from fastapi.testclient import TestClient
    p=publication;worker,store,service=approved(p)
    assert Worker(worker).run_once();run=worker.history()[0]
    assert run['status']=='completed',run
    result=worker.compiled_result(run['execution_id'])
    assert result['business_ingested'] and result['persistence']['counts']['created']==2
    assert result['synthetic'] is False and run['receipt']['actual_requests']==0
    settings=ApiSettings(mode='development',isolated_root=p['e']['tmp'],database=store.database,osm_database=p['e']['tmp']/'map.sqlite3',worker_database=worker.path)
    with TestClient(create_app(settings,management=p['m'],publication=service),raise_server_exceptions=False) as c:
        headers={'Authorization':'Bearer '+p['tokens']['researcher']}
        response=c.get('/v1/leads',headers=headers);assert response.status_code==200,response.text
        rows=response.json()['data']['items'];assert len(rows)==2
        assert all(r['storage_scope']=='isolated_business' and not r['synthetic'] for r in rows)
        assert all(set(r['fields'])=={'company_name'} for r in rows)
        detail=c.get('/v1/leads/'+rows[0]['id'],headers=headers).json()['data']
        assert detail['persistence']['committed'] and detail['geometry'] is None
        assert c.get('/v1/experience/retained-source',headers=headers).json()['data']['records']==7
        assert c.get('/v1/experience/retained-source').status_code==401
        assert c.get('/v1/leads',params={'country_code':'US'},headers=headers).status_code==403
    assert not p['e']['transport'].calls


def test_target_commit_interrupted_recovers_original_without_rewrite(publication,monkeypatch):
    from verdantrock_leads.worker.runtime import Worker
    from verdantrock_leads.worker.contracts import WorkerError
    worker,store,_=approved(publication);original=worker.commit_step
    def interrupt(identity,token,key,checkpoint,count):
        if key=='retained-ingress-complete':raise WorkerError('interrupted')
        return original(identity,token,key,checkpoint,count)
    monkeypatch.setattr(worker,'commit_step',interrupt);Worker(worker).run_once()
    run=worker.history()[0];assert run['status']=='queued'
    receipt=store.receipt('sg_acra',run['execution_id']);assert receipt['committed']
    monkeypatch.setattr(store,'persist',lambda *a,**k:pytest.fail('must never rewrite committed target'))
    monkeypatch.setattr(worker,'commit_step',original);Worker(worker).run_once()
    assert worker.history()[0]['status']=='completed'
    assert worker.compiled_result(run['execution_id'])['persistence']==receipt


def test_uncertain_write_locks_without_blind_retry(publication,monkeypatch):
    from verdantrock_leads.worker.runtime import Worker
    worker,store,_=approved(publication)
    def failed(*a,**k):raise OSError('unknown target result')
    monkeypatch.setattr(store,'persist',failed);Worker(worker).run_once()
    run=worker.history()[0];assert run['status']=='needs_reconciliation'
    assert worker.compiled_result(run['execution_id'])['ingested'] is False
    assert Worker(worker).run_once() is False


def test_retained_registry_does_not_relabel_fixture_receipts_as_real(publication):
    from verdantrock_leads.worker.runtime import Worker
    worker,_,_=approved(publication)
    spec=publication['e']['spec'].model_copy(update={'handler':'offline_fixture','provider':'fixture','acra_selection':None})
    spec.scope=spec.scope.model_copy(update={'providers':['fixture']})
    plan=worker.create_plan(spec,enabled=True)
    run=worker.trigger(plan['plan_id'],'d8-fixture-not-real')
    Worker(worker).run_once();Worker(worker).run_once()
    assert worker.run(run['execution_id'])['receipt']['synthetic'] is True
