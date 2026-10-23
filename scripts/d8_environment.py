"""Host-only retained real ACRA composition. No HTTP transport or source issuer."""
from pathlib import Path
import json

ROOT=Path(__file__).resolve().parents[1]


def compose(directory):
    from verdantrock_leads.management.service import ManagementService
    from verdantrock_leads.worker.service import WorkerService
    from verdantrock_leads.worker.retained_provider import RetainedAcraProvider,RetainedRegistry
    directory=Path(directory).resolve()
    marker=json.loads((directory/'d13-manifest.json').read_text())
    if marker.get('d8_mode')!='retained_acra_replay' or marker.get('directory')!=str(directory) or marker.get('real_network_enabled') is not False:
        raise ValueError('d8_workspace_marker_required')
    management=ManagementService(directory/'management.sqlite3',isolated_root=directory)
    adapter=RetainedAcraProvider(management=management,database=directory/'leads.sqlite3',config_dir=ROOT/'config')
    return WorkerService(directory/'worker.sqlite3',provider_registry=RetainedRegistry(adapter))


def seed_configs(directory,management,actor):
    from verdantrock_leads.management.contracts import ConfigurationWrite
    directory=Path(directory);fixture=json.loads((directory/'control-fixture.json').read_text())
    refs=[]
    for identity in fixture['configuration_ids']:
        row=management.get(identity)
        if row['kind']=='configuration:execution_policy':
            value=dict(row['value'],requests_per_run=0,requests_per_day=0,budget_microusd=0)
            row=management.configuration(actor,'d8-offline-policy',[ConfigurationWrite(kind='execution_policy',value=value)],row['id'],row['revision'])
        refs.append(dict(id=row['id'],revision=row['revision']))
    payload=dict(synthetic=False,new_collection=False,approved=False,published=False,real_network_enabled=False,
        sources={'sg_acra':dict(scope=fixture['scope'],selection=fixture['selection'],configurations=refs,
            limits=dict(max_requests=0,max_records=20,max_bytes=2097152,max_cost_usd='0'))})
    with (directory/'d8-control-fixtures.json').open('x',encoding='utf-8') as f:json.dump(payload,f,indent=2)
    return payload
