"""Task5 bounded acceptance runner. Execute stage is permanently one-shot."""
from __future__ import annotations
import argparse
from datetime import datetime,timezone
import hashlib
import json
from pathlib import Path
import sqlite3
from uuid import uuid4
from shapely.geometry import box
from verdantrock_leads.config import load_config
from verdantrock_leads.rules import rule_hash
from verdantrock_leads.multi_source.config import load_provider_config
from verdantrock_leads.multi_source.service import migrate,database_path
from verdantrock_leads.search_planning.catalog import load_catalog
from verdantrock_leads.search_planning.geography import load_boundary
from verdantrock_leads.search_planning.rules import RuleStore,generate_rules,readonly
from verdantrock_leads.search_planning.planner import plan,usage_snapshot
from verdantrock_leads.search_planning.executor import execute
from verdantrock_leads.search_planning.statistics import regional_statistics
from verdantrock_leads.scanning import build_tiles

DIAGNOSTICS=Path('data/diagnostics')
BASELINE=DIAGNOSTICS/'task5_preservation_baseline.json'
GUARD=DIAGNOSTICS/'task5_free_trial_claimed.json'


def digest(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def save(path,value):Path(path).write_text(json.dumps(value,ensure_ascii=False,indent=2),encoding='utf-8')


def table_hashes(path: Path) -> dict:
    """Hash rows in memory; never write raw enterprise fields into diagnostics."""
    if not path.exists():return {}
    result={}
    with readonly(path) as con:
        for name, in con.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"):
            if name=='alembic_version':continue
            # Table names come from our existing schema, not request text.
            rows=con.execute('SELECT * FROM "'+name.replace('"','""')+'"').fetchall()
            result[name]=sorted(hashlib.sha256(json.dumps(r,sort_keys=True,default=str).encode()).hexdigest() for r in rows)
    return result


def backup(path: Path,identity: str) -> str:
    dest=path.parent/'backups'/f'task5_before_{identity}_{path.name}';dest.parent.mkdir(parents=True,exist_ok=True)
    with sqlite3.connect(path) as source,sqlite3.connect(dest) as target:
        source.backup(target)
        if target.execute('PRAGMA integrity_check').fetchone()[0]!='ok':raise ValueError('Backup integrity failure')
    return str(dest)


def old_markers() -> dict:
    paths=[*DIAGNOSTICS.glob('task3*.json'),*DIAGNOSTICS.glob('task4_real_pilot*.json')]
    return {str(p):digest(p) for p in paths}


def prepare():
    if BASELINE.exists():raise ValueError('Task5 baseline already exists; preserving original evidence')
    config=load_config('config');providers=load_provider_config('config');catalog=load_catalog('config')
    central=database_path(config);osm=Path(providers.providers['osm'].options['database']);identity=str(uuid4())
    snapshot={'acceptance_id':identity,'started_at':datetime.now(timezone.utc).isoformat(),
        'central':table_hashes(central),'osm':table_hashes(osm),'markers':old_markers(),
        'legacy_rule_hash':rule_hash(config),'google_monthly_budget':str(providers.limits['google_places'].monthly_budget_usd),
        'google_limits':providers.limits['google_places'].model_dump(mode='json'),
        'backups':[backup(central,identity),backup(osm,identity)],'usage':usage_snapshot(central)}
    save(BASELINE,snapshot)
    migration=migrate(config);save(DIAGNOSTICS/'task5_migration.json',migration)
    selected=generate_rules(catalog,providers,['SG'],[catalog.area('Singapore','SG').id],
        ['ready_mix_concrete_manufacturer','concrete_batching_plant','precast_concrete_manufacturer','cement_manufacturer'],['osm'],max_records=100)
    store=RuleStore(central,catalog,providers)
    for r in selected:store.save(r)
    area=catalog.area('Singapore','SG');boundary=load_boundary(area);tiles=build_tiles(boundary,catalog.settings.grid_size)
    # Choose greatest polygon intersection among the western half of the grid. Both
    # partitioning and scope come entirely from the sourced polygon; no guessed bbox.
    candidates=[(i,t) for i,t in enumerate(tiles) if t.col<catalog.settings.grid_size//2]
    tile_index=max(candidates,key=lambda pair:boundary.geometry.intersection(box(*pair[1].bbox)).area)[0]
    preview=plan(catalog,providers,selected,central,max_tiles=1,tile_indexes=[tile_index])
    if preview['ready_count']!=1:raise ValueError('Bounded free trial precheck did not pass')
    save(DIAGNOSTICS/'task5_sg_plan.json',preview)
    baseline=[]
    for country,name in [('MY','Kuala Lumpur'),('MY','Johor Bahru'),('ID','Jakarta'),('VN','Ho Chi Minh City')]:
        a=catalog.area(name,country)
        source='overture' if name=='Kuala Lumpur' else 'osm'
        r=generate_rules(catalog,providers,[country],[a.id],['ready_mix_concrete_manufacturer'],[source])
        baseline.append(plan(catalog,providers,r,central,max_tiles=1))
    save(DIAGNOSTICS/'task5_baseline_and_new_previews.json',baseline)
    print(json.dumps({'stage':'prepared','migration':migration,'task_id':preview['tasks'][0]['task_id'],
        'bbox':preview['tasks'][0]['geographic_scope']['bbox'],'selected_tile_index':tile_index,
        'limits':preview['tasks'][0]['expected_resource_limit'],'google_calls':0},indent=2))


def run_trial():
    if not BASELINE.exists():raise ValueError('Prepare and test before the bounded trial')
    if GUARD.exists():raise ValueError('Task5 real trial already claimed; no further query permitted')
    config=load_config('config');providers=load_provider_config('config');catalog=load_catalog('config')
    baseline=json.loads(BASELINE.read_text(encoding='utf-8'))
    if str(providers.limits['google_places'].monthly_budget_usd)!=baseline['google_monthly_budget'] or providers.limits['google_places'].model_dump(mode='json')!=baseline['google_limits']:
        raise ValueError('Historical Google budget or limits changed')
    task=json.loads((DIAGNOSTICS/'task5_sg_plan.json').read_text(encoding='utf-8'))['tasks'][0]
    with GUARD.open('x',encoding='utf-8') as stream:
        json.dump({'task_id':task['task_id'],'authorization':'Task5 user-authorized one bounded free-source new-region trial',
            'provider':'osm','maximum_requests':1,'no_retries':True,'google_authorized':False,
            'claimed_at':datetime.now(timezone.utc).isoformat()},stream,indent=2)
    result=execute(catalog,config,providers,task)
    save(DIAGNOSTICS/'task5_real_trial.json',result)
    print(json.dumps(result,ensure_ascii=False,indent=2))


def verify():
    config=load_config('config');providers=load_provider_config('config');baseline=json.loads(BASELINE.read_text(encoding='utf-8'))
    current={'central':table_hashes(database_path(config)),'osm':table_hashes(Path(providers.providers['osm'].options['database']))}
    preservation={kind:{name:all(h in current[kind].get(name,[]) for h in hashes) for name,hashes in baseline[kind].items()} for kind in current}
    checks={}
    for name,path in [('central',database_path(config)),('osm',Path(providers.providers['osm'].options['database']))]:
        with readonly(path) as con:checks[name]={'integrity':con.execute('PRAGMA integrity_check').fetchone()[0],
            'foreign_key_errors':len(con.execute('PRAGMA foreign_key_check').fetchall()),'revision':con.execute('SELECT version_num FROM alembic_version').fetchone()[0]}
    old_google=len(baseline['central']['provider_identifiers']);new_google=len(current['central']['provider_identifiers'])
    result={'databases':checks,'historical_rows_preserved':preservation,'all_old_rows_preserved':all(all(v.values()) for v in preservation.values()),
        'historical_markers_preserved':old_markers()==baseline['markers'],'legacy_rule_hash_preserved':rule_hash(config)==baseline['legacy_rule_hash'],
        'google_identifier_count_before':old_google,'google_identifier_count_after':new_google,
        'monthly_budget_unchanged':providers.limits['google_places'].model_dump(mode='json')==baseline['google_limits'],
        'current_usage':usage_snapshot(database_path(config))}
    result['current_usage'].pop('claimed_tasks',None);result['current_usage'].pop('scope_running',None)
    # Derive the Google request delta from the ledger, rather than assert a constant.
    old_count=baseline['usage']['providers'].get('google_places',{}).get('daily_requests',0)
    new_count=result['current_usage']['providers'].get('google_places',{}).get('daily_requests',0)
    result['google_calls_this_task']=new_count-old_count
    save(DIAGNOSTICS/'task5_final_preservation.json',result)
    reports=[regional_statistics(config,providers,code,name) for code,name in [('MY','Kuala Lumpur'),('SG','Singapore')]]
    save(DIAGNOSTICS/'task5_regional_statistics.json',reports)
    print(json.dumps(result,indent=2))


if __name__=='__main__':
    import sys
    sys.stdout.reconfigure(encoding='utf-8')
    p=argparse.ArgumentParser();p.add_argument('stage',choices=['prepare','execute','verify']);args=p.parse_args()
    DIAGNOSTICS.mkdir(parents=True,exist_ok=True)
    try:{'prepare':prepare,'execute':run_trial,'verify':verify}[args.stage]()
    except ValueError as exc:print(json.dumps({'error':str(exc)}));raise SystemExit(2)
