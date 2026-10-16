"""Enrichment CLI with explicit permission attestations and reviewed field changes."""
import json
from pathlib import Path
import sqlite3
from sqlalchemy import select
from sqlalchemy.orm import Session
from sqlalchemy.exc import SQLAlchemyError
from ..storage import make_engine
from ..multi_source.service import database_path
from .config import load_enrichment_config
from .models import FieldEvidence,Proposal,WebsitePermission
from .service import EnrichmentService


def add_commands(sub):
    parser=sub.add_parser('enrich',help='Permission-aware official website enrichment and field review')
    commands=parser.add_subparsers(dest='enrich_command',required=True)
    commands.add_parser('list')
    for name in ('show','status','run','evidence','conflicts'):
        p=commands.add_parser(name);p.add_argument('--company-id',required=True)
        if name=='run':
            p.add_argument('--probe-only',action='store_true',help='Read robots metadata only; no company page extraction')
            p.add_argument('--website-id')
    p=commands.add_parser('pilot');p.add_argument('--limit',type=int,default=5)
    p.add_argument('--probe-only',action='store_true');p.add_argument('--output')
    p=commands.add_parser('website');p.add_argument('--company-id',required=True);p.add_argument('--url',required=True)
    p.add_argument('--provider',choices=['manual','licensed_discovery','company_registry'],default='manual')
    p.add_argument('--actor',required=True);p.add_argument('--reason',required=True);p.add_argument('--confirmed',action='store_true')
    p=commands.add_parser('verify-website');p.add_argument('--website-id',required=True)
    p.add_argument('--actor',required=True);p.add_argument('--reason',required=True);p.add_argument('--reject',action='store_true')
    p=commands.add_parser('permit');p.add_argument('--website-id',required=True);p.add_argument('--actor',required=True)
    p.add_argument('--basis',required=True);p.add_argument('--terms-url',required=True)
    p.add_argument('--access',choices=['permitted','denied','unknown'],required=True)
    p.add_argument('--storage',choices=['permitted','denied','unknown'],required=True)
    p=commands.add_parser('propose');p.add_argument('--company-id',required=True);p.add_argument('--location-id')
    from .models import FIELDS
    p.add_argument('--field',choices=FIELDS,required=True);p.add_argument('--value',required=True)
    p.add_argument('--source-url',required=True);p.add_argument('--rights-basis',required=True);p.add_argument('--actor',required=True)
    p=commands.add_parser('submit');p.add_argument('--evidence-id',required=True)
    p=commands.add_parser('decide');p.add_argument('--evidence-id',required=True)
    p.add_argument('--action',choices=['accept','reject','defer'],required=True);p.add_argument('--actor',required=True)
    p.add_argument('--reason',required=True);p.add_argument('--resolve-conflict',action='store_true');p.add_argument('--operation-id')
    p=commands.add_parser('undo');p.add_argument('--action-id',required=True);p.add_argument('--actor',required=True);p.add_argument('--reason',required=True)
    p=commands.add_parser('export');p.add_argument('--output',required=True)
    commands.add_parser('quality')
    p=commands.add_parser('verify-company');p.add_argument('--company-id',required=True)
    p.add_argument('--dimension',choices=['industry_relevance','existence','contact','purchase_need'],required=True)
    p.add_argument('--value',choices=['confirmed','rejected','unknown'],required=True)
    p.add_argument('--actor',required=True);p.add_argument('--reason',required=True);p.add_argument('--evidence-url',required=True)


def osm_pilot_candidates(path: Path) -> list[dict]:
    """Read eligible industrial facilities in their ODbL scope; never join companies."""
    if not path.exists():return []
    with sqlite3.connect(f'file:{path.resolve().as_posix()}?mode=ro',uri=True) as con:
        rows=con.execute('SELECT r.source_record_id,r.content_json,a.assessment_json FROM osm_records r JOIN osm_assessments a USING(source_record_id)').fetchall()
    candidates={}
    for rid,content,assessment in rows:
        a=json.loads(assessment);c=json.loads(content)
        if (a.get('status') not in {'matched','review'} or c.get('country_code')!='MY' or c.get('region')!='Kuala Lumpur'):continue
        candidates[rid]={'source_record_id':rid,'company_name':c.get('company_name'),'website':c.get('website'),
            'scope':'isolated_odbl','license':'ODbL-1.0','attribution':'© OpenStreetMap contributors',
            'status':'awaiting_discovery' if not c.get('website') else 'odbl_enrichment_requires_separate_adapter',
            'central_company_created':False,'entity_relationship':'unknown'}
    return list(candidates.values())


def handle(args,config):
    from ..multi_source.config import load_provider_config
    providers=load_provider_config(args.config_dir)
    osm=Path(providers.providers['osm'].options.get('database','data/osm_leads.sqlite3'))
    try:
        if args.enrich_command=='pilot':
            from .runner import run_pilot
            if args.output and Path(args.output).exists():raise ValueError('output_already_exists')
            result={'central_runs':run_pilot(config.app.database_url,load_enrichment_config(Path(args.config_dir)),
                        limit=args.limit,probe_only=args.probe_only,industry_config=config),
                    'osm_facilities':osm_pilot_candidates(osm)}
            if args.output:
                out=Path(args.output);out.parent.mkdir(parents=True,exist_ok=True)
                with out.open('x',encoding='utf-8') as stream:json.dump(result,stream,ensure_ascii=False,indent=2)
            print(json.dumps(result,ensure_ascii=False,indent=2));return 0
        with Session(make_engine(config.app.database_url)) as session,session.begin():
            service=EnrichmentService(session,load_enrichment_config(Path(args.config_dir)),industry_config=config)
            cmd=args.enrich_command
            if cmd=='list':result={'companies':service.list_companies(),'osm_facilities':osm_pilot_candidates(osm)}
            elif cmd in {'show','status'}:result=service.detail(args.company_id)
            elif cmd=='website':
                w=service.add_website(args.company_id,args.url,args.provider,args.actor,args.reason,confirmed=args.confirmed)
                result={'website_id':w.id,'identity_status':w.identity_status,'rights_status':'unknown'}
            elif cmd=='verify-website':
                w=service.verify_website(args.website_id,args.actor,args.reason,confirmed=not args.reject)
                result={'website_id':w.id,'identity_status':w.identity_status}
            elif cmd=='permit':
                w=service.permit(args.website_id,args.actor,args.basis,args.terms_url,access=args.access,storage=args.storage)
                result={'website_id':w.id,'access':w.access_status,'storage':w.storage_status}
            elif cmd=='run':result=service.run(args.company_id,probe_only=args.probe_only,website_id=args.website_id)
            elif cmd in {'evidence','conflicts'}:
                service.company(args.company_id)
                query=select(FieldEvidence).where(FieldEvidence.company_id==args.company_id)
                if cmd=='conflicts':query=query.where(FieldEvidence.verification_status=='conflict')
                result=[{k:getattr(e,k) for k in ('evidence_id','company_id','business_location_id','field_name','field_value',
                    'source_provider','source_url','license_status','rights_basis','verification_status','confidence','reviewer','notes')} |
                    {'observed_at':e.observed_at.isoformat(),'verified_at':e.verified_at.isoformat() if e.verified_at else None}
                    for e in session.scalars(query)]
            elif cmd=='propose':
                service.company(args.company_id)
                e=service.evidence.propose(Proposal(company_id=args.company_id,business_location_id=args.location_id,
                    field_name=args.field,field_value=args.value,source_provider='manual',source_url=args.source_url,
                    license_status='permitted',rights_basis=args.rights_basis,reviewer=args.actor,confidence=1))
                result={'evidence_id':e.evidence_id,'status':e.verification_status}
            elif cmd=='submit':result={'review_id':service.evidence.submit(args.evidence_id)}
            elif cmd=='decide':
                a=service.evidence.decide(args.evidence_id,args.action,args.actor,args.reason,
                    resolve_conflict=args.resolve_conflict,operation_id=args.operation_id)
                result={'action_id':a.id,'action':a.action}
            elif cmd=='undo':
                a=service.evidence.undo(args.action_id,args.actor,args.reason);result={'action_id':a.id,'reverses_action_id':a.reverses_action_id}
            elif cmd=='export':result={'exported_companies':service.export(Path(args.output))}
            elif cmd=='quality':
                from .quality import quality_report
                result=quality_report(service,osm_pilot_candidates(osm))
            elif cmd=='verify-company':
                a=service.verify_company(args.company_id,args.dimension,args.value,args.actor,args.reason,args.evidence_url)
                result={'review_action_id':a.id,'review_id':a.review_id}
            else:raise ValueError('unknown_enrichment_command')
        print(json.dumps(result,ensure_ascii=False,indent=2));return 0
    except (ValueError,OSError,SQLAlchemyError) as e:
        # Only local identifiers; arbitrary validation/page values are not printed.
        code=str(e)
        import re
        if not re.fullmatch(r'[a-z_]{1,80}',code):code='enrichment_input_or_storage_error'
        print(json.dumps({'error':code}));return 1
