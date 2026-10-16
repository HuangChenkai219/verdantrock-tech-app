"""Batch network/resume regressions use synthetic responses and temporary stores."""
import json
from datetime import datetime,timezone
from uuid import uuid4

import pytest

from verdantrock_leads.b2b_sources.acra.batch_executor import execute_batch,scope_hash,claim_grant,claim_job
from verdantrock_leads.b2b_sources.acra.batch import plan_batch
from test_task5_2_5_batch import catalog,payload,C
from test_task5_2_acra_service import setup_db
from test_task5_2_acra_adapter import metadata
from test_task5_2_4_filtered_transport import Transport,Response


def setup(tmp_path):
    store,config=catalog(tmp_path)
    store.import_catalog([{'dataset_id':C,'shard':'C','name':"ACRA Information on Corporate Entities ('C')",'source_version':None}],source='official_page',synthetic=True)
    p=plan_batch(store,config,shards=['C'],codes=['23951'],sides=['primary'],max_tasks=1,request_budget=6)
    store.save_tasks(p);engine,legacy,_=setup_db(tmp_path)
    return store,config,engine,legacy,p['tasks'][0]


def grant(store,task,*,budget=6,mode='execute',identity=None):
    return dict(kind='acra_batch_v1',authorization_id=identity or 'acra_batch_synthetic_'+str(uuid4()),
        actor='Synthetic test operator',reference='SYNTHETIC OFFLINE AUTHORIZATION FOR TEST FIXTURES ONLY',
        issued_at=datetime.now(timezone.utc).isoformat(),scope_hash=scope_hash(store,[task['id']]),
        task_ids=[task['id']],maximum_requests=budget,maximum_polls_per_task=2,mode=mode)


def meta():return Response(200,json.dumps(metadata()).encode())
def initiation():return Response(201,b'{"code":0,"data":{"message":"started"}}')
def pending():return Response(201,b'{"code":0,"data":{"status":"PROCESSING"}}')
def ready():return Response(201,b'{"code":0,"data":{"status":"SUCCESS","url":"https://data.gov.sg/projected.csv"}}')


def test_complete_task_saves_quality_and_blocks_same_version_reexecution(tmp_path):
    store,conf,engine,legacy,task=setup(tmp_path)
    transport=Transport(meta(),initiation(),ready(),meta(),Response(200,payload()))
    authorization=grant(store,task)
    result=execute_batch(store,engine,legacy,conf,authorization,session=transport,sleeper=lambda _:None,synthetic=True)
    assert result['network_requests']==5 and result['outcomes'][0]['status']=='completed'
    assert result['outcomes'][0]['new_candidates']==1
    assert result['outcomes'][0]['production_confirmed']==0
    with pytest.raises(ValueError,match='already_observed'):
        execute_batch(store,engine,legacy,conf,authorization,session=transport,sleeper=lambda _:None,synthetic=True)
    assert len(transport.calls)==5
    engine.dispose()


def test_pending_resume_never_reinitiates_and_cannot_increase_consumed_authorization(tmp_path):
    store,conf,engine,legacy,task=setup(tmp_path)
    authorization=grant(store,task,budget=4)
    first=Transport(meta(),initiation(),pending(),pending())
    result=execute_batch(store,engine,legacy,conf,authorization,session=first,sleeper=lambda _:None,synthetic=True)
    assert result['outcomes'][0]['status']=='waiting' and len(store.calls())==4
    higher={**authorization,'maximum_requests':6,'mode':'resume'}
    with pytest.raises(ValueError,match='authorization_conflict'):
        execute_batch(store,engine,legacy,conf,higher,session=first,sleeper=lambda _:None,synthetic=True)
    spent={**authorization,'mode':'resume'}
    empty=Transport()
    result=execute_batch(store,engine,legacy,conf,spent,session=empty,sleeper=lambda _:None,synthetic=True)
    assert result['outcomes'][0]['status']=='budget_exhausted' and len(empty.calls)==0
    second=Transport(meta(),ready(),meta(),Response(200,payload()))
    fresh=grant(store,task,mode='resume')
    result=execute_batch(store,engine,legacy,conf,fresh,session=second,sleeper=lambda _:None,synthetic=True)
    assert result['outcomes'][0]['status']=='completed'
    assert not any(url.endswith('initiate-download') for _,url,_ in second.calls)
    engine.dispose()


def test_download_rejects_version_drift_before_file_request(tmp_path):
    store,conf,engine,legacy,task=setup(tmp_path)
    changed=metadata();changed['data']['lastUpdatedAt']='2026-10-16T00:00:00Z'
    transport=Transport(meta(),initiation(),ready(),Response(200,json.dumps(changed).encode()))
    result=execute_batch(store,engine,legacy,conf,grant(store,task),session=transport,sleeper=lambda _:None,synthetic=True)
    assert result['outcomes'][0]['error_code']=='source_version_or_schema_changed'
    assert len(transport.calls)==4 and store.links()==[]
    engine.dispose()


def test_failed_http_is_not_retried_and_previous_history_stays_readable(tmp_path):
    store,conf,engine,legacy,task=setup(tmp_path)
    transport=Transport(Response(400,b'{"code":400,"errorMsg":"Invalid filters","name":"Validation Error"}'))
    result=execute_batch(store,engine,legacy,conf,grant(store,task),session=transport,sleeper=lambda _:None,synthetic=True)
    assert result['network_requests']==1 and store.calls()[0]['http_status']==400
    assert store.calls()[0]['diagnostic_json'] and len(transport.calls)==1
    engine.dispose()


def test_uncertain_initiation_and_active_lease_prevent_another_http(tmp_path):
    store,conf,engine,legacy,task=setup(tmp_path)
    auth=claim_grant(store,grant(store,task),conf)
    claim_job(store,task['id'],auth)
    with pytest.raises(ValueError,match='job_busy'):claim_job(store,task['id'],auth)
    store.set_job(task['id'],status='uncertain_initiation',lease_token=None,lease_expires_at=None)
    with pytest.raises(ValueError,match='initiation_outcome_unknown'):claim_job(store,task['id'],auth)
    assert store.calls()==[]
    engine.dispose()


def test_oversized_generated_file_stops_before_business_body_read(tmp_path):
    store,conf,engine,legacy,task=setup(tmp_path)
    file=Response(200,b'PRIVATE',{'Content-Length':'43600000'})
    transport=Transport(meta(),initiation(),ready(),meta(),file)
    result=execute_batch(store,engine,legacy,conf,grant(store,task),session=transport,sleeper=lambda _:None,synthetic=True)
    assert result['outcomes'][0]['error_code']=='byte_limit' and file.raw.tell()==0
    assert store.links()==[]
    engine.dispose()


def test_same_version_type_change_triggers_schema_check_and_blocks_download(tmp_path):
    store,conf,engine,legacy,task=setup(tmp_path)
    changed=metadata();changed['data']['columnMetadata']['metaMapping']['primary_ssic_code']['dataType']=99
    transport=Transport(meta(),initiation(),ready(),Response(200,json.dumps(changed).encode()))
    result=execute_batch(store,engine,legacy,conf,grant(store,task),session=transport,sleeper=lambda _:None,synthetic=True)
    assert result['outcomes'][0]['error_code']=='source_version_or_schema_changed'
    assert len(transport.calls)==4
    engine.dispose()


def test_total_batch_budget_remains_global_across_different_jobs(tmp_path):
    store,conf,engine,legacy,task=setup(tmp_path)
    p=plan_batch(store,conf,shards=['C'],codes=['23951','23959'],sides=['primary'],max_tasks=2,request_budget=12)
    store.save_tasks(p);ids=[t['id'] for t in p['tasks']]
    auth=grant(store,task,budget=5);auth.update(task_ids=ids,scope_hash=scope_hash(store,ids))
    first=p['tasks'][0]
    transport=Transport(meta(),initiation(),ready(),meta(),Response(200,payload(primary=first['code'])))
    result=execute_batch(store,engine,legacy,conf,auth,session=transport,sleeper=lambda _:None,synthetic=True)
    assert result['reserved_requests']==5 and len(transport.calls)==5
    assert result['outcomes'][0]['status']=='completed' and result['outcomes'][1]['status']=='budget_exhausted'
    engine.dispose()


def test_file_403_preserves_ambiguous_expiry_or_permissions_and_never_retries(tmp_path):
    store,conf,engine,legacy,task=setup(tmp_path)
    transport=Transport(meta(),initiation(),ready(),meta(),Response(403,b'{"code":403,"name":"Authorization Error","errorMsg":"Access denied"}'))
    result=execute_batch(store,engine,legacy,conf,grant(store,task),session=transport,sleeper=lambda _:None,synthetic=True)
    assert store.job(task['id'])['generation_status']=='file_access_or_link_expiry_unconfirmed'
    assert result['outcomes'][0]['status']=='failed' and len(transport.calls)==5
    engine.dispose()
