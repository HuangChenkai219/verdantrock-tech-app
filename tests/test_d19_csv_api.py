"""Local API contract only; no official dataset or external request."""
import json
from datetime import datetime, timezone
from uuid import uuid4

from fastapi.testclient import TestClient
from test_d12_reception import publication, environment


def client_for(p, role='admin', *, receive_enabled=True):
    from verdantrock_leads.api.app import create_app
    from verdantrock_leads.api.contracts import ApiSettings
    from verdantrock_leads.config import load_config
    from verdantrock_leads.multi_source.service import migrate
    from verdantrock_leads.multi_source.odbl_store import ODbLStore
    config=load_config('config');config.app.database_url='sqlite:///'+(p['e']['tmp']/'leads.sqlite3').as_posix();migrate(config)
    ODbLStore(p['e']['tmp']/'osm.sqlite3')
    settings=ApiSettings(mode='development',database=p['e']['tmp']/'leads.sqlite3',
        osm_database=p['e']['tmp']/'osm.sqlite3',worker_database=p['e']['service'].path,
        isolated_root=p['e']['tmp'],config_dir='config')
    app=create_app(settings,management=p['m'])
    app.state.acra_csv_workspace_enabled=receive_enabled
    return TestClient(app),{'Authorization':'Bearer '+p['tokens'][role]}


def metadata():
    return dict(dataset_id='d_c0650f23e94c42e7a20921f4c5b75c24',
        source_url='https://data.gov.sg/datasets/d_c0650f23e94c42e7a20921f4c5b75c24/view',
        downloaded_at=datetime.now(timezone.utc).isoformat(),source_version='SYNTHETIC CSV fixture 2026-10',
        license_url='https://data.gov.sg/open-data-licence',classification='synthetic_fixture')


def test_csv_catalog_is_real_read_contract_not_an_execution_permit(publication):
    client,headers=client_for(publication)
    r=client.get('/v1/experience/acra-csv/catalog',headers=headers)
    assert r.status_code==200
    v=r.json()['data']
    assert v['maximum_file_bytes']==128*1024*1024 and not v['can_download']
    assert not v['can_auto_seal'] and not v['production_authorized']


def test_csv_upload_requires_identity_before_reading_body(publication):
    client,_=client_for(publication)
    r=client.post('/v1/experience/acra-csv/receive',content=b'private business content',
        headers={'Content-Type':'text/csv','X-ACRA-CSV-Metadata':json.dumps(metadata())})
    assert r.status_code==401
    assert 'private business' not in r.text


def test_csv_readable_but_workspace_blocks_receiving(publication):
    client, headers=client_for(publication,receive_enabled=False)
    data=client.get('/v1/experience/acra-csv/catalog',headers=headers).json()['data']
    assert data['can_receive_real'] is False
    assert data['reception']['blocked_reason']=='csv_workspace_write_disabled'
    assert data['reception']['workspace_enabled'] is False and data['reception']['session_allowed'] is True
    result=client.post('/v1/experience/acra-csv/receive',content=b'not read',
        headers={**headers,'Content-Type':'text/csv'})
    assert result.status_code==403 and result.json()['error']['code']=='csv_workspace_write_disabled'
    assert publication['m'].list('acra_csv_pending')['items']==[]


def test_csv_readonly_cannot_import_or_read_another_receipt(publication):
    client,headers=client_for(publication,'readonly')
    r=client.post('/v1/experience/acra-csv/receive',content=b'never parsed',headers={**headers,
        'Content-Type':'text/csv','Idempotency-Key':str(uuid4()),'X-ACRA-CSV-Metadata':json.dumps(metadata())})
    assert r.status_code==403


def test_csv_api_does_not_accept_paths_or_general_uploads(publication):
    client,headers=client_for(publication)
    r=client.post('/v1/experience/acra-csv/receive',content=b'x',headers={**headers,
        'Content-Type':'text/csv','Idempotency-Key':str(uuid4()),
        'X-ACRA-CSV-Metadata':json.dumps({**metadata(),'path':'C:/private.csv'})})
    assert r.status_code==422 and 'private.csv' not in r.text


def test_csv_real_api_pending_receipt_is_not_a_seal_or_business_write(publication):
    from hashlib import sha256
    data=b'uen,entity_name,entity_type_description,entity_status_description,registration_incorporation_date,primary_ssic_code,secret_phone\r\n201000001A,SYNTHETIC CSV API PTE LTD,Local Company,Live Company,2010-01-01,23951,DO_NOT_PERSIST_9876\r\n'
    client,headers=client_for(publication);key=str(uuid4())
    with client:
        r=client.post('/v1/experience/acra-csv/receive',content=data,headers={**headers,
            'Content-Type':'text/csv','Idempotency-Key':key,'X-Content-SHA256':sha256(data).hexdigest(),
            'X-ACRA-CSV-Metadata':json.dumps(metadata())})
        assert r.status_code==200,r.text
        value=r.json()['data'];assert value['operation_id']==key and value['synthetic'] and not value['sealed']
        assert not value['worker_submitted'] and value['statistics']['selected']==1
        assert 'DO_NOT_PERSIST' not in r.text
        receipt=client.get('/v1/experience/acra-csv/operations/'+key,headers=headers).json()['data']
        assert receipt['state']=='completed' and receipt['pending_id']==value['id']
        assert client.get('/v1/experience/acra-csv/imports/'+value['id'],headers=headers).json()['data']['file_sha256']==sha256(data).hexdigest()
    assert publication['m'].list('acra_observation_seal')['items']==[]
