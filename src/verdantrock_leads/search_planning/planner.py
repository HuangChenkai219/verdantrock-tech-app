"""Pure, read-only task planning. No provider calls or schema initialization."""
from __future__ import annotations
from collections import defaultdict
from datetime import datetime,timezone
from decimal import Decimal
import hashlib
import json
from pathlib import Path
from .catalog import Catalog,stable_id,normal
from .geography import load_boundary
from .rules import SearchRule,readonly,validate_rule,parse_time
from ..multi_source.config import ProviderConfig
from ..scanning import build_tiles


def catalog_hash(catalog: Catalog) -> str:
    return hashlib.sha256(catalog.model_dump_json().encode()).hexdigest()


def usage_snapshot(path: Path,now: datetime | None=None) -> dict:
    now=now or datetime.now(timezone.utc); month=now.strftime('%Y-%m'); day=now.strftime('%Y-%m-%d')
    result={'month':month,'monthly_microusd':0,'providers':{},'claimed_tasks':{},'scope_running':[]}
    if not Path(path).is_file():return result
    with readonly(path) as con:
        tables={x[0] for x in con.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        if 'provider_usage' in tables:
            for provider,cost in con.execute('SELECT provider,coalesce(sum(cost_microusd),0) FROM provider_usage WHERE substr(created_at,1,7)=? GROUP BY provider',(month,)):
                result['providers'][provider]={'monthly_microusd':cost,'daily_requests':0};result['monthly_microusd']+=cost
            for provider,count in con.execute('SELECT provider,count(*) FROM provider_usage WHERE substr(created_at,1,10)=? GROUP BY provider',(day,)):
                result['providers'].setdefault(provider,{'monthly_microusd':0})['daily_requests']=count
        if 'planning_executions' in tables:
            result['claimed_tasks']={x[0]:x[1] for x in con.execute('SELECT task_id,status FROM planning_executions')}
            result['scope_running']=[list(x) for x in con.execute("SELECT area_id,provider_id FROM planning_executions WHERE status='running'")]
    return result


def legacy_completed(path: Path,country: str,area: str) -> list[dict]:
    if not path.is_file():return []
    with readonly(path) as con:
        if not con.execute("SELECT 1 FROM sqlite_master WHERE name='scan_jobs'").fetchone():return []
        rows=con.execute("SELECT id,source_version,boundary_id,rule_hash FROM scan_jobs WHERE country_code=? AND region=? AND status='completed'",(country,area)).fetchall()
    return [dict(job_id=i,source_version=v,boundary_id=b,classification_rule_hash=h) for i,v,b,h in rows]


def plan(catalog: Catalog,providers: ProviderConfig,rules: list[SearchRule],database: Path,*,max_tiles: int=1,
         tile_indexes: list[int] | None=None,now: datetime | None=None) -> dict:
    """Coalesce spatial downloads, keep keyword queries separate, report unselected ranges."""
    now=now or datetime.now(timezone.utc);settings=catalog.settings;database=Path(database)
    if not 1<=max_tiles<=settings.max_tiles:raise ValueError('Planning tile limit')
    if len(rules)>settings.max_tasks:raise ValueError('Planning rule limit')
    usage=usage_snapshot(database,now);groups=defaultdict(list);errors=[];excluded=[];seen=set()
    for r in rules:
        try:validate_rule(r,catalog,providers)
        except ValueError:
            errors.append({'rule_id':r.id,'reason':'invalid_rule_reference'});continue
        if r.signature() in seen:
            errors.append({'rule_id':r.id,'reason':'duplicate_rule'});continue
        seen.add(r.signature())
        if not r.enabled or not catalog.industry(r.industry_id).enabled:
            excluded.append({'rule_id':r.id,'reason':'configuration_disabled'});continue
        groups[(r.area_id,r.provider_id)].append(r)
    tasks=[];coverage=[];planned_cost=0;request_counts=defaultdict(int);record_total=0
    for (area_id,provider),group in sorted(groups.items()):
        area=catalog.area(area_id);country=catalog.country(area.country_code);spec=providers.providers[provider];limits=providers.limits[provider]
        reasons=[];boundary=None;tiles=[]
        try:
            boundary=load_boundary(area);tiles=build_tiles(boundary,settings.grid_size)
        except (ValueError,OSError):reasons.append('boundary_unavailable')
        if not country.enabled or country.status=='paused' or not area.enabled or area.status=='paused':reasons.append('configuration_disabled')
        if not spec.enabled and provider!='google_places':reasons.append('provider_disabled')
        if provider=='google_places':reasons.append('requires_new_google_authorization')
        if len(tiles)>settings.max_tiles:reasons.append('tile_count_limit')
        for r in group:
            if r.max_records>settings.max_records_per_task:reasons.append('record_limit')
            if r.max_requests>limits.max_requests_per_run:reasons.append('request_limit')
            due=parse_time(r.next_eligible_at)
            if due and due>now:reasons.append('frequency_not_due')
            last=parse_time(r.last_run_at)
            if last and (now-last).total_seconds()<settings.min_frequency_seconds.get(provider,86400):reasons.append('source_frequency_limit')
        if [area_id,provider] in usage['scope_running']:reasons.append('scope_already_running')
        completed=legacy_completed(database,country.code,area.name) if provider=='overture' else []
        releases={r.source_version for r in group if r.source_version}
        if len(releases)>1:reasons.append('overture_version_conflict')
        release=next(iter(releases),None) or spec.options.get('release')
        if not release and completed:release=completed[-1]['source_version']
        if provider=='overture':
            if not release:reasons.append('overture_release_required')
            if any(x['source_version']==release for x in completed):reasons.append('legacy_scan_already_completed')
            if boundary and boundary.license=='ODbL-1.0':reasons.append('odbl_boundary_central_storage_review_required')
        words={}
        for r in group:
            selection={normal(x) for x in r.keywords}
            terms=[x.model_dump(mode='json') for x in catalog.words(r.industry_id,country.code,area.id)
                   if not selection or normal(x.text) in selection][:settings.max_keywords_per_rule]
            existing=words.setdefault(r.industry_id,[])
            keys={(k['language'],normal(k['text'])) for k in existing}
            for k in terms:
                key=(k['language'],normal(k['text']))
                if key not in keys:existing.append(k);keys.add(key)
        if any(not x for x in words.values()):reasons.append('missing_reviewed_keywords')
        selected=list(range(min(max_tiles,len(tiles)))) if tile_indexes is None else list(dict.fromkeys(tile_indexes))
        if len(selected)>max_tiles or any(i<0 or i>=len(tiles) for i in selected):raise ValueError('Invalid tile selection')
        chosen=[(i,tiles[i]) for i in selected] if tiles else [(None,None)]
        coverage.append({'area_id':area.id,'name':area.name,'provider':provider,'boundary':area.boundary.model_dump(mode='json') if area.boundary else None,
            'tile_count':len(tiles),'selected_tile_indexes':selected,'unselected_tiles':[{'tile_index':i,'bbox':t.bbox} for i,t in enumerate(tiles) if i not in selected],
            'full_region_coverage':False,'legacy_completed_jobs':completed})
        for index,tile in chosen:
            queries=[None] if provider!='google_places' else [w for terms in words.values() for w in terms]
            for query in queries or [None]:
                blocked=list(reasons);bbox=tile.bbox if tile else None
                if provider=='osm' and bbox and (bbox[2]-bbox[0])*(bbox[3]-bbox[1])>float(spec.options.get('max_bbox_degrees2',.10)):
                    blocked.append('geographic_scope_too_large')
                # Google preview is IDs-only; no authorization can be inferred from a plan.
                cost=0;provider_used=usage['providers'].get(provider,{}); price_limit=int(Decimal(str(limits.monthly_budget_usd))*1000000)
                if provider_used.get('monthly_microusd',0)>=price_limit and provider=='google_places':blocked.append('monthly_budget')
                if cost>int(Decimal(str(min(settings.task_budget_usd,*[r.estimated_cost_limit for r in group])))*1000000):blocked.append('task_budget')
                maximum=min(r.max_records for r in group)
                scope={'country_id':country.id,'country_code':country.code,'area_id':area.id,'name':area.name,
                    'kind':area.kind,'bbox':bbox,'tile_index':index,'grid_size':settings.grid_size,
                    'boundary_id':area.boundary.source_id if area.boundary else None,
                    'boundary_version':area.boundary.version if area.boundary else None,
                    'boundary_license':area.boundary.license if area.boundary else None,
                    'rectangle_is_administrative_region':False,'polygon_post_filter':True}
                configs=[r.model_dump(mode='json',exclude={'last_run_at','next_eligible_at'}) for r in group]
                cycles={r.id:('manual' if r.search_frequency=='manual' else now.strftime('%Y-%m-%d') if r.search_frequency=='daily'
                    else now.strftime('%G-W%V') if r.search_frequency=='weekly' else now.strftime('%Y-%m')) for r in group}
                identity=json.dumps([scope,configs,words,query,release,cycles],sort_keys=True,ensure_ascii=False)
                task_id=stable_id('task',hashlib.sha256(identity.encode()).hexdigest())
                if task_id in usage['claimed_tasks']:blocked.append('task_already_claimed')
                if len(tasks)>=settings.max_tasks:raise ValueError('Generated task limit; narrow selection')
                task={'task_id':task_id,'rule_id':group[0].id,'rule_ids':[r.id for r in group],
                    'rule_versions':{r.id:r.rule_version for r in group},'rule_configurations':configs,
                    'catalog_hash':catalog_hash(catalog),'geographic_scope':scope,
                    'industry_scope':sorted(words),'keywords':words,'query':query,'provider':provider,
                    'query_strategy':{'osm':'osm_tags','overture':'versioned_places_extract','google_places':'ids_only_keyword_preview'}[provider],
                    'source_version':release if provider=='overture' else 'live_at_execution','estimated_cost':cost/1000000,
                    'cost_basis':'free source or existing IDs-only SKU estimate; excludes network S3 GET count',
                    'expected_resource_limit':{'max_records':maximum,'max_requests':1,'max_read_mb':min(settings.max_read_mb,limits.max_response_mb),
                        'timeout_seconds':limits.timeout_seconds,'retries':0,'max_pages':1},
                    'task_priority':min(r.priority+{'P1':1,'P2':2,'P3':3}[catalog.industry(r.industry_id).priority] for r in group)+country.priority+area.priority,
                    'task_status':'blocked' if blocked else 'ready','blocked_reasons':sorted(set(blocked)),'frequency_cycles':cycles}
                tasks.append(task)
    tasks.sort(key=lambda t:(t['task_priority'],t['task_id']))
    # Allocate scarce resources only after the complete priority order is known.
    # Disabled/invalid/claimed tasks cannot consume another task's allowance.
    for task in tasks:
        if task['blocked_reasons']:continue
        provider=task['provider'];limits=providers.limits[provider]
        maximum=task['expected_resource_limit']['max_records']
        cost=int(Decimal(str(task['estimated_cost']))*1000000)
        blocked=task['blocked_reasons']
        if usage['monthly_microusd']+planned_cost+cost>int(Decimal(str(settings.monthly_total_budget_usd))*1000000):blocked.append('global_monthly_budget')
        if usage['providers'].get(provider,{}).get('daily_requests',0)+request_counts[provider]+1>limits.max_requests_per_day:blocked.append('daily_quota')
        if request_counts[provider]+1>settings.provider_requests.get(provider,1):blocked.append('plan_request_limit')
        if record_total+maximum>settings.max_records_per_plan:blocked.append('plan_record_limit')
        if blocked:task['task_status']='blocked';blocked.sort()
        else:request_counts[provider]+=1;record_total+=maximum;planned_cost+=cost
    return {'dry_run':True,'generated_at':now.isoformat(),'task_count':len(tasks),'ready_count':sum(t['task_status']=='ready' for t in tasks),
        'area_count':len({r.area_id for r in rules}),'rule_count':len(rules),'estimated_cost_usd':planned_cost/1000000,
        'planned_request_limits':dict(request_counts),'planned_max_records':record_total,'max_parallel_tasks':settings.max_parallel_tasks,
        'budget_snapshot':{k:v for k,v in usage.items() if k not in {'claimed_tasks','scope_running'}},'errors':errors,'excluded_rules':excluded,'coverage':coverage,'tasks':tasks}
