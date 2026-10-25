from datetime import timedelta
import sqlite3
import pytest
from test_d12_reception import publication,environment,receive,packet


def approved(p):
    from verdantrock_leads.worker.received_acra_provider import ReceivedAcraProvider,ReceivedAcraRegistry
    from verdantrock_leads.lead_collection.business_ingress import BusinessIngress
    from verdantrock_leads.management.publication import PublicationService,PublicationDraft
    from verdantrock_leads.management.contracts import ConfigurationWrite,ConfigRef
    from verdantrock_leads.config import load_config
    from verdantrock_leads.multi_source.service import migrate
    source,row=receive(p);root=p['e']['tmp'];database=root/'leads.sqlite3'
    config=load_config('config');config.app.database_url='sqlite:///'+database.as_posix();migrate(config)
    BusinessIngress.initialize(database,source.snapshot_id,received_source=source)
    worker=p['e']['service'];adapter=ReceivedAcraProvider(management=p['m'],database=database,config_dir='config',capture_id=row['id'])
    worker.provider_registry=ReceivedAcraRegistry(adapter);worker.set_source_policy('sg_acra',approved=True,license_version=adapter.permission_version)
    old=next(r for r in p['records'] if r['kind']=='configuration:execution_policy')
    change=p['m'].configuration(p['actors']['admin'],'d12-zero-budget',[ConfigurationWrite(kind='execution_policy',value=dict(old['value'],requests_per_run=0,requests_per_day=0))],old['id'],old['revision'])
    refs=[ConfigRef(id=r['id'],revision=r['revision']) for r in p['records'] if r['id']!=old['id']]+[ConfigRef(id=change['id'],revision=change['revision'])]
    service=PublicationService(p['m'],worker,isolated_root=root)
    draft=PublicationDraft(configurations=refs,authorization_request_id=p['approval']['id'],selection=p['draft'].selection,limits=p['draft'].limits.model_copy(update={'max_requests':0}))
    row=service.draft(p['actors']['researcher'],'d12-draft',draft)
    row=service.validate(p['actors']['researcher'],'d12-validate',row['id'],row['revision'])
    assert row['value']['snapshot']['execution_mode']=='isolated_received_acra_test'
    row=service.decide(p['actors']['admin'],'d12-approve',row['id'],row['revision'],'approve','Independent synthetic reception Worker approval')
    row=service.publish(p['actors']['admin'],'d12-publish',row['id'],row['revision']);service.handoff(p['actors']['admin'],'d12-handoff',row['id'],row['revision'])
    p['e']['now'][0]+=timedelta(seconds=2);assert worker.tick()
    return worker,adapter,service


def test_received_worker_commit_reopen_and_same_version_dedup(publication):
    from verdantrock_leads.worker.runtime import Worker
    from verdantrock_leads.lead_collection.business_ingress import BusinessIngress
    from verdantrock_leads.lead_collection.service import LeadCollectionService
    from verdantrock_leads.lead_collection.contracts import LeadQuery
    p=publication;worker,adapter,_=approved(p);assert Worker(worker).run_once()
    run=worker.history()[0];assert run['status']=='completed',run
    result=worker.compiled_result(run['execution_id']);receipt=result['persistence']
    assert result['synthetic'] and result['storage_scope']=='synthetic_test' and not result['business_ingested']
    assert receipt['committed'] and receipt['counts']['created']==1 and run['receipt']['actual_requests']==0
    assert not p['e']['transport'].calls
    assert BusinessIngress(adapter.database,adapter.source).receipt('sg_acra',run['execution_id'])==receipt
    rows=LeadCollectionService(adapter.database,p['e']['tmp']/'map.sqlite3',config_dir='config').query(LeadQuery(country_code='SG'))
    assert len(rows.items)==1 and rows.items[0].synthetic and rows.items[0].storage_scope=='synthetic_test'
    raw,policy=packet();source,_=receive(p,raw=raw,policy=policy,key='d12-second-observation')
    adapter.source=source
    duplicate=adapter.ingress.__class__(adapter.database,source).persist(adapter.batch(p['e']['spec'].model_copy(update={'limits':p['e']['spec'].limits.model_copy(update={'max_requests':0})})),execution_id='new-batch',plan_id='p',actor='fixture',countries=['SG'])
    assert duplicate['counts']['duplicate']==1 and duplicate['counts']['created']==0
    with sqlite3.connect(adapter.database) as c:assert c.execute('SELECT count(*) FROM acra_observations').fetchone()[0]==1


def test_received_atomic_rollback_and_unknown_lock(publication,monkeypatch):
    from verdantrock_leads.worker.runtime import Worker
    worker,adapter,_=approved(publication);batch=adapter.batch(publication['e']['spec'].model_copy(update={'limits':publication['e']['spec'].limits.model_copy(update={'max_requests':0})}))
    with pytest.raises(RuntimeError):adapter.ingress.persist(batch,execution_id='rolled-back',plan_id='p',actor='fixture',countries=['SG'],failpoint=lambda _:(_ for _ in ()).throw(RuntimeError('interrupt')))
    assert adapter.ingress.receipt('sg_acra','rolled-back') is None
    monkeypatch.setattr(adapter.ingress,'persist',lambda *a,**k:(_ for _ in ()).throw(OSError('uncertain target result')))
    Worker(worker).run_once();run=worker.history()[0]
    assert run['status']=='needs_reconciliation' and not worker.compiled_result(run['execution_id'])['ingested']
    assert Worker(worker).run_once() is False


def test_committed_target_recovers_by_original_receipt_only(publication,monkeypatch):
    from verdantrock_leads.worker.runtime import Worker
    from verdantrock_leads.worker.contracts import WorkerError
    worker,adapter,_=approved(publication);original=worker.commit_step
    def interrupt(identity,token,key,checkpoint,count):
        if key=='received-ingress-complete':raise WorkerError('interrupted')
        return original(identity,token,key,checkpoint,count)
    monkeypatch.setattr(worker,'commit_step',interrupt);Worker(worker).run_once();run=worker.history()[0]
    receipt=adapter.ingress.receipt('sg_acra',run['execution_id']);assert receipt['committed']
    monkeypatch.setattr(worker,'commit_step',original)
    monkeypatch.setattr(adapter.ingress,'persist',lambda *a,**k:pytest.fail('must query original receipt, no new write'))
    Worker(worker).run_once();assert worker.run(run['execution_id'])['status']=='completed'
    assert worker.compiled_result(run['execution_id'])['persistence']==receipt


def test_same_version_conflict_and_new_version_retains_prior_observation(publication):
    from verdantrock_leads.worker.runtime import Worker
    from verdantrock_leads.lead_collection.business_ingress import BusinessIngress
    from test_task5_2_5_batch import payload
    p=publication;worker,adapter,_=approved(p);Worker(worker).run_once()
    spec=p['e']['spec'].model_copy(update={'limits':p['e']['spec'].limits.model_copy(update={'max_requests':0})})
    raw,policy=packet(csv=payload(name='SYNTHETIC CHANGED NAME PTE LTD'))
    source,_=receive(p,raw=raw,policy=policy,key='d12-conflict-version');adapter.source=source
    target=BusinessIngress(adapter.database,source)
    with pytest.raises(ValueError,match='source_version_conflict'):
        target.persist(adapter.batch(spec),execution_id='conflict',plan_id='p',actor='fixture',countries=['SG'])
    assert target.receipt('sg_acra','conflict') is None
    raw,policy=packet(csv=payload(name='SYNTHETIC CHANGED NAME PTE LTD'),version='2026-10-15T00:00:00Z')
    source,_=receive(p,raw=raw,policy=policy,key='d12-new-version');adapter.source=source
    result=BusinessIngress(adapter.database,source).persist(adapter.batch(spec),execution_id='updated',plan_id='p',actor='fixture',countries=['SG'])
    assert result['counts']['new_observations']==1 and result['counts']['created']==0
    with sqlite3.connect(adapter.database) as c:
        assert c.execute('SELECT count(*) FROM acra_observations').fetchone()[0]==2
        assert c.execute("SELECT count(*) FROM acra_candidates WHERE sales_approval!='pending'").fetchone()[0]==0
