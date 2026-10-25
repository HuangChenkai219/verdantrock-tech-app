"""One new empty D12 test workspace; no source approval or external requests."""
from pathlib import Path
from hashlib import sha256
from datetime import datetime,timezone,timedelta
from uuid import uuid4
import json,sys
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'src'),str(ROOT/'scripts')]


def prepare():
    from d4_workspaces import create,workspace_path,atomic_json,validate_workspace
    from d12_environment import compose,seed_configs
    from verdantrock_leads.management.service import ManagementService
    from verdantrock_leads.lead_collection.acra_reception import receive_capture,AcraReception,META,BASE
    from verdantrock_leads.lead_collection.business_ingress import BusinessIngress
    from verdantrock_leads.lead_collection.contracts import fingerprint
    from verdantrock_leads.b2b_sources.acra.filtered_transport import download_body
    out=ROOT/'desktop/evidence/d12/workspace.json'
    if out.exists():raise ValueError('d12_workspace_already_prepared')
    fixture=ROOT/'src/verdantrock_leads/lead_collection/offline_fixtures/acra_reception.json'
    raw=fixture.read_bytes()
    if sha256(raw).hexdigest()!='49165bb75c1e5407537020b29cd3b6faf7039e82ca4cc61548a4e205b2971ef5':raise ValueError('fixture_changed')
    value=json.loads(raw)
    if value['synthetic'] is not True:raise ValueError('synthetic_fixture_required')
    responses=[r.encode('utf-8') for r in value['responses']]
    result=create('D12 ACRA reception · SYNTHETIC TEST ONLY',str(uuid4()),fresh_business=True)
    directory=workspace_path(result['id']);marker=json.loads((directory/'d13-manifest.json').read_text())
    marker.update(d12_mode='received_acra_synthetic_test');atomic_json(directory/'d13-manifest.json',marker)
    sessions=json.loads((directory/'dev-sessions.json').read_text());m=ManagementService(directory/'management.sqlite3',isolated_root=directory)
    actor=m.authenticate(sessions['tokens']['admin']);now=datetime.now(timezone.utc)
    urls=['https://data.gov.sg/open-data-licence',META,BASE+'/initiate-download',BASE+'/poll-download',META,'https://data.gov.sg/test.csv']
    policy=dict(request_id=str(uuid4()),synthetic=True,captured_at=now,expires_at=now+timedelta(hours=1),
        owner_reference='D12 explicit isolated synthetic acceptance, NOT an external request approval',protocol_review='synthetic_fixture',
        receipts=[dict(method='GET',url_sha256=sha256(u.encode()).hexdigest(),body_hash=fingerprint(download_body()) if n in (2,3) else None,
            http_status=status,sha256=sha256(b).hexdigest(),response_bytes=len(b),complete=True)
            for n,(u,status,b) in enumerate(zip(urls,(200,200,201,201,200,200),responses))])
    seal=receive_capture(m,actor,'d12-fixed-fixture-seal',responses=responses,policy=policy,config_dir=ROOT/'config')
    source=AcraReception(m,seal['id'],config_dir=ROOT/'config')
    BusinessIngress.initialize(directory/'leads.sqlite3',source.snapshot_id,received_source=source)
    atomic_json(directory/'d12-reception.json',dict(capture_id=seal['id'],synthetic=True))
    seed_configs(directory,m,actor);worker=compose(directory)
    worker.set_source_policy('sg_acra',approved=True,license_version=worker.provider_registry.adapter.permission_version)
    for role in ('admin','admin2','researcher','readonly','sales'):
        target=directory.parent/(directory.name+'_d12_'+role);target.mkdir()
        config=json.loads((directory/'desktop-connection.json').read_text());config.update(token=sessions['tokens'][role],expires_at=sessions['expires_at'])
        atomic_json(target/'desktop-connection.json',config)
    validate_workspace(directory)
    evidence=dict(workspace_id=result['id'],directory=str(directory),source=source.summary(),synthetic=True,real_network_enabled=False,production_authorized=False)
    with out.open('x',encoding='utf-8') as f:json.dump(evidence,f,indent=2)
    return evidence


if __name__=='__main__':print(json.dumps(prepare()))
