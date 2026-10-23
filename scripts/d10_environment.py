"""Fixed isolated host composition. Missing approved input stays non-executable."""
from pathlib import Path
import json
ROOT=Path(__file__).resolve().parents[1]


def compose(directory):
    from verdantrock_leads.management.service import ManagementService
    from verdantrock_leads.worker.service import WorkerService
    from verdantrock_leads.worker.osm_package_provider import OsmPackageProvider,OsmPackageRegistry
    directory=Path(directory).resolve()
    marker=json.loads((directory/'d13-manifest.json').read_text())
    if marker.get('d10_mode')!='approved_osm_package' or marker.get('directory')!=str(directory) or marker.get('real_network_enabled') is not False:
        raise ValueError('d10_workspace_marker_required')
    management=ManagementService(directory/'management.sqlite3',isolated_root=directory)
    adapter=OsmPackageProvider(management=management,database=directory/'osm_leads.sqlite3',config_dir=ROOT/'config')
    return WorkerService(directory/'worker.sqlite3',provider_registry=OsmPackageRegistry(adapter))


def seed_configs(directory,management,actor):
    from verdantrock_leads.management.contracts import ConfigurationWrite
    directory=Path(directory);fixture=json.loads((directory/'control-fixture.json').read_text());refs=[]
    for identity in fixture['configuration_ids']:
        row=management.get(identity);kind=row['kind'].removeprefix('configuration:')
        if kind=='provider':continue
        value=row['value']
        if kind=='execution_policy':value=dict(value,requests_per_run=0,requests_per_day=0,budget_microusd=0)
        if kind=='search_rule':value=dict(value,providers=['osm'])
        if value!=row['value']:row=management.configuration(actor,'d10-config-'+kind,[ConfigurationWrite(kind=kind,value=value)],row['id'],row['revision'])
        refs.append(dict(id=row['id'],revision=row['revision']))
    for kind,value in [('provider',dict(country_code='SG',provider='osm',priority=10,purposes=['place_discovery'])),
        ('keyword',dict(country_code='SG',industry=fixture['scope']['industries'][0],language='en',terms=['concrete','cement','building_materials'],exclusions=[]))]:
        row=management.configuration(actor,'d10-config-'+kind,[ConfigurationWrite(kind=kind,value=value)])
        refs.append(dict(id=row['id'],revision=row['revision']))
    payload=dict(configurations=refs,limits=dict(max_requests=0,max_records=20,max_bytes=1048576,max_cost_usd='0'),
        scope=dict(fixture['scope'],providers=['osm'],purposes=['place_discovery']),status='READY_PENDING_EXTERNAL_APPROVAL',approved=False,published=False)
    with (directory/'d10-configurations.json').open('x',encoding='utf-8') as f:json.dump(payload,f,indent=2)
    return payload
