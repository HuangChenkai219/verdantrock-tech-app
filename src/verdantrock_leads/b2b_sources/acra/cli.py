"""PowerShell registry commands; previews/readers never implicitly query or migrate."""
import json
from pathlib import Path
import sqlite3
from sqlalchemy import create_engine,select
from sqlalchemy.orm import Session
from sqlalchemy.exc import SQLAlchemyError
from ...environment import read_credential,EnvironmentReadError
from ...multi_source.service import database_path
from .config import load_acra
from .service import ACRAService,pilot_plan,execute_pilot,Authorization
from .db import ACRACandidate
from .adapter import ACRAError
from .quality import registry_quality


def add_commands(sub):
    p=sub.add_parser('acra',help='Singapore official registry: offline preflight, authorized pilot, reviewed staging')
    commands=p.add_subparsers(dest='acra_command',required=True)
    from .batch_cli import add_batch_commands
    add_batch_commands(commands)
    for name in ('providers','status','datasets','ssic','preflight','search-preview'):commands.add_parser(name)
    p=commands.add_parser('search');mode=p.add_mutually_exclusive_group(required=True)
    mode.add_argument('--dry-run',action='store_true');mode.add_argument('--execute',action='store_true')
    p.add_argument('--authorization-file')
    p=commands.add_parser('candidates');p.add_argument('--limit',type=int,default=20)
    p=commands.add_parser('candidate-detail');p.add_argument('--id',required=True)
    p=commands.add_parser('quality-report');p.add_argument('--output')
    p=commands.add_parser('verification-plan');p.add_argument('--id');p.add_argument('--output')
    for name in ('promote','handoff','review','undo-review'):
        p=commands.add_parser(name);p.add_argument('--id',required=True)
        if name!='handoff':p.add_argument('--actor',required=True);p.add_argument('--reason',required=True)
        if name=='review':
            p.add_argument('--dimension',choices=['candidate','industry','production','factory','sales'],required=True)
            p.add_argument('--value',choices=['confirmed','rejected','unknown'],required=True);p.add_argument('--evidence-url',required=True)


def preflight(config,database: Path) -> dict:
    credential=read_credential(config.credential_env)
    rights=config.rights
    permission=all(getattr(rights,key)=='permitted' for key in ('commercial_internal','b2b_prospecting','crm_storage','retention'))
    integrity='missing';revision=None
    if database.is_file():
        from ...search_planning.rules import readonly
        with readonly(database) as con:
            integrity=con.execute('PRAGMA integrity_check').fetchone()[0]
            revision=con.execute('SELECT version_num FROM alembic_version').fetchone()[0]
    return dict(network_requests=0,mode='offline_preflight',adapter_implemented=True,
        credential_required_for_testing=False,optional_credential_present=bool(credential),
        credential_source='configured environment or project .env (value not reported)' if credential else 'keyless public testing',
        permissions_for_nonpersonal_fields=permission,registered_address_storage=False,
        database_integrity=integrity,database_revision=revision,offline_ready=permission and integrity=='ok' and revision=='0007',
        api_connectivity='not_tested',metadata_schema='requires_authorized_live_metadata',
        server_filter_and_paging_semantics='documented; live verification pending',
        plan=pilot_plan(config),rate_limit_without_key_per_10_seconds=4,configured_spacing_seconds=config.limits.min_interval_seconds,
        next_step='Wait for explicit ACRA pilot authorization; create independent authorization record after approval')


def handle(args,app) -> int:
    engine=None
    if (args.acra_command=='search' and not args.dry_run or
            args.acra_command=='batch' and args.batch_action in {'execute','discover'}):
        print(json.dumps(dict(error_code='worker_execution_required',network_requests=0,
            replacement='/v1/worker/plans/{id}/trigger')))
        return 2
    try:
        config=load_acra(args.config_dir);path=database_path(app);name=args.acra_command
        if name=='batch':
            from .batch_cli import handle_batch
            result=handle_batch(args,app,config)
        elif name in {'providers','status'}:
            result=dict(provider='sg_acra',product='corporate_entities',country='SG',network_requests=0,
                real_queries_authorized=False,status='implemented_awaiting_new_authorization',fields=['registration','SSIC'],
                addresses=False,contacts=False,synthetic_fixture_storage='test database only')
        elif name=='datasets':result=dict(network_requests=0,datasets=[d.model_dump(mode='json') for d in config.datasets],
            scope='official page verified configuration; not live discovery',official_collection_count=27,configured_count=len(config.datasets))
        elif name=='ssic':result=dict(network_requests=0,selected_version=config.ssic_version,**config.ssic.model_dump(mode='json'))
        elif name=='preflight':result=preflight(config,path)
        elif name=='search-preview' or name=='search' and args.dry_run:result=pilot_plan(config)
        elif name=='search':
            if not args.authorization_file:raise ACRAError('authorization_required')
            try:
                file=Path(args.authorization_file)
                if file.stat().st_size>8192:raise ValueError('too_large')
                authorization=Authorization.model_validate_json(file.read_text(encoding='utf-8-sig'))
            except (OSError,ValueError):raise ValueError('invalid_authorization') from None
            if not path.is_file():raise ValueError('init_db_required')
            engine=create_engine(app.app.database_url)
            from ...multi_source.config import load_provider_config
            providers=load_provider_config(args.config_dir)
            result=execute_pilot(engine,config,authorization,credential=read_credential(config.credential_env),
                osm_database=Path(providers.providers['osm'].options['database']))
            result['network_requests']=result['actual_requests']
        elif name=='quality-report':
            result=registry_quality(path,config)
            if args.output:
                out=Path(args.output);out.parent.mkdir(parents=True,exist_ok=True)
                with out.open('x',encoding='utf-8') as f:json.dump(result,f,ensure_ascii=False,indent=2)
        else:
            if not path.is_file():raise ValueError('init_db_required')
            readonly=name in {'candidates','candidate-detail','handoff','verification-plan'}
            engine=create_engine('sqlite://',creator=lambda:sqlite3.connect(path.resolve().as_uri()+'?mode=ro',uri=True)) if readonly else create_engine(app.app.database_url)
            with Session(engine) as s,s.begin():
                service=ACRAService(s,config)
                if name=='candidates':
                    if not 1<=args.limit<=100:raise ValueError('invalid_limit')
                    result=dict(network_requests=0,candidates=[dict(id=r.id,uen=r.uen,status=r.status,
                        industry_confirmation=r.industry_confirmation,production_confirmation=r.production_confirmation,
                        sales_approval=r.sales_approval) for r in s.scalars(select(ACRACandidate).order_by(ACRACandidate.id).limit(args.limit))])
                elif name=='candidate-detail':result=dict(network_requests=0,**service.detail(args.id))
                elif name=='verification-plan':
                    ids=[args.id] if args.id else list(s.scalars(select(ACRACandidate.id).order_by(ACRACandidate.id)))
                    result=dict(network_requests=0,database_modified=False,
                        candidates=[service.verification_preparation(identity) for identity in ids])
                    if args.output:
                        with Path(args.output).open('x',encoding='utf-8') as stream:json.dump(result,stream,ensure_ascii=False,indent=2)
                elif name=='handoff':result=service.enrichment_handoff(args.id)
                elif name=='promote':result=dict(network_requests=0,company_id=service.promote(args.id,args.actor,args.reason))
                elif name=='review':result=dict(network_requests=0,action_id=service.review(args.id,args.dimension,args.value,args.actor,args.reason,args.evidence_url))
                elif name=='undo-review':result=dict(network_requests=0,action_id=service.undo_review(args.id,args.actor,args.reason))
                else:raise ValueError('invalid_command')
        print(json.dumps(result,ensure_ascii=False,indent=2));return 2 if result.get('status') in {'failed','cancelled'} else 0
    except (ACRAError,EnvironmentReadError) as e:
        result=dict(error_code=str(e),network_requests=0)
        if isinstance(e,ACRAError) and e.diagnostics is not None:result['error_diagnostics']=e.diagnostics
        print(json.dumps(result));return 2
    except (OSError,sqlite3.Error,SQLAlchemyError):
        print(json.dumps(dict(error_code='database_or_file_error',network_requests=0)));return 2
    except ValueError as e:
        # Fixed internal messages only. Never echo validator input, URLs, files or data.
        safe={'invalid_authorization','authorization_already_claimed','authorization_scope_invalid','init_db_required',
            'actor_and_reason_required','acra_candidate_not_found','rejected_candidate','candidate_approval_required',
            'sales_independent_evidence_required','sales_existence_review_required','review_conflict','invalid_limit',
            'registration_recheck_required','registration_inactive_observation'}
        code=str(e) if str(e) in safe else 'acra_validation_failed'
        print(json.dumps(dict(error_code=code,network_requests=0)));return 2
    finally:
        if engine:engine.dispose()
