"""Create one fresh persistent D18 workspace through the existing D4 manager.

Existing workspaces are never upgraded/reset; no real acquisition or source seal.
"""
from pathlib import Path
from uuid import uuid4
import json,sys

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'src'),str(ROOT/'scripts')]


def prepare():
    from d4_workspaces import create,workspace_path,atomic_json,validate_workspace
    from d18_environment import compose,seed_configuration
    from verdantrock_leads.management.service import ManagementService
    from verdantrock_leads.worker.service import WorkerService
    output=ROOT/'desktop/evidence/d18/workspace.json'
    if output.exists():raise ValueError('d18_workspace_already_prepared_use_existing')
    result=create('D18 自主采集控制 · 隔离离线测试',str(uuid4()),fresh_business=True,fresh_osm=True)
    directory=workspace_path(result['id'])
    marker=json.loads((directory/'d13-manifest.json').read_text(encoding='utf-8'))
    marker['d18_mode']='collection_control_offline'
    atomic_json(directory/'d13-manifest.json',marker)
    management=ManagementService(directory/'management.sqlite3',isolated_root=directory)
    sessions=json.loads((directory/'dev-sessions.json').read_text(encoding='utf-8'))
    actor=management.authenticate(sessions['tokens']['admin'])
    configurations=seed_configuration(management,actor)
    # The existing factory seeds old offline demonstration plans. Retire only
    # these new-workspace runs through original methods; don't replay them.
    worker=WorkerService(directory/'worker.sqlite3')
    for run in worker.history(limit=100):
        if run['status']=='queued':worker.cancel(run['execution_id'])
    for plan in worker.plans(limit=100):worker.set_enabled(plan['plan_id'],False)
    compose(directory)
    for role in ('admin','researcher','readonly','sales'):
        target=directory.parent/(directory.name+'_d18_'+role);target.mkdir()
        config=json.loads((directory/'desktop-connection.json').read_text(encoding='utf-8'))
        config.update(token=sessions['tokens'][role],expires_at=sessions['expires_at'],system_writes=True)
        atomic_json(target/'desktop-connection.json',config)
    validate_workspace(directory)
    evidence=dict(workspace_id=result['id'],directory=str(directory),configuration_ids=configurations,
        development_only=True,synthetic=True,real_network_enabled=False,production_authorized=False,
        standing_operator_authorizations_issued=0,external_requests=0,real_new_leads=0,
        note='New empty isolated lead/OSM stores; old workspaces and approvals unchanged. Grant issuance is a later explicit isolated UI operation.')
    with output.open('x',encoding='utf-8') as stream:json.dump(evidence,stream,ensure_ascii=False,indent=2)
    return evidence


if __name__=='__main__':print(json.dumps(prepare(),ensure_ascii=False))
