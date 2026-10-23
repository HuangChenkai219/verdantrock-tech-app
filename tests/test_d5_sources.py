"""D5 reads use synthetic isolated stores; no provider or global ledger output."""
import hashlib
import json
import sqlite3
from uuid import uuid4

import pytest
from test_m1_application import stores
from test_m3_api import api, headers


@pytest.fixture(autouse=True)
def no_provider_http(monkeypatch):
    import requests
    def deny(*args,**kwargs):raise AssertionError('D5 must never issue provider HTTP')
    monkeypatch.setattr(requests.Session,'send',deny)


def seed(api):
    path=api['settings'].database
    ids=[str(uuid4()) for _ in range(3)]
    with sqlite3.connect(path) as con:
        con.execute('CREATE TABLE IF NOT EXISTS provider_runs (id TEXT PRIMARY KEY,provider TEXT,started_at TEXT,ended_at TEXT,status TEXT,parameters_json TEXT,statistics_json TEXT,error_code TEXT)')
        con.execute('CREATE TABLE IF NOT EXISTS provider_usage (id INTEGER PRIMARY KEY,provider TEXT,run_id TEXT,created_at TEXT,operation TEXT,sku TEXT,cost_microusd INTEGER,status TEXT)')
        for index,(country,error) in enumerate([('SG','network_timeout'),('MY','SECRET_MESSAGE'),(None,'SECRET_MESSAGE')]):
            params={'country_code':country,'url':'https://secret.invalid/?token=DO_NOT_LEAK'}
            con.execute('INSERT INTO provider_runs VALUES(?,?,?,?,?,?,?,?)',(ids[index],'google_places','2026-10-10T01:00:00+00:00',None,'stopped',json.dumps(params),json.dumps({'requests':1,'source_version':'live','secret':'DO_NOT_LEAK'}),error))
            con.execute('INSERT INTO provider_usage(id,provider,run_id,created_at,operation,sku,cost_microusd,status) VALUES(?,?,?,?,?,?,?,?)',(index+1,'google_places',ids[index],'2026-10-10T01:00:00+00:00','search','text_search_ids',0,'network_error'))
    return ids


def test_runs_scope_pagination_permissions_and_redaction(api):
    identities=seed(api);c=api['client'];url='/v1/experience/source-runs?country_code=SG&provider=google_places'
    result=c.get(url,headers=headers(api,'researcher'))
    assert result.status_code==200
    page=result.json()['data'];assert [r['run_id'] for r in page['items']]==identities[:1]
    assert page['total'] is None and page['partial'] is True
    assert page['items'][0]['error_code']=='network_timeout'
    assert 'DO_NOT_LEAK' not in result.text and 'parameters' not in result.text and 'statistics' not in result.text
    assert c.get(url,headers=headers(api,'readonly')).status_code==403
    assert c.get(url.replace('SG','MY'),headers=headers(api)).status_code==403
    assert c.get(url+'&offset=1',headers=headers(api)).json()['data']['items']==[]
    assert c.get(url.replace('google_places','evil'),headers=headers(api)).status_code==422
    assert c.get(url+'&limit=101',headers=headers(api)).status_code==422
    assert c.get(url+'&path=data/leads.sqlite3',headers=headers(api)).status_code==422


def test_usage_only_scoped_attempts_and_no_writes(api):
    ids=seed(api);path=api['settings'].database;before=hashlib.sha256(path.read_bytes()).hexdigest()
    c=api['client'];url='/v1/experience/source-usage?country_code=SG&provider=google_places'
    result=c.get(url,headers=headers(api));assert result.status_code==200
    page=result.json()['data'];assert [r['run_id'] for r in page['items']]==ids[:1]
    assert page['authority']=='country_scoped_provider_usage' and page['official_quota_remaining'] is None
    assert page['items'][0]['cost_microusd']==0 and page['total'] is None
    assert c.get(url,headers=headers(api,'researcher')).status_code==403
    assert hashlib.sha256(path.read_bytes()).hexdigest()==before


def test_missing_ledger_stays_unknown_and_metadata_is_configuration(api):
    with sqlite3.connect(api['settings'].database) as con:con.execute('DROP TABLE provider_usage')
    c=api['client'];url='/v1/experience/source-usage?country_code=SG&provider=osm'
    page=c.get(url,headers=headers(api)).json()['data']
    assert page['items']==[] and page['blocked_reason']=='ledger_unavailable' and page['total'] is None
    providers=c.get('/v1/experience/providers?country_code=SG',headers=headers(api)).json()['data']
    google=next(r for r in providers['items'] if r['provider']=='google_places')
    assert google['metadata']['storage_policy']=='place_ids_only_no_crm_content'
    assert google['metadata']['configured_scope_applicable'] is False
    assert google['metadata']['implemented_capabilities']==['connection_test','details','search']
    assert google['capabilities']==[]
    osm=next(r for r in providers['items'] if r['provider']=='osm')
    # A configured SG offline route is distinct from the legacy MY source scope.
    assert osm['metadata']['configured_scope_applicable'] is False
    assert osm['metadata']['runtime_scope_available'] is True
    assert osm['enabled_in_routing'] is True
    assert 'source_scope_not_enabled' in osm['blocked_reasons']
    assert 'runtime_route_unavailable' not in osm['blocked_reasons']
    assert google['metadata']['health']=='not_checked' and google['quota'] is None
    text=json.dumps(providers)
    assert 'api_key_env' not in text and 'GOOGLE_MAPS_API_KEY' not in text and 'place_id_count' not in text


def test_unscoped_usage_is_never_reported_as_zero(api):
    seed(api)
    with sqlite3.connect(api['settings'].database) as con:con.execute('UPDATE provider_runs SET parameters_json=?',(json.dumps({'country_code':None}),))
    result=api['client'].get('/v1/experience/source-usage?country_code=SG&provider=google_places',headers=headers(api)).json()['data']
    assert result['items']==[] and result['blocked_reason']=='country_scope_unproven' and result['total'] is None


def test_protocol_fixed_path_schema_and_provider_identity(api):
    path=api['settings'].isolated_root/'protocol.sqlite3';run=str(uuid4())
    with sqlite3.connect(path) as con:
        con.executescript('CREATE TABLE alembic_version(version_num TEXT); CREATE TABLE datasets(dataset_id TEXT,shard TEXT,name TEXT); CREATE TABLE jobs(id TEXT,dataset_id TEXT,initiated_at TEXT,last_success_at TEXT,last_attempt_at TEXT,status TEXT,statistics_json TEXT,error_code TEXT,resolved_version TEXT);')
        con.execute('INSERT INTO alembic_version VALUES(?)',('acra_batch0002',))
        dataset='d_'+'a'*32
        con.execute('INSERT INTO datasets VALUES(?,?,?)',(dataset,'A',"ACRA Information on Corporate Entities ('A')"))
        con.execute('INSERT INTO jobs VALUES(?,?,?,?,?,?,?,?,?)',(run,dataset,'2026-10-10T01:00:00+00:00',None,None,'failed','{"requests":1,"secret":"DO_NOT_LEAK"}','SECRET_MESSAGE','2026-09-23.0'))
    before=hashlib.sha256(path.read_bytes()).hexdigest()
    response=api['client'].get('/v1/experience/source-runs?country_code=SG&provider=sg_acra',headers=headers(api))
    assert response.status_code==200
    assert response.json()['data']['items'][0]['run_id']==run
    assert response.json()['data']['items'][0]['error_code']=='unknown'
    assert 'DO_NOT_LEAK' not in response.text and 'SECRET_MESSAGE' not in response.text and 'protocol.sqlite3' not in response.text
    assert hashlib.sha256(path.read_bytes()).hexdigest()==before


def test_malformed_schema_is_blocked_and_missing_sidecar_is_not_created(api):
    protocol=api['settings'].isolated_root/'protocol.sqlite3'
    assert not protocol.exists()
    with sqlite3.connect(api['settings'].database) as con:
        con.execute('ALTER TABLE provider_runs RENAME COLUMN statistics_json TO incompatible_column')
    page=api['client'].get('/v1/experience/source-runs?country_code=SG&provider=osm',headers=headers(api)).json()['data']
    assert page['items']==[] and page['blocked_reason']=='ledger_unavailable' and page['total'] is None
    assert not protocol.exists()
