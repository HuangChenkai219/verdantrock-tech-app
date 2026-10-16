"""Task 5.1 source inspection; all commands offline, local import explicit."""
import json
from pathlib import Path
import sqlite3
import uuid
import yaml
from .reliability import describe_failure,recovery_proposal,OnlinePolicy
from .service import database_path
from ..search_planning.rules import readonly

COMMANDS={'health','modes','osm-file-check','osm-local','dry-run','recovery','vendors','vendor-check','capabilities','rights','budget-preview','quality-report'}


def add_commands(commands):
    commands.add_parser('health',help='Saved health evidence, no network probe')
    commands.add_parser('modes',help='Online and bounded local modes')
    for name in ('osm-file-check','osm-local'):
        p=commands.add_parser(name);p.add_argument('--file',required=True);p.add_argument('--manifest',required=True)
        p.add_argument('--max-file-mb',type=float,default=32);p.add_argument('--max-scan-elements',type=int,default=100000)
        p.add_argument('--max-seconds',type=float,default=30);p.add_argument('--max-rss-mb',type=int,default=256)
        if name=='osm-local':
            p.add_argument('--country',default='MY');p.add_argument('--region',default='Kuala Lumpur')
            p.add_argument('--max-records',type=int,default=100);p.add_argument('--dry-run',action='store_true')
    p=commands.add_parser('dry-run',help='Scope/resource preview only, no public interface request')
    p.add_argument('--country',default='MY');p.add_argument('--region',default='Kuala Lumpur');p.add_argument('--mode',choices=['online','local'],default='online')
    p=commands.add_parser('recovery',help='New unapproved plan from a historical failed task')
    p.add_argument('--task-id',required=True);p.add_argument('--mode',choices=['online','local'],required=True)
    commands.add_parser('vendors');commands.add_parser('capabilities')
    for name in ('vendor-check','rights','budget-preview'):
        p=commands.add_parser(name);p.add_argument('--vendor',required=True)
        if name=='budget-preview':p.add_argument('--requests',type=int,default=1)
    p=commands.add_parser('quality-report');p.add_argument('--output')


def _boundary(args):
    from ..search_planning.catalog import load_catalog
    from ..search_planning.geography import load_boundary
    area=load_catalog(args.config_dir).area(args.region,args.country)
    return load_boundary(area)  # cached hash-checked geometry only; never fetch


def _historical(config,task_id):
    with readonly(database_path(config)) as con:
        con.row_factory=sqlite3.Row
        row=con.execute('SELECT * FROM planning_executions WHERE task_id=?',(task_id,)).fetchone()
    if not row:raise ValueError('Historical execution not found')
    return dict(row)


def handle(args,config,providers):
    name=args.source_command
    if name=='health':
        latest={}
        with readonly(database_path(config)) as con:
            con.row_factory=sqlite3.Row
            for row in con.execute('SELECT provider,status,ended_at,error_code FROM provider_runs ORDER BY started_at DESC'):
                if row['provider'] not in latest:
                    latest[row['provider']]=dict(row)
                    if row['error_code']:latest[row['provider']]['failure']=describe_failure(row['error_code'])
        return dict(status='saved_evidence_not_live_probe',providers=latest,network_requests=0)
    if name=='modes':
        policy=OnlinePolicy.model_validate(yaml.safe_load((Path(args.config_dir)/'source_reliability.yaml').read_text(encoding='utf-8')))
        return dict(osm=['online_overpass','local_osm_extract'],local_file_ceiling_mib=32,automatic_download=False,
            endpoint_policy=policy.model_dump(),automatic_failover=False,network_requests=0)
    if name=='recovery':return recovery_proposal(_historical(config,args.task_id),args.mode)
    if name=='dry-run':
        b=_boundary(args)
        return dict(status='awaiting_new_authorization' if args.mode=='online' else 'awaiting_local_manifest',
            task_id=str(uuid.uuid4()),country=args.country,region=args.region,bbox=b.bbox,boundary_id=b.boundary_id,
            mode=args.mode,maximum_requests=1 if args.mode=='online' else 0,actual_requests=0,authorized=False,
            expected_resource_limit=providers.limits['osm'].model_dump(mode='json'),estimated_api_usd=0,
            full_administrative_coverage=False,historical_authorization_reused=False)
    if name in {'osm-file-check','osm-local'}:
        from .osm_local import checked_manifest,LocalLimits,LocalOSMSource,preflight,import_local
        manifest=checked_manifest(yaml.safe_load(Path(args.manifest).read_text(encoding='utf-8')))
        limits=LocalLimits(max_file_mb=args.max_file_mb,max_scan_elements=args.max_scan_elements,
            max_seconds=args.max_seconds,max_rss_mb=args.max_rss_mb)
        result=preflight(Path(args.file),manifest,limits)
        if name=='osm-file-check':return result
        from .types import SearchRequest
        boundary=_boundary(args)
        source=LocalOSMSource(options=dict(path=args.file,manifest=manifest.model_dump(mode='json'),
            **limits.model_dump(),tag_config=str(Path(args.config_dir)/'osm_tags.yaml'),boundary_wkt=boundary.geometry.wkt))
        request=SearchRequest(country_code=args.country,region=args.region,bbox=boundary.bbox,queries=['local_tags'],max_records=args.max_records,max_pages=1)
        if args.dry_run:
            batch=source.search(request)
            return dict(status='dry_run',returned_candidates=batch.returned,invalid=batch.invalid,truncated=batch.truncated,
                synthetic=manifest.synthetic,resources=source.statistics,persisted=False,network_requests=0,
                full_administrative_coverage=False)
        return import_local(config,providers,source,request,boundary.geometry)
    if name=='quality-report':
        from ..b2b_sources.quality import quality_report
        result=quality_report(config,providers)
        if args.output:
            path=Path(args.output);path.parent.mkdir(parents=True,exist_ok=True)
            with path.open('x',encoding='utf-8') as stream:json.dump(result,stream,ensure_ascii=False,indent=2)
        return result
    from ..b2b_sources.catalog import load_catalog,score
    catalog=load_catalog(args.config_dir)
    if name=='vendors':return [dict(id=p.id,name=p.name,enabled=False,investigate=p.recommend_investigation,selection=score(p,catalog.weights)) for p in catalog.providers]
    if name=='capabilities':return [dict(provider=p.id,data_types=p.data_types,industry_filter=p.industry_filter,facilities=p.facilities,
        websites=p.websites,public_business_phone=p.public_business_phone,generic_business_email=p.generic_business_email,api_docs=p.api_docs) for p in catalog.providers]
    supplier=next((p for p in catalog.providers if p.id==args.vendor),None)
    if not supplier:raise ValueError('Unknown supplier')
    if name=='vendor-check':return dict(profile=supplier.model_dump(),selection=score(supplier,catalog.weights),actual_requests=0)
    if name=='rights':return dict(provider=supplier.id,commercial_internal=supplier.commercial_internal,
        b2b_prospecting=supplier.b2b_prospecting,crm_storage=supplier.crm_storage,csv_export=supplier.csv_export,
        retention=supplier.retention,enabled=False,field_contract_granted=False,questions=supplier.questions,evidence=supplier.evidence_urls)
    from ..b2b_sources.adapter import Budget,budget_preview
    return dict(provider=supplier.id,pricing=supplier.pricing,preview=budget_preview(Budget(),requests=args.requests),
        note='No product unit price/contract authorized; does not modify existing provider budgets')
