"""CLI facade for global catalog, versioned rules and read-only previews."""
import json
from pathlib import Path
from pydantic import ValidationError
from .catalog import CatalogStore,load_catalog
from .geography import fetch_country_areas,fetch_area_boundary
from .rules import RuleStore,SearchRule,generate_rules
from .planner import plan
from .executor import execute
from .statistics import regional_statistics,historical_dependency
from ..multi_source.config import load_provider_config
from ..multi_source.service import database_path


def selection(parser):
    parser.add_argument('--country',action='append')
    parser.add_argument('--city',action='append',help='City name/alias or stable area ID; repeat to select several')
    parser.add_argument('--all-cities',action='store_true')
    parser.add_argument('--industry',action='append')
    parser.add_argument('--provider',action='append',choices=['overture','osm','google_places'])


def add_commands(sub):
    root=sub.add_parser('global',help='Global configuration and bounded provider-aware planning')
    actions=root.add_subparsers(dest='global_command',required=True)
    actions.add_parser('countries')
    country=actions.add_parser('country').add_subparsers(dest='operation',required=True)
    country.add_parser('set').add_argument('--input',required=True,help='Full country JSON; automatically generated ID')
    country.add_parser('delete').add_argument('--code',required=True)
    areas=actions.add_parser('areas');areas.add_argument('--country');areas.add_argument('--parent');areas.add_argument('--kind',choices=['admin','city','city_state','populated_place']);areas.add_argument('--query')
    city=actions.add_parser('city-search');city.add_argument('--country');city.add_argument('--query',required=True)
    area=actions.add_parser('area').add_subparsers(dest='operation',required=True)
    area.add_parser('set').add_argument('--input',required=True)
    area.add_parser('delete').add_argument('--id',required=True)
    area.add_parser('import').add_argument('--input',required=True,help='List of typed area objects, with source identities and license')
    batch=area.add_parser('batch');batch.add_argument('--ids',required=True,nargs='+');batch.add_argument('--enabled',choices=['true','false']);batch.add_argument('--priority',type=int)
    geo=actions.add_parser('geo-load',help='Bounded GeoNames country import; no businesses/API keys');geo.add_argument('--country',required=True);geo.add_argument('--max-areas',type=int,default=1000)
    boundary=actions.add_parser('boundary-fetch',help='Fetch one official gbOpen layer, attach one exact feature');boundary.add_argument('--country',required=True);boundary.add_argument('--city',required=True);boundary.add_argument('--admin-level',choices=[f'ADM{x}' for x in range(6)]);boundary.add_argument('--feature-name');boundary.add_argument('--stale',action='store_true')
    actions.add_parser('industries')
    industry=actions.add_parser('industry').add_subparsers(dest='operation',required=True)
    industry.add_parser('set').add_argument('--input',required=True)
    industry.add_parser('delete').add_argument('--id',required=True)
    words=actions.add_parser('keywords');words.add_argument('--country');words.add_argument('--industry');words.add_argument('--include-pending',action='store_true')
    keyword=actions.add_parser('keyword-set');keyword.add_argument('--input',required=True);keyword.add_argument('--replace',action='store_true')
    rules=actions.add_parser('rules').add_subparsers(dest='operation',required=True)
    rules.add_parser('list')
    rules.add_parser('add').add_argument('--input',required=True)
    for name in ('edit','copy'):
        p=rules.add_parser(name);p.add_argument('--id',required=True);p.add_argument('--input',required=True,help='JSON changes')
    rules.add_parser('delete').add_argument('--id',required=True)
    batch=rules.add_parser('batch');batch.add_argument('--ids',required=True,nargs='+');batch.add_argument('--enabled',required=True,choices=['true','false'])
    generate=rules.add_parser('generate');selection(generate);generate.add_argument('--frequency',default='manual',choices=['manual','daily','weekly','monthly']);generate.add_argument('--max-records',type=int,default=100);generate.add_argument('--release')
    for name in ('plan','dry-run'):
        p=actions.add_parser(name);selection(p);p.add_argument('--max-tiles',type=int,default=1);p.add_argument('--tile-index',type=int,action='append');p.add_argument('--output');p.add_argument('--overwrite',action='store_true')
    run=actions.add_parser('run',help='One explicit saved-rule task, never Google');run.add_argument('--plan-file',required=True);run.add_argument('--task-id',required=True);run.add_argument('--dry-run',action='store_true')
    stats=actions.add_parser('stats');stats.add_argument('--country',required=True);stats.add_argument('--city')


def _read(path: str):
    p=Path(path)
    if not p.is_file() or p.stat().st_size>8*1024*1024:raise ValueError('Configuration input size limit')
    return json.loads(p.read_text(encoding='utf-8-sig'))


def _filter(catalog,rules,args):
    countries={catalog.country(x).code for x in (args.country or [])}
    areas=set()
    for name in args.city or []:
        scope=next(iter(countries)) if len(countries)==1 else None
        areas.add(catalog.area(name,scope).id)
    return [r for r in rules if (not countries or catalog.country(r.country_id).code in countries) and
        (not areas or r.area_id in areas) and (not args.industry or r.industry_id in args.industry) and (not args.provider or r.provider_id in args.provider)]


def _generate(catalog,providers,args,**options):
    if not args.country or not args.industry or not args.provider:raise ValueError('Select --country, --city/--all-cities, --industry and --provider')
    areas=[]
    if args.all_cities:
        countries={catalog.country(x).code for x in args.country}
        areas=[a.id for a in catalog.areas if a.country_code in countries and a.enabled and a.kind in {'city','city_state'}]
    else:
        for name in args.city or []:
            areas.append(catalog.area(name,args.country[0] if len(args.country)==1 else None).id)
    if not areas:raise ValueError('No cities selected')
    return generate_rules(catalog,providers,args.country,areas,args.industry,args.provider,limit=catalog.settings.max_tasks,**options)


def handle(args,config) -> int:
    try:
        cmd=args.global_command
        if (cmd in {'country','industry','area','keyword-set','geo-load','boundary-fetch'} or
                cmd=='rules' and args.operation!='list' or cmd=='run' and not args.dry_run):
            print(json.dumps(dict(error='legacy_configuration_write_disabled',
                replacement='POST /v1/experience/compile',configuration_authority='M3.1 /v1/configurations',
                publication_authority='/v1/publications',migration='read_only_preview_no_automatic_migration')))
            return 2
        catalog=load_catalog(args.config_dir);providers=load_provider_config(args.config_dir)
        store=CatalogStore(Path(args.config_dir)/'global_catalog.yaml');rules=RuleStore(database_path(config),catalog,providers)
        cmd=args.global_command
        if cmd=='countries':result=[x.model_dump(mode='json') for x in catalog.countries]
        elif cmd in {'country','industry','area'}:
            if args.operation=='set':result={'id':store.upsert(cmd,_read(args.input))}
            elif args.operation=='import':result={'added':store.import_areas(_read(args.input))}
            elif args.operation=='batch':store.batch_areas(args.ids,enabled=None if args.enabled is None else args.enabled=='true',priority=args.priority);result={'updated':len(args.ids)}
            else:
                value=args.code if cmd=='country' else args.id
                identity=catalog.country(value).id if cmd=='country' else catalog.area(value).id if cmd=='area' else catalog.industry(value).id
                dep=rules.dependencies(cmd,identity) or historical_dependency(config,providers,cmd,value,catalog)
                store.delete(cmd,value,external_dependencies=dep);result={'removed_configuration':identity,'historical_data_preserved':True}
        elif cmd in {'areas','city-search'}:
            from .catalog import normal
            rows=catalog.areas
            if args.country:rows=[a for a in rows if a.country_code==catalog.country(args.country).code]
            if cmd=='areas' and args.parent:rows=[a for a in rows if a.parent_id==catalog.area(args.parent,args.country).id]
            if cmd=='areas' and args.kind:rows=[a for a in rows if a.kind==args.kind]
            if args.query:rows=[a for a in rows if any(normal(args.query) in normal(n) for n in [a.name,*a.aliases,*a.names.values()])]
            if cmd=='city-search':rows=[a for a in rows if a.kind in {'city','city_state','populated_place'}]
            result=[a.model_dump(mode='json') for a in rows]
        elif cmd=='geo-load':
            data=fetch_country_areas(catalog,args.country,max_areas=args.max_areas)
            result={k:v for k,v in data.items() if k!='areas'};result['added']=store.import_areas(data['areas'])
        elif cmd=='boundary-fetch':
            a=catalog.area(args.city,args.country)
            if args.admin_level:a.admin_level=args.admin_level
            result=fetch_area_boundary(catalog,a,Path('data/geography'),feature_name=args.feature_name,stale=args.stale).model_dump(mode='json')
            store.save(catalog)
        elif cmd=='industries':result=[x.model_dump(mode='json') for x in catalog.industries]
        elif cmd=='keywords':
            result=[x.model_dump(mode='json') for x in catalog.keywords if (not args.industry or x.industry_id==args.industry) and
                (not args.country or not x.country_codes or args.country.upper() in x.country_codes) and (args.include_pending or x.status!='pending_review')]
        elif cmd=='keyword-set':store.keyword(_read(args.input),replace=args.replace);result={'saved':True}
        elif cmd=='rules':
            op=args.operation
            if op=='list':result=[x.model_dump(mode='json') for x in rules.list()]
            elif op=='add':result={'rule_id':rules.save(SearchRule(**_read(args.input)))}
            elif op=='edit':result=rules.update(args.id,_read(args.input)).model_dump(mode='json')
            elif op=='copy':result={'rule_id':rules.copy(args.id,_read(args.input))}
            elif op=='delete':rules.delete(args.id);result={'tombstoned_rule':args.id}
            elif op=='batch':
                # Validate references before performing the batch.
                for identity in args.ids:rules.get(identity)
                result={'rule_ids':[rules.update(i,{'enabled':args.enabled=='true'}).id for i in args.ids]}
            else:
                generated=_generate(catalog,providers,args,search_frequency=args.frequency,max_records=args.max_records,source_version=args.release)
                result={'rule_ids':[rules.save(r) for r in generated]}
        elif cmd in {'plan','dry-run'}:
            selected=_filter(catalog,rules.list(),args)
            if not selected:selected=_generate(catalog,providers,args)
            result=plan(catalog,providers,selected,database_path(config),max_tiles=args.max_tiles,tile_indexes=args.tile_index)
            result.update(authority='legacy_read_only_preview',executable=False,
                replacement='/v1/experience/compile',automatic_migration=False)
            if args.output:
                path=Path(args.output)
                if path.exists() and not args.overwrite:raise ValueError('Output exists; use --overwrite')
                path.parent.mkdir(parents=True,exist_ok=True);path.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
        elif cmd=='run':
            payload=_read(args.plan_file);task=next((x for x in payload['tasks'] if x['task_id']==args.task_id),None)
            if not task:raise ValueError('Task not in selected plan')
            if args.dry_run:
                selected=[rules.get(x) for x in task['rule_ids']]
                result=plan(catalog,providers,selected,database_path(config),max_tiles=1,tile_indexes=[task['geographic_scope']['tile_index']])
            else:result=execute(catalog,config,providers,task)
        else:result=regional_statistics(config,providers,args.country.upper(),catalog.area(args.city,args.country).name if args.city else None)
        print(json.dumps(result,ensure_ascii=False,indent=2));return 0
    except ValidationError:
        print(json.dumps({'error':'configuration_validation_error'}));return 2
    except (OSError,KeyError,TypeError,json.JSONDecodeError):
        print(json.dumps({'error':'configuration_io_or_format_error'}));return 2
    except ValueError as exc:
        # Only application-controlled messages; no raw provider exceptions cross this facade.
        print(json.dumps({'error':str(exc)},ensure_ascii=False));return 2
