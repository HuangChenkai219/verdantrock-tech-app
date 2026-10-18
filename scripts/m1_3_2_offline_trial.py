"""Offline business smoke: seven retained ACRA records copied, map/HTTP synthetic.

No requests.Session/native S3 is used. All writes target a NEW isolated directory;
never run this against canonical databases as an executor or budget authority.
"""
from datetime import datetime,timedelta,timezone
import hashlib
import json
from pathlib import Path
import secrets
import sqlite3
import sys
from uuid import uuid4

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'src'),str(ROOT/'tests')]


def run():
    from fastapi.testclient import TestClient
    from verdantrock_leads.api import create_app
    from verdantrock_leads.api.contracts import ApiSettings
    from verdantrock_leads.api.auth import DevelopmentIdentity,Principal
    from verdantrock_leads.worker.service import WorkerService
    from verdantrock_leads.lead_collection.contracts import LeadQuery
    from verdantrock_leads.lead_collection.service import LeadCollectionService
    from verdantrock_leads.lead_collection.trial_preparation import database_snapshot
    from verdantrock_leads.multi_source.overture_controlled.metadata import MetadataCampaign,MetadataApproval,execute
    from test_m1_3_2_metadata import permit
    from test_m1_3_1_trial import TrialSender,admission
    from test_m1_3_1_parquet import parquet_bytes
    from test_m1_3_overture import grant
    names=('leads.sqlite3','osm_leads.sqlite3','acra_tasks.sqlite3')
    before={n:database_snapshot(ROOT/'data'/n) for n in names}
    directory=ROOT/'data/test_tmp'/('m1_3_2_real_registry_mock_map_'+str(uuid4()))
    directory.mkdir(parents=True,exist_ok=False)
    for source,name in [('leads.sqlite3','authority.sqlite3'),('leads.sqlite3','isolated_leads.sqlite3'),
                        ('osm_leads.sqlite3','isolated_osm.sqlite3')]:
        with sqlite3.connect((ROOT/'data'/source).as_uri()+'?mode=ro',uri=True) as src,sqlite3.connect(directory/name) as dst:src.backup(dst)
    now=datetime.now(timezone.utc)
    approval=MetadataApproval(authorization_id='m1_3_2_'+str(uuid4()),actor='OFFLINE SYNTHETIC OPERATOR',
        reference='ISOLATED DEMO, NOT REAL AUTHORIZATION',scope_hash=MetadataCampaign.scope_hash(),
        approved_at=now-timedelta(seconds=1),expires_at=now+timedelta(hours=1),
        allow_canonical_audit_writes=True,approve_http_entity_body_metric=True,approve_technical_metadata=True,
        approve_potentially_sensitive_footer=True,synthetic=True)
    campaign=MetadataCampaign.prepare(directory/'authority.sqlite3',approval,daily_limit=1000)
    campaign.checkpoint('prepared',output_directory=str(directory))
    sender=TrialSender(parquet_bytes())
    execute(campaign,sender=sender)
    execute(campaign,technical=permit(campaign),sender=sender)
    receipt=execute(campaign,admission=admission(campaign,sender),sender=sender)
    service=LeadCollectionService(directory/'isolated_leads.sqlite3',directory/'isolated_osm.sqlite3',
        config_dir=ROOT/'config',overture_permission=grant())
    registry=service.query(LeadQuery(country_code='SG',provider='sg_acra',limit=100))
    assert len(registry.items)==7
    worker=WorkerService.create(directory/'unused_worker.sqlite3')
    token=secrets.token_urlsafe(32)
    identity=DevelopmentIdentity(token_sha256=hashlib.sha256(token.encode()).hexdigest(),
        principal=Principal(employee_id='isolated-researcher',role='researcher',countries=['SG']),expires_at=now+timedelta(hours=1))
    settings=ApiSettings(mode='development',isolated_root=directory,database=directory/'isolated_leads.sqlite3',
        osm_database=directory/'isolated_osm.sqlite3',worker_database=worker.path,config_dir=ROOT/'config',overture_map_permission=grant())
    api=create_app(settings,identities=[identity])
    with TestClient(api) as client:
        # Map API scopes country through the trusted principal, not a query key.
        response=client.get('/v1/map/places?provider=overture',headers={'Authorization':'Bearer '+token})
        assert response.status_code==200 and response.json()['data']['items'][0]['synthetic'] is True
    after={n:database_snapshot(ROOT/'data'/n) for n in names}
    assert before==after
    result=dict(execution_id=campaign.parameters()['execution_id'],synthetic=True,actual_external_http_requests=0,
        real_registry_candidates_read_only_copied=len(registry.items),real_map_places_obtained=0,
        mock_http_requests=receipt['requests'],receipt=receipt,m3_map_status=response.status_code,
        real_cross_source_confirmations=0,production_confirmations_added=0,sales_qualifications_added=0,
        formal_databases_unchanged=True,worker_process_started=False,
        note='Map, HTTP, licence and asset are fixtures. Suggestions are not real map evidence.')
    path=ROOT/'data/diagnostics'/('m1_3_2_offline_e2e_'+result['execution_id']+'.json')
    with path.open('x',encoding='utf-8') as f:json.dump(result,f,indent=2)
    return result


if __name__=='__main__':
    try:print(json.dumps(run(),indent=2))
    except Exception:
        print(json.dumps(dict(error_code='offline_trial_failed',actual_external_http_requests=0)));raise SystemExit(2)
