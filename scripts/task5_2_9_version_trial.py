"""Fixed three-task authorization, one discovery/lock/run, and historical audit."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
from uuid import uuid4
import xml.etree.ElementTree as ET

from sqlalchemy import select
from sqlalchemy.orm import Session

from task5_acceptance import table_hashes, digest
from task5_2_live_acceptance import context, integrity, save_new
from task5_2_8_batch_trial import SCOPES, replay_hook
from verdantrock_leads.storage import make_engine
from verdantrock_leads.b2b_sources.acra import batch_executor
from verdantrock_leads.b2b_sources.acra.batch import BatchStore, load_batch_config, signature
from verdantrock_leads.b2b_sources.acra.batch_cli import backup
from verdantrock_leads.b2b_sources.acra.db import ACRACandidate
from verdantrock_leads.b2b_sources.acra.version_binding import (
    VersionAuthorization, authorize_versions, fixed_hash, execute_with_versions, version_result,
)

AUTH_PREFIX='acra_batch_task5_2_9_'
AUTH_REFERENCE=('Explicit Task5.2.9 authorization: B primary23951, A secondary23951, C primary23959; '
            'Local Company, nine non-personal fields. Discover current metadata once, bind fresh Scope Hash, '
            'then keep immutable versions. 18 total HTTP including discovery, 6 per task, 2 polls per task, '
            '2MiB per file/6MiB total, 20 rows per task/60 total. No retries, other scopes or paid APIs.')
PREFLIGHT_TESTS=Path('data/diagnostics/task5_2_9_preflight_tests.xml')
MINIMUM_TESTS=480
REQUIRE_B_DISABLED=True
INITIALIZE_STORE=True
EXTRA_PROTECTED=()

ROOT=Path('data/diagnostics')
BASE=ROOT/'task5_2_9_baseline.json'
GUARD=ROOT/'task5_2_9_claimed.json'
RESULT=ROOT/'task5_2_9_result.json'
FINAL=ROOT/'task5_2_9_integrity.json'
IMMUTABLE_CANDIDATE=('id','uen','created_at','review_id','company_id','industry_confirmation',
                     'production_confirmation','factory_confirmation','sales_approval')


def validate_scope(value):
    auth=VersionAuthorization.model_validate(value)
    actual=[(s.shard,s.dataset_id,s.side,s.code) for s in auth.selections]
    if (actual!=list(SCOPES) or auth.maximum_requests!=18 or auth.maximum_requests_per_task!=6
        or auth.maximum_polls_per_task!=2 or auth.maximum_download_bytes!=2097152
        or auth.maximum_records_per_task!=20 or auth.ssic_version!='2025'
        or auth.rule_version!='acra-batch-2026-10-13-v1'):
        raise ValueError('trial_scope')
    return auth


def candidate_snapshots(engine):
    with Session(engine) as s:
        return {c.id:dict(immutable=signature({k:getattr(c,k) for k in IMMUTABLE_CANDIDATE}),
            status=c.status,dto_hash=signature(json.loads(c.dto_json))) for c in s.scalars(select(ACRACandidate))}


def prepare():
    if BASE.exists() or GUARD.exists() or RESULT.exists():raise ValueError('trial_already_prepared')
    app,legacy,main,osm=context();config=load_batch_config('config');store=BatchStore(config.database)
    suite=ET.parse(PREFLIGHT_TESTS).getroot().find('testsuite')
    if suite is None or suite.get('failures')!='0' or suite.get('errors')!='0' or int(suite.get('tests'))<MINIMUM_TESTS:
        raise ValueError('preflight_tests_failed')
    checks={k:integrity(p) for k,p in [('central',main),('osm',osm),('tasks',store.path)]}
    if (any(c['integrity']!='ok' or c['foreign_key_errors'] for c in checks.values())
        or checks['central']['revision']!='0007' or checks['osm']['revision']!='osm0001'
        or checks['tasks']['revision'] not in {'acra_batch0001','acra_batch0002'}):raise ValueError('preflight_integrity')
    rows=table_hashes(main)
    if any(len(rows[k])!=v for k,v in dict(companies=5,provider_identifiers=38,field_evidence=33,
            review_queue=42,acra_candidates=3).items()) or len(table_hashes(osm)['osm_records'])!=27:
        raise ValueError('preflight_history')
    if not all(getattr(legacy.rights,k)=='permitted' for k in ('commercial_internal','b2b_prospecting','crm_storage','retention')):
        raise ValueError('preflight_rights')
    for shard,identity,_,_ in SCOPES:
        d=store.dataset(shard)
        if d['dataset_id']!=identity or d['origin']!='official_api' or d['synthetic']:
            raise ValueError('preflight_dataset_origin')
    if REQUIRE_B_DISABLED and store.dataset('B')['enabled']:raise ValueError('preflight_b_state')
    auth=dict(kind='acra_versions_v1',authorization_id=AUTH_PREFIX+str(uuid4()),
        execution_id=str(uuid4()),actor='Current human user',
        reference=AUTH_REFERENCE,
        issued_at=datetime.now(timezone.utc).isoformat(),
        selections=[dict(shard=shard,dataset_id=identity,side=side,code=code) for shard,identity,side,code in SCOPES],
        maximum_requests=18,maximum_requests_per_task=6,maximum_polls_per_task=2,
        maximum_download_bytes=2097152,maximum_records_per_task=20,ssic_version='2025',
        rule_version=config.rule_version,entity_type='Local Company',active_only=True)
    validate_scope(auth);auth_path=Path('data/authorizations')/(auth['authorization_id']+'.json')
    engine=make_engine(app.app.database_url)
    try: candidates=candidate_snapshots(engine)
    finally:engine.dispose()
    protected={str(p):digest(p) for p in [*Path('config').glob('*.yaml'),
        *Path('data/authorizations').glob('*.json'),*ROOT.glob('*.json'),*Path('.').glob('TASK*.md'),*EXTRA_PROTECTED]}
    baseline=dict(execution_id=auth['execution_id'],prepared_at=datetime.now(timezone.utc).isoformat(),
        authorization=auth,authorization_file=str(auth_path),fixed_hash=fixed_hash(validate_scope(auth)),
        checks=checks,central=rows,candidates=candidates,osm=table_hashes(osm),osm_file=digest(osm),
        tasks=table_hashes(store.path),protected_files=protected,
        backups=[backup(main),backup(osm),backup(store.path)],preflight_tests=int(suite.get('tests')))
    save_new(BASE,baseline);save_new(auth_path,auth)
    # Existing initialize performs an additional sidecar backup before Alembic.
    migration=(store.initialize() if INITIALIZE_STORE else dict(revision=checks['tasks']['revision'],migration_executed=False))
    authorize_versions(store,config,auth)
    return dict(stage='prepared',execution_id=auth['execution_id'],authorization_id=auth['authorization_id'],
        fixed_hash=baseline['fixed_hash'],checks=checks,backups=baseline['backups'],migration=migration,network_requests=0)


def verify(*,persist=False):
    app,_,main,osm=context();store=BatchStore(load_batch_config('config').database)
    before=json.loads(BASE.read_text(encoding='utf-8'));current=table_hashes(main);tasks=table_hashes(store.path)
    engine=make_engine(app.app.database_url)
    try: candidates=candidate_snapshots(engine)
    finally:engine.dispose()
    changed=[identity for identity,value in before['candidates'].items()
        if candidates.get(identity,{}).get('dto_hash')!=value['dto_hash']]
    checks={k:integrity(p) for k,p in [('central',main),('osm',osm),('tasks',store.path)]}
    mutable={'acra_candidates','acra_observations','acra_actions','review_queue'}
    result=dict(old_central_history_preserved=all(all(h in current.get(k,[]) for h in rows)
        for k,rows in before['central'].items() if k!='acra_candidates'),
        old_candidate_identity_and_human_flags_preserved=all(identity in candidates and candidates[identity]['immutable']==v['immutable']
            for identity,v in before['candidates'].items()),
        unrelated_tables_exact=all(current[k]==rows for k,rows in before['central'].items() if k not in mutable),
        old_task_history_preserved=all(all(h in tasks.get(k,[]) for h in rows)
            for k,rows in before['tasks'].items() if k not in {'datasets','record_states'}),
        old_dataset_ids_preserved=len(tasks['datasets'])>=len(before['tasks']['datasets']),
        osm_rows_exact=table_hashes(osm)==before['osm'],osm_file_exact=digest(osm)==before['osm_file'],
        protected_files_exact=all(Path(p).is_file() and digest(p)==h for p,h in before['protected_files'].items()),
        authorization_exact=json.loads(Path(before['authorization_file']).read_text())==before['authorization'],
        checks=checks,changed_old_candidate_dtos=changed,
        central_counts={k:len(v) for k,v in current.items()},task_counts={k:len(v) for k,v in tasks.items()},
        central_additions={k:len(v)-len(before['central'].get(k,[])) for k,v in current.items()},
        task_additions={k:len(v)-len(before['tasks'].get(k,[])) for k,v in tasks.items()})
    if (not all(v for k,v in result.items() if k.endswith('_preserved') or k.endswith('_exact'))
        or any(c['integrity']!='ok' or c['foreign_key_errors'] for c in checks.values())
        or checks['tasks']['revision']!='acra_batch0002'):
        raise ValueError('historical_integrity_failed')
    if persist:save_new(FINAL,result)
    return result


def execute():
    from verdantrock_leads.multi_source.types import ProviderError
    raise ProviderError('worker_execution_required')
    if GUARD.exists() or RESULT.exists():raise ValueError('trial_already_claimed')
    verify();before=json.loads(BASE.read_text(encoding='utf-8'));auth=before['authorization'];validate_scope(auth)
    save_new(GUARD,dict(execution_id=auth['execution_id'],authorization_id=auth['authorization_id'],claimed_at=datetime.now(timezone.utc).isoformat()))
    app,legacy,_,_=context();config=load_batch_config('config');store=BatchStore(config.database)
    engine=make_engine(app.app.database_url);original=batch_executor.ingest_csv;replay={}
    batch_executor.ingest_csv=replay_hook(original,replay)
    result=dict(started_at=datetime.now(timezone.utc).isoformat())
    try:
        result.update(execute_with_versions(store,engine,legacy,config,auth))
    except (Exception,KeyboardInterrupt):
        result.update(version_result(store,auth['authorization_id']))
        result.update(error_code='local_processing_or_cancellation')
    finally:
        batch_executor.ingest_csv=original;engine.dispose()
    result.update(replay=replay,ended_at=datetime.now(timezone.utc).isoformat(),
        no_raw_csv_or_signed_url_persisted=True)
    save_new(RESULT,result)
    verification=verify(persist=True)
    return dict(execution_id=auth['execution_id'],authorization_id=auth['authorization_id'],phase=result['phase'],
        error_code=result['error_code'],scope_hash=result['scope_hash'],network_requests=result['network_requests'],
        poll_count=result['poll_count'],file_bytes=result['file_bytes'],qualities=result['qualities'],
        replay=replay,verification=verification)


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('stage',choices=['prepare','execute','verify']);args=parser.parse_args()
    try:
        output=prepare() if args.stage=='prepare' else execute() if args.stage=='execute' else verify()
        print(json.dumps(output,ensure_ascii=False,indent=2))
    except (ValueError,OSError):
        print(json.dumps({'status':'stopped','error_code':'trial_preflight_or_integrity_failed'}));raise SystemExit(2)
