import json
from io import BytesIO
from datetime import datetime, timezone
from uuid import uuid4

import pytest
import requests

from verdantrock_leads.b2b_sources.acra.batch import BatchStore, load_batch_config
from verdantrock_leads.b2b_sources.acra.filtered_transport import download_body
from verdantrock_leads.worker import acra_metadata as app
from verdantrock_leads.worker.service import WorkerService


def response_data():
    names = app.PAGE_ORDER
    titles = {name: name.replace('_',' ').title() for name in names}
    return {'code':0,'data':dict(datasetId=app.DATASET_ID,name=app.NAME,format='CSV',managedBy='ACRA',
        createdAt='2025-01-01T00:00:00Z',lastUpdatedAt='2026-11-01T00:00:00Z',coverageStart='1970-01-01',
        coverageEnd='2026-10-31',columnMetadata=dict(order=names, map=titles,
        metaMapping={name:dict(name=name,columnTitle=titles[name],dataType=1,index=str(pos),annotation={'preserved':True})
                     for pos,name in enumerate(names)},unexpected_metadata='preserved'))}


def test_schema_hashes_keep_unknown_structure_and_exclude_data_timestamps():
    data=response_data(); columns=download_body(live_company_only=True)['columnNames']
    first=app.fingerprint_metadata(json.dumps(data).encode(),columns)
    data['data']['lastUpdatedAt']='2026-11-15T00:00:00Z'
    changed=app.fingerprint_metadata(json.dumps(data).encode(),columns)
    assert changed['raw_metadata_sha256']!=first['raw_metadata_sha256']
    assert changed['full_source_schema_sha256']==first['full_source_schema_sha256']
    assert changed['projected_schema_sha256']==first['projected_schema_sha256']
    assert changed['dataset_version'] is None
    for name,mapping in data['data']['columnMetadata']['metaMapping'].items():
        mapping['dataType']={'uen':'Text (UEN)','registration_incorporation_date':'Date (YYYY-MM-DD)'}.get(name,'Text')
    strings=app.fingerprint_metadata(json.dumps(data).encode(),columns)
    assert strings['fields'][0]['mapping']['dataType']=='Text (UEN)'
    assert strings['type_encoding']=='documented_strings_from_dataset_page'
    data['data']['columnMetadata']['unexpected_metadata']='changed'
    assert app.fingerprint_metadata(json.dumps(data).encode(),columns)['full_source_schema_sha256']!=first['full_source_schema_sha256']
    with pytest.raises(ValueError,match='projection_mismatch'):
        app.fingerprint_metadata(json.dumps(data).encode(),list(reversed(columns)))


@pytest.mark.parametrize('error,strict_version,expected', [
    (None,False,'CONDITIONAL'),
    (requests.exceptions.ConnectTimeout('synthetic timeout'),False,'BLOCKED'),
    (None,True,'BLOCKED'),
])
def test_worker_metadata_get_is_reserved_once_and_never_creates_run(tmp_path,monkeypatch,error,strict_version,expected):
    worker=WorkerService.create(tmp_path/'worker.sqlite3')
    published=app.datetime.now(timezone.utc)
    plan=worker.stage_acra_c_readiness(published.date())
    store=BatchStore(tmp_path/'acra-c-pilot-protocol.sqlite3');store.initialize()
    store.import_catalog([dict(dataset_id=app.DATASET_ID,shard='C',name=app.NAME)],source='official_page')
    scope=dict(worker_authority_id=worker.authority_id,execution_id=str(uuid4()),plan_id=plan['plan_id'],
               worker_scope_hash=plan['scope_hash'],owner_employee_id=str(uuid4()),columns=download_body(live_company_only=True)['columnNames'],
               protocol_path=str(store.path))
    grant=dict(grant_id='acra_batch_metadata_'+str(uuid4()),issued_at=published.isoformat())
    config=load_batch_config('config').model_copy(update=dict(min_interval_seconds=13,max_records_per_task=20))
    calls=[]
    def mocked(session,url,**kwargs):
        assert url==app.ENDPOINT and session.trust_env is False
        assert kwargs['verify'] is True and kwargs['allow_redirects'] is False
        assert worker.budget()['requests']==1
        calls.append(url)
        if error:raise error
        result=requests.Response();result.status_code=200;result.headers['Content-Type']='application/json'
        result.raw=BytesIO(json.dumps(response_data()).encode()); return result
    monkeypatch.setattr(requests.Session,'get',mocked)
    raw=tmp_path/'raw.json'
    result=app.discover(worker,store,config,scope,grant,lambda:None,raw,require_dataset_version=strict_version)
    assert result['real_get_attempts']==1 and result['api_budget_remaining']==4
    assert result['status']==expected
    assert raw.exists()==(error is None)
    if strict_version:
        assert result['error']=='metadata_dataset_version_missing'
        assert result['snapshot'] is None and result['raw_metadata_sha256']
    with pytest.raises(ValueError,match='already_attempted'):
        app.discover(worker,store,config,scope,grant,lambda:None,raw)
    assert len(calls)==1 and worker.history()==[] and worker.budget()['requests']==1
    assert store.jobs()==[] and store.dataset('C')['enabled']==0


def test_metadata_cleanup_failure_spends_no_quota(tmp_path, monkeypatch):
    from verdantrock_leads.b2b_sources.acra.pinned_csv_evidence import CleanupRejected

    worker=WorkerService.create(tmp_path/'worker.sqlite3')
    published=app.datetime.now(timezone.utc)
    plan=worker.stage_acra_c_readiness(published.date())
    store=BatchStore(tmp_path/'acra-c-pilot-protocol.sqlite3')
    store.initialize()
    (tmp_path/'acra-c-file-evidence').write_text('not a directory',encoding='utf-8')
    scope=dict(worker_authority_id=worker.authority_id,execution_id=str(uuid4()),plan_id=plan['plan_id'],
               worker_scope_hash=plan['scope_hash'],owner_employee_id=str(uuid4()),
               columns=download_body(live_company_only=True)['columnNames'],protocol_path=str(store.path))
    grant=dict(grant_id='acra_batch_metadata_'+str(uuid4()),issued_at=published.isoformat())
    monkeypatch.setattr(requests.Session,'get',lambda *a,**k:pytest.fail('unexpected HTTP'))
    raw=tmp_path/'raw.json'
    with pytest.raises(CleanupRejected,match='csv_evidence_cleanup_failed'):
        app.discover(worker,store,load_batch_config('config'),scope,grant,lambda:None,raw)
    assert worker.budget()['requests']==0 and worker.history()==[] and store.calls()==[]
    assert not raw.exists()
