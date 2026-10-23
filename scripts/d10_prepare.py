"""One new persistent workspace. No source grant, approval, request or collection."""
from pathlib import Path
import json,sys
from uuid import uuid4
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'src'),str(ROOT/'scripts')]


def prepare():
    from d4_workspaces import create,workspace_path,atomic_json,validate_workspace
    from d10_environment import seed_configs,compose
    from verdantrock_leads.management.service import ManagementService
    from verdantrock_leads.lead_collection.osm_package import trial_proposal
    out=ROOT/'desktop/evidence/d10/workspace.json'
    if out.exists():raise ValueError('d10_workspace_already_prepared')
    created=create('D10 Singapore OSM · awaiting independent approval',str(uuid4()),fresh_osm=True)
    directory=workspace_path(created['id']);marker=json.loads((directory/'d13-manifest.json').read_text())
    marker.update(d10_mode='approved_osm_package');atomic_json(directory/'d13-manifest.json',marker)
    m=ManagementService(directory/'management.sqlite3',isolated_root=directory)
    sessions=json.loads((directory/'dev-sessions.json').read_text())
    seed_configs(directory,m,m.authenticate(sessions['tokens']['admin']));compose(directory)
    for role in ('admin','readonly','sales','researcher'):
        target=directory.parent/(directory.name+'_d10_'+role);target.mkdir()
        config=json.loads((directory/'desktop-connection.json').read_text());config.update(token=sessions['tokens'][role],expires_at=sessions['expires_at'])
        atomic_json(target/'desktop-connection.json',config)
    validate_workspace(directory)
    proposal=trial_proposal(ROOT/'config')
    with (ROOT/'desktop/evidence/d10/request-proposal.json').open('x',encoding='utf-8') as f:json.dump(proposal,f,ensure_ascii=False,indent=2)
    value=dict(workspace_id=created['id'],directory=str(directory),status=proposal['status'],real_requests=0,source_grants_issued=False,production_authorized=False)
    with out.open('x',encoding='utf-8') as f:json.dump(value,f,indent=2)
    return value

if __name__=='__main__':print(json.dumps(prepare()))
