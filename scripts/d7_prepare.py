"""Provision one NEW test-only workspace. Never migrate an existing workspace."""
from datetime import datetime,timedelta,timezone
from pathlib import Path
import json,sys
from uuid import uuid4

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'src'),str(ROOT/'scripts')]


def prepare(*,evidence_name='workspace.json'):
    from d4_workspaces import create,workspace_path,atomic_json,validate_workspace
    from d6_environment import initialize,compose
    from verdantrock_leads.b2b_sources.models import RightsGrant
    from verdantrock_leads.lead_collection.test_ingress import TestIngress
    from verdantrock_leads.management.service import ManagementService
    if evidence_name not in {'workspace.json','workspace-r2.json'}:raise ValueError('fixed_evidence_name_required')
    out=ROOT/'desktop/evidence/d7'/evidence_name
    if out.exists():raise ValueError('d7_evidence_already_exists')
    result=create('D7 test persistence · NO BUSINESS DATA',str(uuid4()))
    directory=workspace_path(result['id']);manifest=json.loads((directory/'d13-manifest.json').read_text())
    manifest.update(d6_mode='offline_compiled');atomic_json(directory/'d13-manifest.json',manifest)
    sessions=json.loads((directory/'dev-sessions.json').read_text())
    management=ManagementService(directory/'management.sqlite3',isolated_root=directory)
    initialize(directory,management,management.authenticate(sessions['tokens']['admin']))
    now=datetime.now(timezone.utc);grants={}
    for source in ('osm','overture'):
        grants[source]=RightsGrant(provider_id=source,product_id='synthetic-source-review',
            dataset_id='d6-synthetic-osm-v1' if source=='osm' else '2026-09-23.1',
            contract_reference='D7 original synthetic fixture test storage only; NOT actual provider licence or production authorization',
            license_url='https://synthetic.invalid/test-license',countries=['SG'],identity_kinds=['place'],
            fields=['company_name','address','industry_category'],commercial_internal='permitted',retention='permitted',
            crm_storage='denied',csv_export='denied',b2b_prospecting='denied',reviewer='D7 isolated test fixture owner',
            reviewed_at=now-timedelta(seconds=1),expires_at=now+timedelta(days=1))
    TestIngress.initialize(directory,grants,geometry_storage=True)
    manifest.update(d7_mode='synthetic_test_persistence');atomic_json(directory/'d13-manifest.json',manifest)
    settings=json.loads((directory/'settings.json').read_text());settings['test_ingress']=True
    atomic_json(directory/'settings.json',settings)
    worker=compose(directory)
    for source in ('osm','overture'):worker.set_source_policy(source,approved=True,license_version=worker.provider_registry.adapter.permission_version)
    for role in ('researcher','admin','admin2','readonly','sales'):
        target=directory.parent/(directory.name+'_d7_'+role);target.mkdir()
        config=json.loads((directory/'desktop-connection.json').read_text());config.update(token=sessions['tokens'][role],expires_at=sessions['expires_at'])
        atomic_json(target/'desktop-connection.json',config)
    validate_workspace(directory)
    evidence=dict(workspace_id=result['id'],directory=str(directory),storage_scope='synthetic_test',
        real_network_enabled=False,production_authorized=False,test_grants_expire_at=min(g.expires_at for g in grants.values()).isoformat())
    with out.open('x',encoding='utf-8') as f:json.dump(evidence,f,indent=2)
    return evidence


if __name__=='__main__':print(json.dumps(prepare(evidence_name='workspace-r2.json' if '--r2' in sys.argv else 'workspace.json')))
