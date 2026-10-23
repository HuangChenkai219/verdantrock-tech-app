"""C2/C3 owned development composition. Exact offline adapter, no live issuer.

The reusable backend compiler, authority and Worker remain unchanged.
"""
from datetime import datetime,timedelta,timezone
from pathlib import Path
import csv
import io
import json

ROOT=Path(__file__).resolve().parents[1]
DATASET='d_c0650f23e94c42e7a20921f4c5b75c24'


def offline_wire():
    from verdantrock_leads.b2b_sources.acra.filtered_download import CANDIDATE_COLUMNS
    columns={raw:raw.replace('_',' ').title() for raw in CANDIDATE_COLUMNS.values()}
    meta={'code':0,'data':{'datasetId':DATASET,'createdAt':'2017-06-13T00:00:00Z',
        'name':"ACRA Information on Corporate Entities ('C')",'format':'CSV','lastUpdatedAt':'2026-10-14T09:16:54Z',
        'managedBy':'ACRA','coverageStart':'1970-01-01','coverageEnd':'2026-10-14',
        'columnMetadata':{'order':list(columns),'map':columns,
            'metaMapping':{k:{'name':k,'columnTitle':v,'dataType':1,'index':str(i)} for i,(k,v) in enumerate(columns.items())}}},'errorMsg':''}
    stream=io.StringIO(newline='');writer=csv.writer(stream);writer.writerow(CANDIDATE_COLUMNS.values())
    writer.writerow(['202699999A','SYNTHETIC D14C OFFLINE ONLY','Local Company','Live Company','2026-01-02','23951','Manufacture of ready-mix concrete','',''])
    raw=json.dumps(meta).encode()
    return [(200,raw),(201,b'{"code":0,"data":{"message":"started"}}'),
        (201,b'{"code":0,"data":{"status":"SUCCESS","url":"https://data.gov.sg/test.csv"}}'),(200,raw),(200,stream.getvalue().encode())]


def compose(directory):
    from verdantrock_leads.b2b_sources.acra.batch import BatchStore,load_batch_config
    from verdantrock_leads.b2b_sources.acra.config import load_acra
    from verdantrock_leads.storage import make_engine
    from verdantrock_leads.worker.acra_provider import AcraProvider,OfflineAcraTransport,ProviderRegistry
    from verdantrock_leads.worker.service import WorkerService
    store=BatchStore(directory/'protocol.sqlite3')
    adapter=AcraProvider(store,make_engine('sqlite:///'+(directory/'leads.sqlite3').as_posix()),
        load_acra(ROOT/'config'),load_batch_config(ROOT/'config'),transport=OfflineAcraTransport(offline_wire()*10))
    return WorkerService(directory/'worker.sqlite3',provider_registry=ProviderRegistry(adapter))


def initialize(directory,management,actor):
    from verdantrock_leads.b2b_sources.acra.batch import BatchStore
    from verdantrock_leads.management.contracts import ConfigurationWrite
    store=BatchStore(directory/'protocol.sqlite3');store.initialize()
    store.import_catalog([{'dataset_id':DATASET,'shard':'C','name':"ACRA Information on Corporate Entities ('C')",
        'source_version':'2026-10-14T09:16:54Z'}],source='official_api',synthetic=True)
    store.set_dataset('C',enabled=True,priority=1)
    worker=compose(directory);adapter=worker.provider_registry.adapter
    worker.set_source_policy('sg_acra',approved=True,license_version=adapter.permission_version)
    region='sg_west_tile8';industry='ready_mix_concrete_manufacturer'
    schedule=dict(timezone='Asia/Singapore',local_time='09:00:00',anchor_date=(datetime.now(timezone.utc)+timedelta(days=1)).date().isoformat())
    values=[('country',dict(code='SG',name='Singapore · ISOLATED fixture draft')),
        ('region',dict(country_code='SG',key=region,name='Cached region · not factory location evidence',level='district',bbox=adapter.router.config.regions[region].bbox)),
        ('industry',dict(key=industry,name='Ready mix · ISOLATED fixture draft',priority=1)),
        ('search_rule',dict(country_code='SG',region=region,industry=industry,providers=['sg_acra'])),
        ('provider',dict(country_code='SG',provider='sg_acra',priority=1,purposes=['registry_identity'])),
        ('execution_policy',dict(country_code='SG',region=region,industry=industry,schedule=schedule,daily_runs=1,requests_per_run=6,requests_per_day=10,budget_microusd=0))]
    configs=[management.configuration(actor,'isolated-c3-'+k,[ConfigurationWrite(kind=k,value=v)]) for k,v in values]
    fixture=dict(synthetic=True,real_network_enabled=False,configuration_ids=[r['id'] for r in configs],
        scope=dict(country_code='SG',region=region,industries=[industry],purposes=['registry_identity'],providers=['sg_acra']),
        selection=dict(shard='C',dataset_id=DATASET,side='primary',code='23951'))
    (directory/'control-fixture.json').write_text(json.dumps(fixture,indent=2),encoding='utf-8')
    adapter.engine.dispose()


def waiting_fixtures(service,directory):
    """Owned test checkpoints via existing public Worker methods, never SQL."""
    from verdantrock_leads.worker.contracts import TaskSpec,StandingAuthorization
    now=datetime.now(timezone.utc);runs={}
    for name,steps in [('safe_resume',6),('cancel',7)]:
        spec=TaskSpec(scope=dict(country_code='SG',region='sg_west_tile8',industries=['ready_mix_concrete_manufacturer'],purposes=['registry_identity'],providers=['fixture']),
            provider='fixture',handler='offline_fixture',fixture_steps=steps,limits=dict(max_requests=0),
            schedule=dict(timezone='Asia/Singapore',local_time='09:00:00',anchor_date=(now+timedelta(days=1)).date()))
        plan=service.create_plan(spec,enabled=True)
        grant=service.install_authorization(StandingAuthorization(scope_hash=plan['scope_hash'],authority_id=service.authority_id,
            valid_from=now-timedelta(minutes=5),valid_until=now+timedelta(hours=4),minimum_interval_seconds=1,
            maximum_runs=4,maximum_requests=1,maximum_cost_microusd=0,maximum_requests_per_run=1,maximum_requests_per_day=1,
            license_version='fixture-v1',actor='D14C ISOLATED FIXTURE',reference='Synthetic safe checkpoint fixture; no external authority'))
        service.bind_authorization(plan['plan_id'],grant['authorization_id']);service.trigger(plan['plan_id'],'c3-fixture-'+name)
        claimed=service.claim('c3-offline-setup',lease_seconds=10)
        if not claimed or claimed['plan_id']!=plan['plan_id']:raise RuntimeError('fixture_claim_mismatch')
        service.finish(claimed['execution_id'],claimed['lease_token'],'waiting','waiting');runs[name]=claimed['execution_id']
    (directory/'control-runs.json').write_text(json.dumps(runs),encoding='utf-8')
