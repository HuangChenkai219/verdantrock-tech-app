"""Explicit synthetic capture bytes, real receiver/approval/Worker transactions."""
from datetime import datetime,timedelta,timezone
from hashlib import sha256
import json
from uuid import uuid4

import pytest
from test_m2_1_provider import environment,wire
from test_m3_2_publication import publication
from test_task5_2_5_batch import payload


def packet(*,csv=None,version='2026-10-14T09:16:54Z'):
    from verdantrock_leads.b2b_sources.acra.filtered_transport import download_body
    from verdantrock_leads.lead_collection.contracts import fingerprint
    items=[(200,b'SYNTHETIC licence fixture; NOT a new actual source licence')]+wire(version,rows=csv)
    raw=[v for _,v in items];base='https://api-open.data.gov.sg/v1/public/api/datasets/d_c0650f23e94c42e7a20921f4c5b75c24'
    meta='https://api-production.data.gov.sg/v2/public/api/datasets/d_c0650f23e94c42e7a20921f4c5b75c24/metadata'
    urls=['https://data.gov.sg/open-data-licence',meta,base+'/initiate-download',base+'/poll-download',meta,'https://data.gov.sg/test.csv']
    now=datetime.now(timezone.utc)
    policy=dict(request_id=str(uuid4()),synthetic=True,captured_at=now,expires_at=now+timedelta(hours=1),
        owner_reference='ISOLATED SYNTHETIC TEST; no external collection authorization',protocol_review='synthetic_fixture',
        receipts=[dict(method='GET',url_sha256=sha256(u.encode()).hexdigest(),body_hash=fingerprint(download_body()) if n in (2,3) else None,
            http_status=status,sha256=sha256(data).hexdigest(),response_bytes=len(data),complete=True) for n,(u,(status,data)) in enumerate(zip(urls,items))])
    return raw,policy


def receive(p,*,raw=None,policy=None,key='d12-receive'):
    from verdantrock_leads.lead_collection.acra_reception import receive_capture,AcraReception
    if raw is None:raw,policy=packet()
    row=receive_capture(p['m'],p['actors']['admin'],key,responses=raw,policy=policy,config_dir='config')
    return AcraReception(p['m'],row['id'],config_dir='config'),row


def test_bounded_seal_is_immutable_idempotent_and_projects_only_permitted_fields(publication):
    p=publication;raw,policy=packet();source,row=receive(p,raw=raw,policy=policy)
    again,receipt=receive(p,raw=raw,policy=policy)
    assert receipt==row and again.observation_id==source.observation_id
    assert row['kind']=='acra_observation_seal' and row['revision']=='0'
    assert source.summary()['synthetic'] and not source.summary()['new_real_collection']
    assert source.summary()['allowed_fields']==['company_name']
    assert source.summary()['source_version']=='2026-10-14T09:16:54+00:00'
    assert len(source._payload()['payload']['rows'])==1
    record=source._payload()['payload']['rows'][0]['registry']
    assert record['synthetic'] and set(record['facts'])=={'company_name'} and record['registered_address'] is None
    assert 'csv_bytes' not in str(row) and 'test.csv' not in str(row)


@pytest.mark.parametrize('case',['hash','version','schema','too_many','body','url','unknown','bytes','expired','real_flag','real_review_without_authority'])
def test_invalid_capture_never_creates_a_seal(publication,case):
    p=publication;raw,policy=packet()
    if case=='hash':raw[-1]+=b' '
    if case=='version':
        raw[4]=wire('2026-10-15T00:00:00Z')[0][1];policy['receipts'][4].update(sha256=sha256(raw[4]).hexdigest(),response_bytes=len(raw[4]))
    if case=='schema':
        value=json.loads(raw[1]);value['data']['datasetId']='d_'+'0'*32;raw[1]=json.dumps(value).encode();policy['receipts'][1].update(sha256=sha256(raw[1]).hexdigest(),response_bytes=len(raw[1]))
    if case=='too_many':
        csv=payload();raw[-1]=csv+csv.splitlines(keepends=True)[1]*10;policy['receipts'][-1].update(sha256=sha256(raw[-1]).hexdigest(),response_bytes=len(raw[-1]))
    if case=='body':policy['receipts'][2]['body_hash']='0'*64
    if case=='url':policy['receipts'][-1]['url_sha256']='0'*64
    if case=='unknown':policy['receipts'][3]['complete']=False
    if case=='bytes':raw[-1]=b'x'*2097153
    if case=='expired':policy['expires_at']=datetime.now(timezone.utc)-timedelta(seconds=1)
    if case=='real_flag':policy['synthetic']=False  # cannot relabel the synthetic protocol review
    if case=='real_review_without_authority':policy.update(synthetic=False,protocol_review='current_official_verified')
    with pytest.raises(ValueError):receive(p,raw=raw,policy=policy)
    assert p['m'].list('acra_observation_seal')['items']==[]


def test_existing_server_actor_and_scope_required(publication):
    from verdantrock_leads.lead_collection.acra_reception import receive_capture
    from verdantrock_leads.api.auth import ApiError
    p=publication;raw,policy=packet()
    with pytest.raises(ApiError) as error:
        receive_capture(p['m'],p['actors']['readonly'],'readonly-seal',responses=raw,policy=policy,config_dir='config')
    assert error.value.status==403


def test_seal_tampering_and_current_rights_expiry_fail_closed(publication,monkeypatch):
    from verdantrock_leads.b2b_sources.acra.config import load_acra
    from verdantrock_leads.lead_collection import acra_reception
    p=publication;source,_=receive(p);config=load_acra('config')
    original=acra_reception.rights_for
    monkeypatch.setattr(acra_reception,'rights_for',lambda *args:original(*args).model_copy(update={'expires_at':datetime.now(timezone.utc)-timedelta(seconds=1)}))
    assert source.summary()['allowed_fields']==[]
    assert source.summary()['blocked_reasons']


def test_original_receive_key_query_never_resubmits_after_rights_expiry(publication,monkeypatch):
    from verdantrock_leads.lead_collection import acra_reception
    p=publication;source,row=receive(p)
    original=acra_reception.rights_for
    monkeypatch.setattr(acra_reception,'rights_for',lambda *args:original(*args).model_copy(update={'expires_at':datetime.now(timezone.utc)-timedelta(seconds=1)}))
    assert source.summary()['allowed_fields']==[]
    monkeypatch.setattr(p['m'],'_command',lambda *a,**k:pytest.fail('must never replay seal command'))
    receipt=acra_reception.capture_receipt(p['m'],p['actors']['admin'],'d12-receive')
    assert receipt['state']=='completed' and receipt['capture_id']==row['id'] and receipt['synthetic']
