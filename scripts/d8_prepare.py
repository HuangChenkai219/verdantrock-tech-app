"""Create a NEW empty isolated canonical store, then pin original retained evidence.

Does not approve/publish/trigger a plan or issue source RightsGrant.
"""
from pathlib import Path
import json,sqlite3,sys
from uuid import uuid4

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'src'),str(ROOT/'scripts')]


def prepare(*,stage='D8'):
    from d4_workspaces import create,workspace_path,atomic_json,validate_workspace
    from d8_environment import compose,seed_configs
    from verdantrock_leads.lead_collection.retained_acra import freeze_snapshot,RetainedAcraSnapshot
    from verdantrock_leads.lead_collection.business_ingress import BusinessIngress
    from verdantrock_leads.management.service import ManagementService
    if stage not in {'D8','D9'}:raise ValueError('fixed_stage_required')
    out=ROOT/('desktop/evidence/'+stage.lower()+'/workspace.json')
    if out.exists():raise ValueError('d8_workspace_already_prepared')
    result=create(stage+' retained real ACRA · ISOLATED',str(uuid4()),fresh_business=True)
    directory=workspace_path(result['id'])
    with sqlite3.connect(directory/'leads.sqlite3') as c:
        counts={t:c.execute('SELECT count(*) FROM '+t).fetchone()[0] for t in ('acra_candidates','acra_observations','companies')}
    if any(counts.values()):raise ValueError('new_empty_business_store_required')
    snapshot=freeze_snapshot(ROOT/'data/leads.sqlite3',directory)
    BusinessIngress.initialize(directory/'leads.sqlite3',snapshot)
    manifest=json.loads((directory/'d13-manifest.json').read_text());manifest.update(d8_mode='retained_acra_replay')
    atomic_json(directory/'d13-manifest.json',manifest)
    sessions=json.loads((directory/'dev-sessions.json').read_text())
    management=ManagementService(directory/'management.sqlite3',isolated_root=directory)
    seed_configs(directory,management,management.authenticate(sessions['tokens']['admin']))
    worker=compose(directory)
    worker.set_source_policy('sg_acra',approved=True,license_version=worker.provider_registry.adapter.permission_version)
    for role in ('researcher','admin','admin2','readonly','sales'):
        target=directory.parent/(directory.name+'_'+stage.lower()+'_'+role);target.mkdir()
        config=json.loads((directory/'desktop-connection.json').read_text());config.update(token=sessions['tokens'][role],expires_at=sessions['expires_at'])
        atomic_json(target/'desktop-connection.json',config)
    validate_workspace(directory)
    evidence=dict(workspace_id=result['id'],directory=str(directory),initial_canonical_counts=counts,
        source=RetainedAcraSnapshot(directory,config_dir=ROOT/'config').summary(),storage_scope='isolated_business',
        new_collection=False,real_network_enabled=False,production_authorized=False)
    with out.open('x',encoding='utf-8') as f:json.dump(evidence,f,indent=2)
    return evidence


if __name__=='__main__':print(json.dumps(prepare()))
