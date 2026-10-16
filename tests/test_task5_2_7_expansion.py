"""Explicit three-task planning and registry quality; synthetic, temporary only."""
from datetime import timedelta
import json
from uuid import uuid4

import pytest
from sqlalchemy import select,func
from sqlalchemy.orm import Session

from test_task5_2_5_batch import catalog,payload,NOW
from test_task5_2_acra_service import setup_db
from test_task5_2_acra_adapter import metadata
from test_task5_2_4_filtered_transport import Transport,Response
from verdantrock_leads.b2b_sources.acra.batch import ingest_csv
from verdantrock_leads.b2b_sources.acra.batch_executor import execute_batch,scope_hash
from verdantrock_leads.b2b_sources.acra.batch_planning import plan_selected
from verdantrock_leads.b2b_sources.acra.batch_quality import task_quality
from verdantrock_leads.b2b_sources.acra.db import ACRACandidate
from verdantrock_leads.b2b_sources.acra.service import ACRAService


def setup(tmp_path):
    store,config=catalog(tmp_path)
    # Synthetic B identifier; production planner reads the already discovered ID.
    store.import_catalog([dict(dataset_id='d_'+'f'*32,shard='B',
        name="ACRA Information on Corporate Entities ('B')",source_version='2026-09-16T02:00:37+00:00')],source='official_api',synthetic=True)
    return store,config


def plan(store,config,budget=18):
    return plan_selected(store,config,selections=['B:primary:23951','A:secondary:23951','C:primary:23959'],
        max_tasks=3,request_budget=budget)


def wire_meta(task):
    value=metadata();value['data']['datasetId']=task['dataset_id']
    value['data']['name']=f"ACRA Information on Corporate Entities ('{task['shard']}')"
    value['data']['lastUpdatedAt']=task['source_version'] or '2026-09-16T02:00:37+00:00'
    columns=value['data']['columnMetadata']
    key=lambda old:'c_'+task['shard'].lower()+'_'+old
    columns['map']={key(k):v for k,v in columns['map'].items()}
    columns['metaMapping']={key(k):v for k,v in columns['metaMapping'].items()}
    if 'order' in columns:columns['order']=[key(k) for k in columns['order']]
    return Response(200,json.dumps(value).encode())


def initiation():return Response(201,b'{"code":0,"data":{"message":"started"}}')
def pending():return Response(201,b'{"code":0,"data":{"status":"PROCESSING"}}')
def ready():return Response(201,b'{"code":0,"data":{"status":"SUCCESS","url":"https://data.gov.sg/test.csv"}}')


def authorization(store,tasks,budget=18):
    ids=[t['id'] for t in tasks]
    return dict(kind='acra_batch_v1',authorization_id='acra_batch_synthetic_'+str(uuid4()),actor='offline fixture',
        reference='SYNTHETIC OFFLINE FIXTURE; NOT A REAL AUTHORIZATION',issued_at=NOW.isoformat(),
        scope_hash=scope_hash(store,ids),task_ids=ids,maximum_requests=budget,maximum_polls_per_task=2,mode='execute')


def test_three_explicit_selections_are_readonly_and_never_expand_cartesian_product(tmp_path):
    store,config=setup(tmp_path);before=store.path.read_bytes();p=plan(store,config)
    assert [(t['shard'],t['side'],t['code']) for t in p['tasks']]==[
        ('B','primary','23951'),('A','secondary','23951'),('C','primary','23959')]
    assert len(p['tasks'])==3 and store.path.read_bytes()==before
    assert p['estimated_requests']==18 and p['resources']['maximum_polls']==6
    assert p['resources']['maximum_download_bytes']==6*1024*1024
    assert p['resources']['maximum_processed_records']==60
    assert 'dataset_disabled' in p['tasks'][0]['execution_blockers']
    assert store.calls()==[] and store.jobs()==[]


@pytest.mark.parametrize('selection',['B:primary:41001','B:other:23951','B:primary:23951:extra'])
def test_invalid_selection_is_rejected_before_any_write(tmp_path,selection):
    store,config=setup(tmp_path)
    with pytest.raises(ValueError):plan_selected(store,config,selections=[selection],max_tasks=1,request_budget=6)
    assert store.jobs()==[]


def test_duplicate_selection_and_insufficient_whole_batch_budget(tmp_path):
    store,config=setup(tmp_path)
    with pytest.raises(ValueError):plan_selected(store,config,selections=['A:primary:23951']*2,max_tasks=2,request_budget=12)
    assert plan(store,config,budget=17)['within_budget'] is False


def test_same_uen_multiple_declared_codes_keep_identity_manual_flags_and_query_observations(tmp_path):
    store,config=setup(tmp_path);engine,legacy,_=setup_db(tmp_path)
    p=plan_selected(store,config,selections=['C:primary:23959','A:secondary:23951','C:secondary:23951'],max_tasks=3,request_budget=18)
    store.save_tasks(p)
    for index,task in enumerate(p['tasks']):
        task['source_version']='2026-09-16T02:00:37+00:00'
        stats=ingest_csv(store,engine,legacy,config,task,payload(primary='23959',secondary='23951'),
            observed_at=NOW+timedelta(days=index),synthetic=True)
        if index==0:
            assert stats['new_uen']==1 and stats['multi_industry_uen']==1
            with Session(engine) as s,s.begin():
                row=s.scalar(select(ACRACandidate));row.industry_confirmation='confirmed'
        else:
            assert stats['new_candidates']==0 and stats['existing_uen_associations']==1
    with Session(engine) as s:
        assert s.scalar(select(func.count()).select_from(ACRACandidate))==1
        assert s.scalar(select(ACRACandidate)).industry_confirmation=='confirmed'
    assert len(store.links())==4 and len(store.changes())==3
    engine.dispose()


def test_partial_reports_processed_sample_and_unknown_file_total(tmp_path):
    store,config=setup(tmp_path);engine,legacy,_=setup_db(tmp_path)
    p=plan_selected(store,config,selections=['A:primary:23951'],max_tasks=1,request_budget=6);store.save_tasks(p)
    task=p['tasks'][0];task['source_version']='2026-09-16T02:00:37+00:00'
    head,row=payload().splitlines(keepends=True);content=head+row*21
    stats=ingest_csv(store,engine,legacy,config,task,content,observed_at=NOW,synthetic=True)
    store.set_job(task['id'],status='partial',statistics_json=json.dumps(stats))
    q=task_quality(store,task['id'])
    assert q['csv_processed_rows']==20 and q['csv_returned_rows'] is None
    assert q['minimum_returned_rows']==21 and q['coverage_complete'] is False
    assert stats['new_uen']==1 and stats['existing_uen_associations']==0
    engine.dispose()


def test_three_task_budget_is_global_and_third_file_is_never_requested_over_limit(tmp_path):
    store,config=setup(tmp_path);store.set_dataset('B',enabled=True,priority=1)
    engine,legacy,_=setup_db(tmp_path);p=plan(store,config);store.save_tasks(p)
    responses=[]
    for i,task in enumerate(p['tasks']):
        responses.extend([wire_meta(task),initiation(),pending(),ready(),wire_meta(task)])
        if i<2:responses.append(Response(200,payload(primary=task['code'],secondary=task['code'])))
    transport=Transport(*responses)
    result=execute_batch(store,engine,legacy,config,authorization(store,p['tasks'],17),
        session=transport,sleeper=lambda _:None,synthetic=True)
    assert len(transport.calls)==17 and result['reserved_requests']==17
    assert result['outcomes'][-1]['status']=='budget_exhausted'
    assert sum(url.endswith('test.csv') for _,url,_ in transport.calls)==2
    assert json.loads(store.job(p['tasks'][0]['id'])['schema_json'])['metadata_ids']['uen'].startswith('c_b_')
    engine.dispose()


def test_resume_skips_completed_tasks_and_spent_poll_quota_before_another_http(tmp_path):
    store,config=setup(tmp_path);store.set_dataset('B',enabled=True,priority=1)
    engine,legacy,_=setup_db(tmp_path);p=plan(store,config);store.save_tasks(p);responses=[]
    for i,task in enumerate(p['tasks']):
        responses.extend([wire_meta(task),initiation()])
        if i==1:responses.extend([pending(),pending()])
        else:responses.extend([ready(),wire_meta(task),Response(200,payload(primary=task['code'],secondary=task['code']))])
    auth=authorization(store,p['tasks']);first=Transport(*responses)
    result=execute_batch(store,engine,legacy,config,auth,session=first,sleeper=lambda _:None,synthetic=True)
    assert [r['status'] for r in result['outcomes']]==['completed','waiting','completed']
    q=task_quality(store,p['tasks'][1]['id'])
    assert q['http_requests']==4 and q['poll_requests']==2 and q['csv_processed_rows'] is None
    empty=Transport();auth['mode']='resume'
    resumed=execute_batch(store,engine,legacy,config,auth,session=empty,sleeper=lambda _:None,synthetic=True)
    assert len(empty.calls)==0 and resumed['outcomes'][-1]['error_code']=='grant_poll_limit'
    assert store.job(p['tasks'][2]['id'])['status']=='completed'
    engine.dispose()


def test_independent_verification_plan_never_admits_or_confirms_a_candidate(tmp_path):
    store,config=setup(tmp_path);engine,legacy,_=setup_db(tmp_path)
    task=plan_selected(store,config,selections=['A:primary:23951'],max_tasks=1,request_budget=6)['tasks'][0]
    task['source_version']='2026-09-16T02:00:37+00:00';store.save_tasks({'tasks':[task]})
    ingest_csv(store,engine,legacy,config,task,payload(),observed_at=NOW,synthetic=True)
    with Session(engine) as s:
        service=ACRAService(s,legacy,allow_synthetic=True)
        identity=s.scalar(select(ACRACandidate.id))
        prep=service.verification_preparation(identity)
        assert prep==service.verification_preparation(identity)
        assert len(prep['tasks'])==7 and prep['company_id'] is None
        assert prep['network_requests']==0 and prep['requires_manual_admission']
        row=s.get(ACRACandidate,identity)
        assert row.industry_confirmation=='unknown' and row.production_confirmation=='unknown'
    engine.dispose()


def test_resume_preserves_initiated_schema_and_stops_before_poll_on_same_version_type_change(tmp_path):
    store,config=setup(tmp_path);engine,legacy,_=setup_db(tmp_path)
    p=plan_selected(store,config,selections=['A:secondary:23951'],max_tasks=1,request_budget=6)
    store.save_tasks(p);task=p['tasks'][0]
    auth=authorization(store,[task],6)
    execute_batch(store,engine,legacy,config,auth,
        session=Transport(wire_meta(task),initiation(),pending(),pending()),sleeper=lambda _:None,synthetic=True)
    prior_schema=store.job(task['id'])['schema_json']
    changed=json.loads(wire_meta(task).raw.read())
    changed['data']['columnMetadata']['metaMapping']['c_a_primary_ssic_code']['dataType']=99
    fresh=authorization(store,[task],5);fresh['mode']='resume'
    transport=Transport(Response(200,json.dumps(changed).encode()))
    result=execute_batch(store,engine,legacy,config,fresh,session=transport,sleeper=lambda _:None,synthetic=True)
    assert result['outcomes'][0]['error_code']=='source_version_or_schema_changed'
    assert len(transport.calls)==1 and store.job(task['id'])['schema_json']==prior_schema
    engine.dispose()


def test_old_journal_fingerprint_stays_idempotent_for_same_task(tmp_path):
    from verdantrock_leads.b2b_sources.acra.batch import signature
    store,config=setup(tmp_path);engine,legacy,_=setup_db(tmp_path)
    p=plan_selected(store,config,selections=['C:primary:23951'],max_tasks=1,request_budget=6)
    store.save_tasks(p);task=p['tasks'][0]
    ingest_csv(store,engine,legacy,config,task,payload(),observed_at=NOW,synthetic=True)
    row=store.changes()[0];dto=json.loads(row['dto_json'])
    fields=['raw_company_name','registration_status','primary_ssic_code','secondary_ssic_code',
            'primary_ssic_description','secondary_ssic_description']
    old=signature([row['uen'],row['dataset_id'],row['source_version'],{f:dto.get(f) for f in fields}])
    # Recreate the pre-5.2.7 format only inside the temporary synthetic store.
    with store.connect(write=True) as c:c.execute('UPDATE changes SET fingerprint=? WHERE id=?',(old,row['id']))
    repeated=ingest_csv(store,engine,legacy,config,task,payload(),observed_at=NOW,synthetic=True)
    assert repeated['new_candidates']==0 and len(store.changes())==1
    engine.dispose()
