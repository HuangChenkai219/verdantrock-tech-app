"""Explicit new-workspace D6 composition. No approval, grant or execution seed.

Configuration natural keys remain M3.1-owned. One allowed-source rule and policy
are shared; per-source publication references narrow their Provider selection.
"""
from datetime import datetime,timedelta,timezone
from pathlib import Path
import json

ROOT=Path(__file__).resolve().parents[1]


def compose(directory):
    from verdantrock_leads.management.service import ManagementService
    from verdantrock_leads.worker.service import WorkerService
    from verdantrock_leads.worker.compiled_provider import OfflineCompiledProvider,OfflineCompiledRegistry
    directory=Path(directory).resolve()
    management=ManagementService(directory/'management.sqlite3',isolated_root=directory)
    ingress=None
    manifest=json.loads((directory/'d13-manifest.json').read_text(encoding='utf-8')) if (directory/'d13-manifest.json').is_file() else {}
    if manifest.get('d7_mode')=='synthetic_test_persistence':
        from verdantrock_leads.lead_collection.test_ingress import TestIngress
        if manifest.get('directory')!=str(directory) or manifest.get('real_network_enabled') is not False:
            raise ValueError('d7_workspace_marker_invalid')
        ingress=TestIngress(directory)
    adapter=OfflineCompiledProvider(management=management,config_dir=ROOT/'config',database=directory/'leads.sqlite3',ingress=ingress)
    return WorkerService(directory/'worker.sqlite3',provider_registry=OfflineCompiledRegistry(adapter))


def seed_configs(directory,management,actor):
    from verdantrock_leads.management.contracts import ConfigurationWrite
    from verdantrock_leads.lead_collection.router import CountrySourceRouter
    directory=Path(directory).resolve()
    target=directory/'d6-control-fixtures.json'
    if target.exists():raise ValueError('d6_fixture_already_initialized')
    if management.path.resolve()!=directory/'management.sqlite3':raise ValueError('d6_management_path_mismatch')
    # Updating a C3-seeded natural key is allowed only after the trusted host
    # explicitly marks this newly-created directory as the D6 workspace.
    def save(kind,value,operation):
        body=ConfigurationWrite(kind=kind,value=value)
        keys={'country':['code'],'region':['country_code','key'],'industry':['key'],
            'keyword':['country_code','industry','language'],'search_rule':['country_code','region','industry'],
            'provider':['provider','country_code','region','industry'],
            'execution_policy':['country_code','region','industry']}[kind]
        found=[]
        for offset in range(0,1000,100):
            page=management.list('configuration:'+kind,limit=100,offset=offset)
            found.extend(r for r in page['items'] if all(r['value'].get(k)==body.value.get(k) for k in keys))
            if len(page['items'])<100:break
        else:raise ValueError('d6_configuration_catalog_limit')
        if len(found)>1:raise ValueError('d6_duplicate_natural_key')
        if not found:return management.configuration(actor,operation,[body])
        existing=found[0]
        if existing['value']==body.value:return existing
        marker=directory/'d13-manifest.json'
        manifest=json.loads(marker.read_text(encoding='utf-8')) if marker.is_file() else {}
        if manifest.get('d6_mode')!='offline_compiled' or manifest.get('directory')!=str(directory):
            raise ValueError('d6_new_workspace_marker_required')
        return management.configuration(actor,operation,[body],existing['id'],existing['revision'])
    router=CountrySourceRouter(ROOT/'config',directory/'leads.sqlite3')
    region='sg_west_tile8';industry='ready_mix_concrete_manufacturer'
    schedule=dict(timezone='Asia/Singapore',local_time='09:00:00',anchor_date=(datetime.now(timezone.utc)+timedelta(days=1)).date().isoformat())
    common=[('country',dict(code='SG',name='Singapore · D6 synthetic draft')),
        ('region',dict(country_code='SG',key=region,name='Cached tile · not facility evidence',level='district',bbox=router.config.regions[region].bbox)),
        ('industry',dict(key=industry,name='Ready mix · D6 synthetic draft',priority=1)),
        ('search_rule',dict(country_code='SG',region=region,industry=industry,providers=['osm','overture'])),
        ('execution_policy',dict(country_code='SG',region=region,industry=industry,schedule=schedule,daily_runs=1,requests_per_run=0,requests_per_day=0,budget_microusd=0)),
        ('keyword',dict(country_code='SG',industry=industry,language='en',terms=['ready mix','concrete'],exclusions=['retailer'])),
        ('keyword',dict(country_code='SG',industry=industry,language='zh-CN',terms=['混凝土'],exclusions=['零售']))]
    shared=[]
    for index,(kind,value) in enumerate(common):
        shared.append(save(kind,value,'d6-config-'+str(index)))
    limits=dict(max_requests=0,max_records=20,max_bytes=2097152,max_cost_usd='0')
    providers=[];sources={}
    for name,priority in [('osm',10),('overture',20)]:
        row=save('provider',dict(country_code='SG',provider=name,priority=priority,purposes=['place_discovery']),'d6-provider-'+name)
        providers.append(row)
        sources[name]=dict(configurations=[dict(id=r['id'],revision=r['revision']) for r in [*shared,row]],limits=limits,
            scope=dict(country_code='SG',region=region,industries=[industry],providers=[name],purposes=['place_discovery']))
    payload=dict(synthetic=True,d6_mode='offline_compiled',real_network_enabled=False,approved=False,published=False,
        grants_installed=False,worker_started=False,sources=sources,
        compile_all=dict(configurations=[dict(id=r['id'],revision=r['revision']) for r in [*shared,*providers]],limits=limits))
    with target.open('x',encoding='utf-8') as output:json.dump(payload,output,ensure_ascii=False,indent=2)
    return payload


def initialize(directory,management,actor):
    return seed_configs(directory,management,actor)
