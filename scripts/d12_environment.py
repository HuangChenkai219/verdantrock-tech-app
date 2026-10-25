"""Fixed D12 sealed synthetic workspace composition; never a network factory."""
from pathlib import Path
import json

ROOT=Path(__file__).resolve().parents[1]


def compose(directory):
    from verdantrock_leads.management.service import ManagementService
    from verdantrock_leads.worker.service import WorkerService
    from verdantrock_leads.worker.received_acra_provider import ReceivedAcraProvider,ReceivedAcraRegistry
    directory=Path(directory).resolve();marker=json.loads((directory/'d13-manifest.json').read_text())
    if marker.get('d12_mode')!='received_acra_synthetic_test' or marker.get('directory')!=str(directory) or marker.get('real_network_enabled') is not False:
        raise ValueError('d12_fixed_test_workspace_required')
    management=ManagementService(directory/'management.sqlite3',isolated_root=directory)
    identity=json.loads((directory/'d12-reception.json').read_text())['capture_id']
    adapter=ReceivedAcraProvider(management=management,database=directory/'leads.sqlite3',config_dir=ROOT/'config',capture_id=identity)
    if adapter.source.synthetic is not True:raise ValueError('d12_fixture_origin_required')
    return WorkerService(directory/'worker.sqlite3',provider_registry=ReceivedAcraRegistry(adapter))


def seed_configs(directory,management,actor):
    from verdantrock_leads.management.contracts import ConfigurationWrite
    directory=Path(directory);fixture=json.loads((directory/'control-fixture.json').read_text())
    refs=[]
    for identity in fixture['configuration_ids']:
        row=management.get(identity)
        if row['kind']=='configuration:execution_policy':
            row=management.configuration(actor,'d12-local-only-policy',[ConfigurationWrite(kind='execution_policy',value=dict(row['value'],requests_per_run=0,requests_per_day=0,budget_microusd=0))],row['id'],row['revision'])
        refs.append(dict(id=row['id'],revision=row['revision']))
    payload=dict(synthetic=True,storage_scope='synthetic_test',new_collection=False,approved=False,published=False,real_network_enabled=False,
        sources={'sg_acra':dict(scope=fixture['scope'],selection=fixture['selection'],configurations=refs,
            limits=dict(max_requests=0,max_records=10,max_bytes=2097152,max_cost_usd='0'))})
    with (directory/'d12-control-fixtures.json').open('x',encoding='utf-8') as f:json.dump(payload,f,indent=2)
    return payload
