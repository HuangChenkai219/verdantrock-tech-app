from datetime import datetime,timedelta,timezone
from hashlib import sha256
from uuid import uuid4
import json
import pytest
from test_d12_reception import publication,environment


def packet():
    from verdantrock_leads.lead_collection.acra_datastore import COLUMNS,DATASET_ID,request_plan
    row=dict(uen='202600001A',entity_name='SYNTHETIC D13 CONCRETE PTE LTD',entity_type_description='Local Company',
        entity_status_description='Live Company',registration_incorporation_date='2026-01-01',primary_ssic_code='23951')
    raw=json.dumps(dict(success=True,result=dict(resource_id=DATASET_ID,fields=[dict(id=v) for v in COLUMNS.values()],records=[row],limit=10,total=1))).encode()
    now=datetime.now(timezone.utc)
    policy=dict(request_id=str(uuid4()),synthetic=True,captured_at=now,expires_at=now+timedelta(hours=1),
        owner_reference='SYNTHETIC D13 protocol test only; no real authorization',protocol_review='synthetic_fixture',
        receipts=[dict(method='GET',url_sha256=sha256(request_plan()['url'].encode()).hexdigest(),http_status=200,
            sha256=sha256(raw).hexdigest(),response_bytes=len(raw),complete=True)])
    return raw,policy


def receive(p,raw=None,policy=None,key='d13-seal'):
    from verdantrock_leads.lead_collection.acra_datastore import receive_datastore
    from verdantrock_leads.lead_collection.acra_reception import AcraReception
    if raw is None:raw,policy=packet()
    row=receive_datastore(p['m'],p['actors']['admin'],key,response=raw,policy=policy,config_dir='config')
    return AcraReception(p['m'],row['id'],config_dir='config'),row


def test_one_response_seal_uses_original_received_source(publication):
    source,row=receive(publication);raw,policy=packet()
    value=source._payload()['payload']
    assert value['protocol']=='datastore_search' and len(value['receipt']['receipts'])==1
    assert value['rows'][0]['registry']['data_release_at'] is None
    assert value['source_version'].startswith('datastore-observation-sha256:')
    assert len(list(source._rows()))==1 and source.synthetic
    assert source.summary()['protocol']=='datastore_search'
    from verdantrock_leads.lead_collection.acra_reception import capture_receipt
    assert capture_receipt(publication['m'],publication['actors']['admin'],'d13-seal')['capture_id']==row['id']


@pytest.mark.parametrize('case',['filter','entity','field','dataset','overlimit','hash','status','duplicate','real_flag','unknown_column','six_receipts','result_null','result_list'])
def test_untrusted_response_never_seals(publication,case):
    raw,policy=packet();data=json.loads(raw)
    if case=='filter':data['result']['records'][0]['primary_ssic_code']='99999'
    if case=='entity':data['result']['records'][0]['entity_type_description']='Sole Proprietorship/ Partnership'
    if case=='field':data['result']['fields'].pop()
    if case=='dataset':data['result']['resource_id']='wrong'
    if case=='overlimit':data['result']['records']*=11
    if case=='duplicate':data['result']['records']*=2
    if case=='unknown_column':data['result']['records'][0]['phone']='not permitted'
    if case=='six_receipts':policy['receipts']*=6
    if case=='status':policy['receipts'][0]['http_status']=302
    if case=='real_flag':policy.update(synthetic=False,protocol_review='current_official_verified')
    if case=='result_null':data['result']=None
    if case=='result_list':data['result']=[]
    raw=json.dumps(data).encode();policy['receipts'][0].update(sha256=sha256(raw).hexdigest(),response_bytes=len(raw))
    if case=='hash':policy['receipts'][0]['sha256']='0'*64
    with pytest.raises(ValueError):receive(publication,raw,policy)


def test_datastore_worker_reuses_canonical_commit_and_restart(publication,monkeypatch):
    import test_d12_worker
    from verdantrock_leads.worker.runtime import Worker
    from verdantrock_leads.lead_collection.business_ingress import BusinessIngress
    monkeypatch.setattr(test_d12_worker,'receive',receive)
    worker,adapter,_=test_d12_worker.approved(publication)
    assert Worker(worker).run_once();run=worker.history()[0]
    assert run['status']=='completed' and run['receipt']['actual_requests']==0
    result=worker.compiled_result(run['execution_id']);assert result['ingested'] and not result['business_ingested']
    receipt=BusinessIngress(adapter.database,adapter.source).receipt('sg_acra',run['execution_id'])
    assert receipt['counts']['created']==1 and receipt['storage_scope']=='synthetic_test'
    assert not publication['e']['transport'].calls


def test_current_readiness_has_one_authoritative_datastore_proposal():
    from verdantrock_leads.lead_collection.collection_readiness import readiness
    from verdantrock_leads.lead_collection.acra_datastore import request_plan
    route=readiness('SG')['routes'][0];plan=request_plan()
    assert route['endpoints']==[plan['endpoint']]
    assert route['max_requests']==plan['maximum_requests']==1
    assert route['max_bytes']==plan['maximum_response_bytes']==262144
    assert route['max_records']==plan['maximum_records']==10
    assert not route['can_execute']
