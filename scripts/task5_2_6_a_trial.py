"""One newly authorized A trial; existing batch executor and RAM-only replay.

prepare/verify never request network. execute is durably single-shot; no raw CSV,
signed URL, headers, keys or untrusted response body enters diagnostic files.
"""
from __future__ import annotations

import argparse
from datetime import datetime,timezone
import json
from pathlib import Path
from uuid import uuid4
import xml.etree.ElementTree as ET
import yaml

from task5_acceptance import table_hashes,digest
from task5_2_live_acceptance import context,integrity,save_new
from verdantrock_leads.storage import make_engine
from verdantrock_leads.b2b_sources.acra.batch import BatchStore,load_batch_config,plan_batch
from verdantrock_leads.b2b_sources.acra.batch_cli import backup
from verdantrock_leads.b2b_sources.acra import batch_executor
from verdantrock_leads.b2b_sources.acra.filtered_transport import FilteredDownloadError,FilteredDownloadClient,download_body
from verdantrock_leads.b2b_sources.acra.batch import hash_task_scope

ROOT=Path('data/diagnostics')
BASE=ROOT/'task5_2_6_baseline.json'
GUARD=ROOT/'task5_2_6_claimed.json'
RESULT=ROOT/'task5_2_6_result.json'
FINAL=ROOT/'task5_2_6_integrity.json'
A='d_8575e84912df3c28995b8e6e0e05205a'


def validate_plan(plan):
    if len(plan['tasks'])!=1:raise ValueError('trial_scope')
    task=plan['tasks'][0]
    if (task['dataset_id']!=A or task['shard']!='A' or task['code']!='23951'
        or task['side']!='primary' or task['entity_type']!='Local Company'
        or task['ssic_version']!='2025' or task['max_download_bytes']!=2097152
        or task['max_records']!=20 or task['maximum_polls']!=2
        or plan['maximum_requests']!=7 or not plan['within_budget']
        or task['body']!=download_body() or not task['active_only']
        or plan['scope_hash']!=hash_task_scope(plan['tasks'],include_discovery=True)):
        raise ValueError('trial_scope')


def prepare():
    if BASE.exists() or GUARD.exists():raise ValueError('trial_already_prepared')
    app,legacy,main,osm=context();config=load_batch_config('config');store=BatchStore(config.database)
    if not all(getattr(legacy.rights,key)=='permitted' for key in ('commercial_internal','b2b_prospecting','crm_storage','retention')):
        raise ValueError('preflight_rights')
    tests=ET.parse(ROOT/'task5_2_6_preflight_tests.xml').getroot().find('testsuite')
    if tests is None or tests.get('failures')!='0' or tests.get('errors')!='0':raise ValueError('preflight_tests_failed')
    checks={key:integrity(path) for key,path in [('central',main),('osm',osm),('tasks',store.path)]}
    if any(c['integrity']!='ok' or c['foreign_key_errors'] for c in checks.values()):raise ValueError('preflight_integrity')
    if [checks[k]['revision'] for k in ('central','osm','tasks')]!=['0007','osm0001','acra_batch0001']:
        raise ValueError('preflight_revision')
    rows=table_hashes(main)
    required={'companies':5,'provider_identifiers':38,'field_evidence':33,'review_queue':41,'acra_candidates':2}
    if any(len(rows[k])!=v for k,v in required.items()):raise ValueError('preflight_history')
    if len(table_hashes(osm)['osm_records'])!=27:raise ValueError('preflight_history')
    client=FilteredDownloadClient(reserve=lambda *_:None,finish=lambda *_:None,dataset_id=A)
    if client.base!=f'https://api-open.data.gov.sg/v1/public/api/datasets/{A}':raise ValueError('preflight_endpoint')
    dataset=store.dataset('A')
    if dataset['dataset_id']!=A or dataset['origin']!='official_page' or dataset['synthetic']:
        raise ValueError('preflight_dataset_origin')
    plan=plan_batch(store,config,shards=['A'],codes=['23951'],sides=['primary'],max_tasks=1,request_budget=7,include_discovery=True)
    validate_plan(plan)
    prior=json.loads((ROOT/'task5_2_5_pilot_dry_run.json').read_text(encoding='utf-8'))
    if plan['scope_hash']!=prior['scope_hash']:raise ValueError('preflight_scope_changed')
    identity=str(uuid4());auth_id='acra_batch_task5_2_6_'+str(uuid4())
    grant=dict(kind='acra_batch_v1',authorization_id=auth_id,actor='Current human user',
        reference='Explicit Task5.2.6 user authorization: A only, primary 23951 AND Local Company; <=7 HTTP, <=2 polls, <=2MiB, first20; stage and local idempotent replay. No retry, other shards, APIs or paid services.',
        issued_at=datetime.now(timezone.utc).isoformat(),scope_hash=plan['scope_hash'],task_ids=[plan['tasks'][0]['id']],
        maximum_requests=7,maximum_polls_per_task=2,mode='execute',include_discovery=True)
    auth_path=Path('data/authorizations')/(auth_id+'.json')
    protected={str(p):digest(p) for p in [*Path('config').glob('*.yaml'),*Path('data/authorizations').glob('*.json'),
        *ROOT.glob('task5_2_4*.json'),*ROOT.glob('task5_2_5*.json'),*Path('.').glob('TASK5_2_4*_REPORT.md'),*Path('.').glob('TASK5_2_5*.md')]}
    baseline=dict(execution_id=identity,prepared_at=datetime.now(timezone.utc).isoformat(),plan=plan,authorization=grant,
        authorization_file=str(auth_path),checks=checks,central=rows,osm=table_hashes(osm),osm_file=digest(osm),
        tasks=table_hashes(store.path),protected_files=protected,
        backups=[backup(main),backup(osm),backup(store.path)],preflight_tests=int(tests.get('tests')))
    save_new(BASE,baseline);save_new(auth_path,grant)
    store.save_tasks(plan)
    return dict(stage='prepared',execution_id=identity,authorization_id=auth_id,scope_hash=plan['scope_hash'],
        task_id=plan['tasks'][0]['id'],checks=checks,backups=baseline['backups'],network_requests=0)


def verify(persist=False):
    _,_,main,osm=context();config=load_batch_config('config');store=BatchStore(config.database)
    before=json.loads(BASE.read_text(encoding='utf-8'));current=table_hashes(main)
    mutable={'acra_candidates','acra_observations','review_queue','acra_actions'}
    old_rows=all(all(row in current.get(table,[]) for row in rows) for table,rows in before['central'].items())
    unrelated=all(current.get(table)==rows for table,rows in before['central'].items() if table not in mutable)
    old_tasks=table_hashes(store.path)
    kept_tasks=all(all(row in old_tasks.get(table,[]) for row in rows) for table,rows in before['tasks'].items() if table!='datasets')
    # Catalog timestamps/schema may change through the authorized collection call;
    # prior IDs remain, as do historical jobs, grants, observations and calls.
    with store.connect() as connection:
        ids={row[0] for row in connection.execute('SELECT dataset_id FROM datasets')}
    seed=yaml.safe_load((Path('config')/'acra_batch_catalog.yaml').read_text(encoding='utf-8'))
    old_ids={row['dataset_id'] for row in seed['datasets']}
    checks={key:integrity(path) for key,path in [('central',main),('osm',osm),('tasks',store.path)]}
    result=dict(old_central_rows_exactly_preserved=old_rows,unrelated_tables_exact=unrelated,
        old_task_history_exact=kept_tasks,old_dataset_ids_preserved=old_ids<=ids,
        osm_rows_exact=table_hashes(osm)==before['osm'],osm_file_exact=digest(osm)==before['osm_file'],
        protected_files_exact=all(Path(p).is_file() and digest(p)==value for p,value in before['protected_files'].items()),
        authorization_exact=json.loads(Path(before['authorization_file']).read_text())==before['authorization'],
        checks=checks,central_counts={k:len(v) for k,v in current.items()},
        additions={k:len(current[k])-len(before['central'][k]) for k in mutable})
    if (not all(result[k] for k in result if k.endswith('_exact') or k.endswith('_preserved'))
        or any(c['integrity']!='ok' or c['foreign_key_errors'] for c in checks.values())):raise ValueError('historical_integrity_failed')
    if persist:save_new(FINAL,result)
    return result


def replay_hook(original,audit):
    def ingest(store,engine,*args,**kwargs):
        first=original(store,engine,*args,**kwargs)
        before=table_hashes(Path(engine.url.database))
        repeated=original(store,engine,*args,**kwargs)
        audit.update(new_candidates=repeated['new_candidates'],new_reviews=repeated['new_reviews'],
            same_source_duplicates=repeated['same_source_duplicates'],
            database_rows_exact=before==table_hashes(Path(engine.url.database)),extra_http_requests=0)
        if repeated['new_candidates'] or repeated['new_reviews'] or not audit['database_rows_exact']:
            raise ValueError('replay_not_idempotent')
        return first
    return ingest


def execute():
    from verdantrock_leads.multi_source.types import ProviderError
    raise ProviderError('worker_execution_required')
    if GUARD.exists() or RESULT.exists():raise ValueError('trial_already_claimed')
    verify();baseline=json.loads(BASE.read_text(encoding='utf-8'));validate_plan(baseline['plan'])
    app,legacy,main,_=context();config=load_batch_config('config');store=BatchStore(config.database)
    if store.job(baseline['plan']['tasks'][0]['id'])['status']!='planned':raise ValueError('trial_job_state')
    save_new(GUARD,dict(execution_id=baseline['execution_id'],authorization_id=baseline['authorization']['authorization_id'],
        claimed_at=datetime.now(timezone.utc).isoformat()))
    engine=make_engine(app.app.database_url);replay={};original=batch_executor.ingest_csv
    batch_executor.ingest_csv=replay_hook(original,replay)
    result=dict(execution_id=baseline['execution_id'],started_at=datetime.now(timezone.utc).isoformat(),synthetic=False)
    try:
        result.update(batch_executor.execute_batch(store,engine,legacy,config,baseline['authorization']))
    except FilteredDownloadError as error:
        result.update(status='failed',error_code=error.code,diagnostic=error.diagnostic)
    except KeyboardInterrupt:result.update(status='cancelled',error_code='cancelled')
    except Exception:result.update(status='failed',error_code='local_validation_or_processing_error')
    finally:
        batch_executor.ingest_csv=original;engine.dispose()
    calls=[r for r in store.calls() if r['grant_id']==baseline['authorization']['authorization_id']]
    job=store.job(baseline['plan']['tasks'][0]['id'])
    result.update(authorization_id=baseline['authorization']['authorization_id'],task_id=job['id'],
        job_status=job['status'],job_error_code=job['error_code'],generation_status=job['generation_status'],
        source_version=job['resolved_version'],schema=json.loads(job['schema_json']) if job['schema_json'] else None,
        statistics=json.loads(job['statistics_json']),calls=calls,network_requests=sum(r['status']!='reserved' for r in calls),
        reserved_requests=len(calls),poll_count=sum(r['operation']=='poll_download' for r in calls),
        replay=replay,cost_estimate_usd='0',ended_at=datetime.now(timezone.utc).isoformat(),
        no_raw_csv_or_signed_url_persisted=True)
    save_new(RESULT,result)
    verification=verify(persist=True)
    return dict(**result,verification=verification)


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('stage',choices=['prepare','execute','verify']);args=parser.parse_args()
    try:
        result=prepare() if args.stage=='prepare' else execute() if args.stage=='execute' else verify()
        print(json.dumps(result,ensure_ascii=False,indent=2))
    except (ValueError,OSError):
        print(json.dumps({'status':'stopped','error_code':'trial_preflight_or_integrity_failed'}));raise SystemExit(2)
