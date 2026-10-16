"""CLI for explicit offline plans and newly authorized batch/resume operations."""
from __future__ import annotations

from datetime import datetime,timezone
import json
from pathlib import Path
import sqlite3
from uuid import uuid4

from sqlalchemy.orm import Session
from sqlalchemy import select,create_engine
import yaml

from ...storage import make_engine
from ...multi_source.service import database_path
from .batch import BatchStore,load_batch_config,plan_batch,review_summary,encoded,signature,normalize_version
from .batch_executor import execute_batch
from .db import ACRACandidate
from .models import ACRAEnterprise
from .batch_planning import plan_selected
from .batch_quality import task_quality


def add_batch_commands(commands):
    p=commands.add_parser('batch',help='Offline catalog/plan; explicit new authorization for networking')
    sub=p.add_subparsers(dest='batch_action',required=True)
    for name in ('init','catalog','status','quality'):sub.add_parser(name)
    p=sub.add_parser('set-dataset');p.add_argument('--shard',required=True)
    p.add_argument('--enabled',choices=['true','false'],required=True);p.add_argument('--priority',type=int,default=10)
    for name in ('plan','save-plan'):
        p=sub.add_parser(name);p.add_argument('--shards',nargs='+',required=True);p.add_argument('--codes',nargs='+',required=True)
        p.add_argument('--sides',nargs='+',choices=['primary','secondary'],required=True)
        p.add_argument('--max-tasks',type=int,required=True);p.add_argument('--request-budget',type=int,required=True)
        p.add_argument('--ssic-version',choices=['2020','2025']);p.add_argument('--include-discovery',action='store_true')
        p.add_argument('--output');p.add_argument('--dry-run',action='store_true')
    for name in ('plan-selected','save-selected'):
        p=sub.add_parser(name);p.add_argument('--select',dest='selections',action='append',required=True,
            help='SHARD:primary|secondary:SSIC; repeat for explicitly selected tasks')
        p.add_argument('--max-tasks',type=int,required=True);p.add_argument('--request-budget',type=int,required=True)
        p.add_argument('--ssic-version',choices=['2020','2025']);p.add_argument('--include-discovery',action='store_true')
        p.add_argument('--output');p.add_argument('--dry-run',action='store_true')
    for name in ('execute','discover'):
        p=sub.add_parser(name);p.add_argument('--authorization-file',required=True)
    p=sub.add_parser('review-summary');p.add_argument('--id',required=True)


def backup(path: Path) -> str:
    dest=path.parent/'backups'/f'acra_batch_before_{uuid4()}_{path.name}';dest.parent.mkdir(parents=True,exist_ok=True)
    with dest.open('xb'):pass
    with sqlite3.connect(path.resolve().as_uri()+'?mode=ro',uri=True) as source,sqlite3.connect(dest) as target:
        source.backup(target)
        if target.execute('PRAGMA integrity_check').fetchone()[0]!='ok':raise ValueError('backup_integrity')
    return str(dest)


def seed_catalog(store,config_directory,config):
    seed=yaml.safe_load((Path(config_directory)/'acra_batch_catalog.yaml').read_text(encoding='utf-8'))
    if seed['source_url']!='https://data.gov.sg/collections/2/view':raise ValueError('catalog_source')
    store.import_catalog(seed['datasets'],source='official_page')
    for shard in ('C','A'):store.set_dataset(shard,enabled=True,priority=1 if shard=='C' else 2)
    # Reuse actual Task5.2.4 evidence, not synthetic API results or guessed IDs.
    proof=Path('data/diagnostics/task5_2_4_slot4_result.json')
    if proof.is_file():
        evidence=json.loads(proof.read_text(encoding='utf-8'))
        if evidence.get('status')=='completed' and evidence.get('csv_validation',{}).get('sample_both_filters_validated'):
            dataset=store.dataset('C')
            columns={k:v['meta_mapping_name'] for k,v in evidence['metadata_columns'].items()}
            schema=dict(dataset_id=dataset['dataset_id'],source_version=normalize_version(evidence['source_release_at']),columns=columns,
                        metadata_ids={k:v['metadata_id'] for k,v in evidence['metadata_columns'].items()})
            with store.connect(write=True) as c:c.execute("UPDATE datasets SET schema_json=?,schema_hash=?,status='schema_checked',last_successful_sync=? WHERE shard='C'",
                (encoded(schema),signature(schema),evidence['ended_at']))
            tasks=plan_batch(store,config,shards=['C'],codes=['23951'],sides=['primary'],max_tasks=1,request_budget=6)
            store.save_tasks(tasks)
            store.set_job(tasks['tasks'][0]['id'],status='completed',resolved_version=normalize_version(evidence['source_release_at']),
                last_success_at=evidence['ended_at'],statistics_json=encoded({'historical_task5_2_4_reference':True,'http_requests':0,
                    'file_bytes':evidence['download_bytes'],'csv_records':evidence['records_received'],'active_candidates':evidence['legal_candidates']}))


def handle_batch(args,app,legacy) -> dict:
    config=load_batch_config(args.config_dir);store=BatchStore(config.database);main=database_path(app)
    if store.path.resolve()==main.resolve():raise ValueError('batch_database_path_conflict')
    action=args.batch_action
    if action=='init':
        if store.path.exists():return store.initialize()
        backups=[backup(main)] if main.is_file() else []
        result=store.initialize();seed_catalog(store,args.config_dir,config);result['backups']=backups;return result
    if action=='catalog':return dict(network_requests=0,datasets=store.datasets(),automatic_download=False)
    if action=='set-dataset':
        backup(store.path);store.set_dataset(args.shard,enabled=args.enabled=='true',priority=args.priority)
        return dict(network_requests=0,dataset=store.dataset(args.shard))
    if action in {'plan','save-plan'}:
        result=plan_batch(store,config,shards=args.shards,codes=args.codes,sides=args.sides,
            max_tasks=args.max_tasks,request_budget=args.request_budget,ssic_version=args.ssic_version,include_discovery=args.include_discovery)
        if action=='save-plan' and not args.dry_run:
            backup(store.path);store.save_tasks(result);result['mode']='saved_offline_plan'
        if args.output:
            with Path(args.output).open('x',encoding='utf-8') as file:json.dump(result,file,ensure_ascii=False,indent=2)
        return result
    if action in {'plan-selected','save-selected'}:
        result=plan_selected(store,config,selections=args.selections,max_tasks=args.max_tasks,
            request_budget=args.request_budget,ssic_version=args.ssic_version,include_discovery=args.include_discovery)
        if action=='save-selected' and not args.dry_run:
            backup(store.path);store.save_tasks(result);result['mode']='saved_offline_plan'
        if args.output:
            with Path(args.output).open('x',encoding='utf-8') as file:json.dump(result,file,ensure_ascii=False,indent=2)
        return result
    if action=='quality':
        return dict(network_requests=0,database_modified=False,
            tasks=[task_quality(store,j['id']) for j in store.jobs()],
            shared_catalog_http_requests=sum(c['job_id'] is None for c in store.calls()),
            batch_http_requests=sum(c['http_status'] is not None for c in store.calls()),
            budget_claims=len(store.calls()),nationwide_coverage=False)
    if action=='status':
        jobs=store.jobs();calls=store.calls()
        return dict(network_requests=0,jobs=[dict(id=j['id'],status=j['status'],error_code=j['error_code'],
            resolved_version=j['resolved_version'],statistics=json.loads(j['statistics_json'])) for j in jobs],
            batch_calls=len(calls),batch_observed_http_responses=sum(r['http_status'] is not None for r in calls),
            synthetic_changes=sum(r['synthetic'] for r in store.changes()))
    if action=='review-summary':
        engine=create_engine('sqlite://',creator=lambda:sqlite3.connect(main.resolve().as_uri()+'?mode=ro',uri=True))
        try:
            with Session(engine) as s:
                row=s.get(ACRACandidate,args.id)
                if not row:raise ValueError('acra_candidate_not_found')
                record=ACRAEnterprise.model_validate_json(row.dto_json)
                return dict(network_requests=0,candidate_id=row.id,uen=row.uen,company_name=record.raw_company_name,
                    registration_status=record.registration_status,legacy_assessment=json.loads(row.assessment_json),
                    proposed_interpretation=review_summary(record.primary_ssic_code,record.primary_ssic_description,config),
                    production_confirmation=row.production_confirmation,industry_confirmation=row.industry_confirmation,
                    sales_approval=row.sales_approval,database_modified=False)
        finally:engine.dispose()
    if action in {'execute','discover'}:
        path=Path(args.authorization_file)
        if path.stat().st_size>65536:raise ValueError('invalid_authorization')
        authorization=json.loads(path.read_text(encoding='utf-8-sig'))
        if (action=='discover')!=(authorization.get('mode')=='discovery'):raise ValueError('authorization_mode')
        # Backups precede every write to source/candidate/authorization databases.
        backups=[backup(main),backup(store.path)]
        engine=make_engine(app.app.database_url)
        try:
            result=execute_batch(store,engine,legacy,config,authorization);result['backups']=backups;return result
        finally:engine.dispose()
    raise ValueError('batch_command')
