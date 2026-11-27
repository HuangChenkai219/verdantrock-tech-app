"""ACRA expansion uses isolated databases and synthetic HTTP only."""
import csv
import json
from datetime import datetime, timezone, timedelta
from io import StringIO
from pathlib import Path

import pytest
from sqlalchemy import select, func
from sqlalchemy.orm import Session

from verdantrock_leads.b2b_sources.acra.batch import (
    BatchStore, load_batch_config, plan_batch, ingest_csv, review_summary,
)
from verdantrock_leads.b2b_sources.acra.filtered_download import CANDIDATE_COLUMNS
from verdantrock_leads.b2b_sources.acra.db import ACRACandidate
from test_task5_2_acra_service import setup_db

A = 'd_8575e84912df3c28995b8e6e0e05205a'
C = 'd_c0650f23e94c42e7a20921f4c5b75c24'
NOW = datetime(2026,10,13,tzinfo=timezone.utc)


def catalog(tmp_path, database='batch.sqlite3'):
    store = BatchStore(tmp_path/database)
    store.initialize()
    store.import_catalog([
        {'dataset_id':C,'shard':'C','name':"ACRA Information on Corporate Entities ('C')",'source_version':'2026-09-16T10:00:37+08:00'},
        {'dataset_id':A,'shard':'A','name':"ACRA Information on Corporate Entities ('A')",'source_version':None},
    ], source='official_page', synthetic=True)
    store.set_dataset('C', enabled=True, priority=1)
    store.set_dataset('A', enabled=True, priority=2)
    return store, load_batch_config('config')


def payload(*,uen='202612345A',primary='23951',secondary='',status='Live Company',name='SYNTHETIC CONCRETE PTE LTD'):
    stream=StringIO(newline=''); w=csv.writer(stream)
    w.writerow(CANDIDATE_COLUMNS.values())
    w.writerow([uen,name,'Local Company',status,'2026-01-02',primary,
                'PRODUCTION AND SUPPLY OF CONCRETE AND RELATED PRODUCTS',secondary,''])
    return stream.getvalue().encode()


def test_explicit_plan_combinations_are_stable_and_dry_run_leaves_database_unchanged(tmp_path):
    store,config=catalog(tmp_path)
    before=store.path.read_bytes()
    plan=plan_batch(store,config,shards=['A','C'],codes=['23951','23959'],sides=['primary','secondary'],max_tasks=8,request_budget=48)
    assert len(plan['tasks'])==8 and len({t['id'] for t in plan['tasks']})==8
    assert store.path.read_bytes()==before and plan['network_requests']==0
    assert all(t['body']['filters'][0]['type']=='EQ' for t in plan['tasks'])
    assert {t['side'] for t in plan['tasks']}=={'primary','secondary'}
    again=plan_batch(store,config,shards=['C','A'],codes=['23959','23951'],sides=['secondary','primary'],max_tasks=8,request_budget=48)
    assert sorted(t['id'] for t in again['tasks'])==sorted(t['id'] for t in plan['tasks'])
    with pytest.raises(ValueError,match='task_limit'):
        plan_batch(store,config,shards=['A','C'],codes=['23951','23959'],sides=['primary','secondary'],max_tasks=2,request_budget=6)


def test_discovery_validates_official_collection_and_never_enables_or_downloads_new_shard(tmp_path):
    store,_=catalog(tmp_path)
    wire={'data':{'collectionMetadata':{'collectionId':'2','name':'ACRA Information on Corporate Entities'},
                  'datasetMetadata':[{'datasetId':A,'name':"ACRA Information on Corporate Entities ('A')",'format':'CSV','lastUpdatedAt':'2026-09-16T00:00:00Z'}]}}
    store.discover(wire, synthetic=True)
    assert store.dataset('A')['source_version']=='2026-09-16T00:00:00+00:00'
    assert store.dataset('C')['status']=='not_in_latest_catalog'
    assert store.jobs()==[]
    wire['data']['collectionMetadata']['collectionId']='1'
    with pytest.raises(ValueError,match='collection_scope'):store.discover(wire,synthetic=True)


def test_job_deduplication_and_version_increment_do_not_recreate_completed_scope(tmp_path):
    store,config=catalog(tmp_path)
    p=plan_batch(store,config,shards=['C'],codes=['23951'],sides=['primary'],max_tasks=1,request_budget=6)
    task=p['tasks'][0];store.save_tasks(p)
    store.set_job(task['id'],status='completed',resolved_version=task['source_version'])
    same=plan_batch(store,config,shards=['C'],codes=['23951'],sides=['primary'],max_tasks=1,request_budget=6)
    assert same['tasks'][0]['status']=='skip_unchanged'
    store.import_catalog([{'dataset_id':C,'shard':'C','name':"ACRA Information on Corporate Entities ('C')",'source_version':'2026-10-16T00:00:00+00:00'}],source='official_api',synthetic=True)
    changed=plan_batch(store,config,shards=['C'],codes=['23951'],sides=['primary'],max_tasks=1,request_budget=6)
    assert changed['tasks'][0]['id']!=task['id']


def test_same_uen_across_shards_and_sides_keeps_one_candidate_multiple_links(tmp_path):
    store,batch_config=catalog(tmp_path);engine,legacy,_=setup_db(tmp_path)
    p=plan_batch(store,batch_config,shards=['C','A'],codes=['23951'],sides=['primary','secondary'],max_tasks=4,request_budget=24)
    store.save_tasks(p)
    for task in p['tasks']:
        task['source_version']='2026-09-16T10:00:37+08:00'
        result=ingest_csv(store,engine,legacy,batch_config,task,payload(secondary='23951'),observed_at=NOW,synthetic=True)
        assert result['active_candidates']==1
    with Session(engine) as s:assert s.scalar(select(func.count()).select_from(ACRACandidate))==1
    assert len(store.links())==4
    engine.dispose()


def test_incremental_changes_keep_prior_observations_and_manual_confirmation(tmp_path):
    store,conf=catalog(tmp_path);engine,legacy,_=setup_db(tmp_path)
    task=plan_batch(store,conf,shards=['C'],codes=['23951'],sides=['primary'],max_tasks=1,request_budget=6)['tasks'][0]
    store.save_tasks({'tasks':[task]})
    first=ingest_csv(store,engine,legacy,conf,task,payload(),observed_at=NOW,synthetic=True)
    again=ingest_csv(store,engine,legacy,conf,task,payload(),observed_at=NOW,synthetic=True)
    assert first['new_candidates']==1 and again['same_source_duplicates']==1
    task['source_version']='2026-10-16T00:00:00+00:00'
    update=ingest_csv(store,engine,legacy,conf,task,payload(name='SYNTHETIC UPDATED PTE LTD'),observed_at=NOW+timedelta(days=10),synthetic=True)
    assert update['updated_candidates']==1
    inactive=ingest_csv(store,engine,legacy,conf,task,payload(status='Struck Off'),observed_at=NOW+timedelta(days=11),synthetic=True)
    assert inactive['inactive_records']==1 and inactive['status_changes']==1
    assert len(store.changes())==3
    with Session(engine) as s:
        row=s.scalar(select(ACRACandidate));assert row.production_confirmation=='unknown' and row.sales_approval=='pending'
        assert row.status=='needs_recheck'
    engine.dispose()


def test_registered_code_is_not_disproved_by_free_text_and_never_confirms_production():
    summary=review_summary('23951','PRODUCTION AND SUPPLY OF CONCRETE AND RELATED PRODUCTS',load_batch_config('config'))
    assert summary['registered_industry_candidate'] is True
    assert summary['lexical_support'] is False and summary['production_confirmation']=='unknown'
    missing=review_summary('23951',None,load_batch_config('config'))
    assert missing['description_status']=='missing'


def test_unauthorized_batch_and_old_task_authorizations_are_rejected(tmp_path):
    from verdantrock_leads.b2b_sources.acra.batch_executor import execute_batch
    from verdantrock_leads.multi_source.types import ProviderError
    from verdantrock_leads.worker.acra_provider import OfflineAcraTransport

    store,conf=catalog(tmp_path);engine,legacy,_=setup_db(tmp_path)
    old={'authorization_id':'task5_2_4_old'}
    with pytest.raises(ProviderError,match='worker_execution_required'):
        execute_batch(store,engine,legacy,conf,old,session=None)
    fixture=OfflineAcraTransport([])
    with pytest.raises(ValueError,match='authorization'):
        execute_batch(store,engine,legacy,conf,old,session=fixture,synthetic=True)
    assert store.calls()==fixture.calls==[]
    engine.dispose()


@pytest.mark.parametrize('version,code,allowed',[('2020','23994',True),('2025','23994',False),('2025','23999',True)])
def test_ssic_versions_do_not_conflate_precast_with_asphalt(tmp_path,version,code,allowed):
    store,conf=catalog(tmp_path)
    if allowed:
        p=plan_batch(store,conf,shards=['C'],codes=[code],sides=['primary'],max_tasks=1,request_budget=6,ssic_version=version)
        assert p['tasks'][0]['ssic_version']==version
    else:
        with pytest.raises(ValueError,match='explicit_selection'):
            plan_batch(store,conf,shards=['C'],codes=[code],sides=['primary'],max_tasks=1,request_budget=6,ssic_version=version)


def test_constructor_and_retail_codes_are_not_selectable_manufacturer_jobs(tmp_path):
    store,conf=catalog(tmp_path)
    with pytest.raises(ValueError):plan_batch(store,conf,shards=['C'],codes=['41001'],sides=['primary'],max_tasks=1,request_budget=6)


def test_replaced_official_dataset_id_is_retained_but_never_auto_enabled(tmp_path):
    store,_=catalog(tmp_path);replacement='d_'+'b'*32
    store.import_catalog([{'dataset_id':replacement,'shard':'A','name':"ACRA Information on Corporate Entities ('A')",'source_version':None}],source='official_api',synthetic=True)
    assert store.dataset(A)['status']=='retired'
    assert store.dataset('A')['dataset_id']==replacement and store.dataset('A')['enabled']==0


def test_schema_incompatible_new_version_invalidates_verified_structure(tmp_path):
    store,conf=catalog(tmp_path)
    with store.connect(write=True) as c:c.execute("UPDATE datasets SET schema_json='{}',schema_hash='old' WHERE shard='C'")
    store.import_catalog([{'dataset_id':C,'shard':'C','name':"ACRA Information on Corporate Entities ('C')",'source_version':'2026-10-16T00:00:00Z'}],source='official_api',synthetic=True)
    assert store.dataset('C')['schema_json'] is None
    with store.connect() as c:assert c.execute('SELECT count(*) FROM schema_history').fetchone()[0]==1


def test_extra_private_csv_columns_fail_before_any_candidate_is_written(tmp_path):
    store,conf=catalog(tmp_path);engine,legacy,_=setup_db(tmp_path)
    task=plan_batch(store,conf,shards=['C'],codes=['23951'],sides=['primary'],max_tasks=1,request_budget=6)['tasks'][0]
    with pytest.raises(ValueError,match='unsafe_projection'):
        ingest_csv(store,engine,legacy,conf,task,payload().replace(b'secondary_ssic_description',b'secondary_ssic_description,officer_name'),observed_at=NOW,synthetic=True)
    with Session(engine) as s:assert s.scalar(select(func.count()).select_from(ACRACandidate))==0
    engine.dispose()


def test_newer_publication_cannot_be_overwritten_by_older_observation(tmp_path):
    store,conf=catalog(tmp_path);engine,legacy,_=setup_db(tmp_path)
    task=plan_batch(store,conf,shards=['C'],codes=['23951'],sides=['primary'],max_tasks=1,request_budget=6)['tasks'][0]
    task['source_version']='2026-10-16T00:00:00+00:00';store.save_tasks({'tasks':[task]})
    ingest_csv(store,engine,legacy,conf,task,payload(name='SYNTHETIC LATEST LTD'),observed_at=NOW+timedelta(days=4),synthetic=True)
    task['source_version']='2026-09-16T00:00:00+00:00'
    ingest_csv(store,engine,legacy,conf,task,payload(name='SYNTHETIC OLD LTD'),observed_at=NOW+timedelta(days=5),synthetic=True)
    with Session(engine) as s:
        assert 'LATEST' in json.loads(s.scalar(select(ACRACandidate)).dto_json)['raw_company_name']
    engine.dispose()


def test_human_confirmation_is_counted_separately_from_candidate_admission(tmp_path):
    store,conf=catalog(tmp_path);engine,legacy,_=setup_db(tmp_path)
    task=plan_batch(store,conf,shards=['C'],codes=['23951'],sides=['primary'],max_tasks=1,request_budget=6)['tasks'][0]
    store.save_tasks({'tasks':[task]})
    ingest_csv(store,engine,legacy,conf,task,payload(),observed_at=NOW,synthetic=True)
    # Explicit synthetic review state; not an actual operator/business label.
    with Session(engine) as s,s.begin():
        row=s.scalar(select(ACRACandidate));row.industry_confirmation='confirmed'
        row.production_confirmation='confirmed'
        assert row.status=='staged'
    stats=ingest_csv(store,engine,legacy,conf,task,payload(),observed_at=NOW,synthetic=True)
    assert stats['industry_confirmed']==stats['production_confirmed']==1
    assert stats['needs_review']==1 and stats['sales_eligible']==0
    assert stats['new_candidates']==0
    engine.dispose()


def test_saved_unchanged_plan_cannot_reopen_completed_unknown_version_task(tmp_path):
    from verdantrock_leads.b2b_sources.acra.batch_executor import claim_job
    from types import SimpleNamespace
    store,conf=catalog(tmp_path)
    first=plan_batch(store,conf,shards=['A'],codes=['23951'],sides=['primary'],max_tasks=1,request_budget=6)
    store.save_tasks(first)
    actual='2026-09-16T00:00:00+00:00'
    store.set_job(first['tasks'][0]['id'],status='completed',resolved_version=actual)
    store.import_catalog([{'dataset_id':first['tasks'][0]['dataset_id'],'shard':'A',
        'name':"ACRA Information on Corporate Entities ('A')",'source_version':actual}],source='official_api',synthetic=True)
    again=plan_batch(store,conf,shards=['A'],codes=['23951'],sides=['primary'],max_tasks=1,request_budget=6)
    assert again['tasks'][0]['id']!=first['tasks'][0]['id']
    assert again['tasks'][0]['status']=='skip_unchanged'
    store.save_tasks(again)
    with pytest.raises(ValueError,match='already_observed'):
        claim_job(store,again['tasks'][0]['id'],SimpleNamespace(mode='execute',authorization_id='offline_test'))
    assert store.calls()==[]
