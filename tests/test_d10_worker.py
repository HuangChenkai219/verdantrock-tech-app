"""Existing approvals/Worker/receipt protocol; exclusively synthetic test storage."""
from datetime import datetime,timedelta,timezone
import pytest
from test_m2_1_provider import environment
from test_m3_2_publication import publication
from test_d10_osm import setup


def approved(p):
    from test_d6_planning import source_request
    from verdantrock_leads.management.compilation import ConfigurationCompiler
    from verdantrock_leads.management.publication import PublicationService,PublicationDraft
    from verdantrock_leads.management.contracts import AuthorizationRequest,ApprovalDecision
    from verdantrock_leads.worker.osm_package_provider import OsmPackageProvider,OsmPackageRegistry
    package,store,_=setup(p['e']['tmp']);worker=p['e']['service'];worker.clock=lambda:datetime.now(timezone.utc)
    adapter=OsmPackageProvider(management=p['m'],database=store.database,config_dir='config')
    worker.provider_registry=OsmPackageRegistry(adapter)
    body=source_request(p,('osm',));body.limits=body.limits.model_copy(update={'max_bytes':1048576,'max_requests':0})
    from verdantrock_leads.management.contracts import ConfigurationWrite,ConfigRef
    policy=next(r for r in p['records'] if r['kind']=='configuration:execution_policy')
    saved=p['m'].configuration(p['actors']['admin'],'d10-zero-policy',[ConfigurationWrite(kind='execution_policy',value=dict(policy['value'],requests_per_run=0,requests_per_day=0))],policy['id'],policy['revision'])
    body.configurations=[ref for ref in body.configurations if str(ref.id)!=policy['id']]+[ConfigRef(id=saved['id'],revision=saved['revision'])]
    compilation=ConfigurationCompiler(p['m'],adapter.router).compile(body,p['actors']['researcher'])
    now=worker.clock()
    req=p['m'].request_authorization(p['actors']['researcher'],'d10-test-request',AuthorizationRequest(scope=compilation['scope'],
        valid_from=now-timedelta(seconds=1),valid_until=now+timedelta(minutes=25),maximum_requests=0,maximum_daily_requests=0,
        maximum_cost_microusd=0,minimum_interval_seconds=86400,source_version='discover_then_lock',license_reference='SYNTHETIC TEST ONLY; no external or real source approval'))
    p['m'].decision(p['actors']['admin'],'d10-test-approve',req['revision'],req['id'],ApprovalDecision(action='approve',reason='Synthetic dedicated storage protocol only'))
    worker.set_source_policy('osm',approved=True,license_version=adapter.permission_version)
    service=PublicationService(p['m'],worker,isolated_root=p['e']['tmp'])
    row=service.draft(p['actors']['researcher'],'d10-test-draft',PublicationDraft(configurations=body.configurations,authorization_request_id=req['id'],limits=body.limits))
    row=service.validate(p['actors']['researcher'],'d10-test-validate',row['id'],row['revision'])
    row=service.decide(p['actors']['admin'],'d10-test-pub-approve',row['id'],row['revision'],'approve','Independent synthetic protocol only')
    row=service.publish(p['actors']['admin'],'d10-test-publish',row['id'],row['revision'])
    service.handoff(p['actors']['admin'],'d10-test-handoff',row['id'],row['revision'])
    run=worker.trigger(row['value']['worker_plan_id'],'d10-test-trigger')
    return worker,store,run


def test_worker_transaction_and_restart_original_receipt(publication):
    from verdantrock_leads.worker.runtime import Worker
    worker,store,run=approved(publication)
    assert Worker(worker).run_once()
    result=worker.compiled_result(run['execution_id'])
    assert result['worker_status']=='completed',worker.run(run['execution_id'])
    assert result['synthetic'] and not result['business_ingested'] and result['persistence']['committed']
    assert result['persistence']['counts']['created']==1
    assert worker.run(run['execution_id'])['receipt']['actual_requests']==0
    assert worker.run(run['execution_id'])['receipt']['synthetic'] is True
    from verdantrock_leads.worker.service import WorkerService
    reopened=WorkerService(worker.path,provider_registry=worker.provider_registry)
    assert reopened.compiled_result(run['execution_id'])['persistence']==result['persistence']
    assert not publication['e']['transport'].calls


def test_unknown_target_result_locks_without_retry(publication,monkeypatch):
    from verdantrock_leads.worker.runtime import Worker
    from verdantrock_leads.lead_collection.osm_ingress import OsmIngress
    worker,store,run=approved(publication)
    monkeypatch.setattr(OsmIngress,'persist',lambda *a,**k:(_ for _ in ()).throw(OSError('unknown commit')))
    Worker(worker).run_once()
    assert worker.run(run['execution_id'])['status']=='needs_reconciliation'
    assert worker.compiled_result(run['execution_id'])['persistence'] is None
    assert Worker(worker).run_once() is False


def test_committed_target_interruption_uses_original_receipt(publication,monkeypatch):
    from verdantrock_leads.worker.runtime import Worker
    from verdantrock_leads.worker.contracts import WorkerError
    from verdantrock_leads.lead_collection.osm_ingress import OsmIngress
    worker,store,run=approved(publication);original=worker.commit_step
    def interrupt(identity,token,key,checkpoint,count):
        if key=='osm-package-ingress-complete':raise WorkerError('interrupted')
        return original(identity,token,key,checkpoint,count)
    monkeypatch.setattr(worker,'commit_step',interrupt);Worker(worker).run_once()
    receipt=store.receipt('osm',run['execution_id']);assert receipt['committed']
    monkeypatch.setattr(OsmIngress,'persist',lambda *a,**k:pytest.fail('never replay committed target'))
    monkeypatch.setattr(worker,'commit_step',original);Worker(worker).run_once()
    assert worker.run(run['execution_id'])['status']=='completed'
    assert worker.compiled_result(run['execution_id'])['persistence']==receipt
