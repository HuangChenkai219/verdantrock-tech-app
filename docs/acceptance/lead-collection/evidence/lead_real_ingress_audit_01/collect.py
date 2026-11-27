"""Static source/config inventory plus bounded immutable SQLite metadata reads.

No settings loaders, services, Store.connect, HTTP or credential values. Secret
files/connection JSON are excluded. Existing DBs are never copied or migrated.
"""
import ast
from collections import Counter
import json
from pathlib import Path
import re
import sqlite3
import sys
import yaml
from audit import ROOT,OUT,dump,sha

CONFIGS=['providers.yaml','b2b_providers.yaml','source_admission.disabled.json','global_catalog.yaml',
         'lead_collection.yaml','acra.yaml','acra_batch_catalog.yaml','acra_batch.yaml','enrichment.yaml','windows_dev.json']
def inventory():
    configs={};discovered=[]
    for name in CONFIGS:
        p=ROOT/'config'/name
        if not p.exists():continue
        d=json.loads(p.read_text('utf-8')) if p.suffix=='.json' else yaml.safe_load(p.read_text('utf-8'))
        configs[name]=dict(path=p.relative_to(ROOT).as_posix(),sha256=sha(p),root_type=type(d).__name__,root_keys=list(d) if isinstance(d,dict) else [])
        def add(identity,obj,where):
            row=dict(id=str(identity),config=name,location=where)
            for k in ['name','enabled','runtime_enabled','countries','country','regions','product','dataset','capabilities','mode','persistence','max_requests','max_cost_microusd','license_status']:
                if k in obj:row[k]=obj[k]
            if 'adapter' in obj:row['adapter']=obj['adapter']
            discovered.append(row)
        if name=='providers.yaml':
            for k,v in d.items():add(k,v,'/'+k)
        for key in ['providers','candidates']:
            if isinstance(d,dict) and isinstance(d.get(key),list):
                for i,x in enumerate(d[key]):
                    if isinstance(x,dict) and 'id' in x:add(x['id'],x,f'/{key}/{i}')
            elif isinstance(d,dict) and isinstance(d.get(key),dict):
                for k,v in d[key].items():
                    if isinstance(v,dict):add(k,v,'/'+key+'/'+k)
        if isinstance(d,dict) and 'countries' in d:
            countries=d['countries']
            configs[name]['country_ids']=[x.get('code',x.get('id')) for x in countries] if isinstance(countries,list) else list(countries)
        if name=='source_admission.disabled.json':
            configs[name]['runtime_enabled']=d['runtime_enabled']
            configs[name]['all_candidates_disabled']=all(x['enabled'] is False and x['max_requests']==0 and x['max_cost_microusd']==0 for x in d['candidates'])
            configs[name]['candidate_count']=len(d['candidates'])
    symbols=[];routes=[];roots={}
    for base in ['src/verdantrock_leads','desktop/src','scripts','tests','config','migrations','migrations_osm','worker_migrations','acra_batch_migrations']:
        p=ROOT/base;roots[base]=dict(exists=p.is_dir(),files=sum(x.is_file() for x in p.rglob('*')) if p.is_dir() else 0)
    for p in (ROOT/'src/verdantrock_leads').rglob('*.py'):
        text=p.read_text('utf-8');tree=ast.parse(text)
        for node in ast.walk(tree):
            if isinstance(node,(ast.ClassDef,ast.FunctionDef,ast.AsyncFunctionDef)):
                symbols.append(dict(path=p.relative_to(ROOT).as_posix(),name=node.name,line=node.lineno,end=node.end_lineno,kind=type(node).__name__))
                for dec in getattr(node,'decorator_list',[]):
                    if isinstance(dec,ast.Call) and isinstance(dec.func,ast.Attribute) and dec.func.attr in ['get','post','put','patch','delete'] and dec.args and isinstance(dec.args[0],ast.Constant):
                        routes.append(dict(path=p.relative_to(ROOT).as_posix(),name=node.name,line=node.lineno,method=dec.func.attr.upper(),route=dec.args[0].value))
    issues=json.loads((ROOT/'docs/d6/issues.json').read_text('utf-8'))
    issue_rows=[dict(id=x['id'],status=x['status'],module=x.get('module'),cause=x.get('actual_cause'),remaining=x.get('remaining'),
                     code_locations=x.get('code_locations'),evidence=x.get('evidence'),history=x.get('history'),
                     scoped_reviews=x.get('scoped_reviews'),scoped_resolutions=x.get('scoped_resolutions')) for x in issues['issues']]
    dump('source-discovery.json',dict(task='LEAD-REAL-INGRESS-AUDIT-01',configs=configs,source_entries=discovered,
        note='Config entries are discovery records, not unique operational Providers; datasets, aliases and sources must be reconciled manually. No credentials checked.'))
    dump('code-symbol-index.json',dict(roots=roots,symbols=symbols,routes=routes))
    dump('historical-issue-snapshot.json',dict(source='docs/d6/issues.json',sha256=sha(ROOT/'docs/d6/issues.json'),count=len(issue_rows),issues=issue_rows))
    print(json.dumps(dict(source_entries=len(discovered),config_files=len(configs),python_symbols=len(symbols),api_routes=len(routes),historical_issues=len(issue_rows))))

TABLES=['companies','source_records','business_locations','business_entities','enterprise_entities','acra_candidates','acra_observations',
        'acra_runs','provider_identifiers','provider_runs','provider_usage','worker_plans','worker_runs','worker_events','worker_commands',
        'worker_sources','usage_request_context','business_ingress_meta','business_ingress_source_mode','business_ingress_receipts',
        'business_ingress_links','osm_objects','osm_places','osm_records','osm_assessments',
        'calls','changes','datasets','grants','industry_links','jobs','record_states','schema_history',
        'version_batches','version_calls','version_selections',
        'review_queue','source_observations','review_actions','relationships','objects','commands']
def schemas():
    # Safe pointer contains profile and UUID only. Never read desktop-connection,
    # settings, owner session, DPAPI file or process environment.
    pointer=ROOT/'data/test_tmp/windows-dev-local.json'
    current=json.loads(pointer.read_text('utf-8'))
    identity=current['workspace_id']
    if not re.fullmatch(r'[0-9a-f-]{36}',identity):raise ValueError('unsafe workspace pointer')
    daily=ROOT/'data/test_tmp'/('d1_3_'+identity)
    paths=[ROOT/'data'/n for n in ['leads.sqlite3','osm_leads.sqlite3','acra_tasks.sqlite3']]
    for directory in [daily,ROOT/'data/test_tmp/d1_3_d5cf0d0c-4bb4-455c-86b0-9f0fb1542bc1',ROOT/'data/test_tmp/d1_3_250104c4-0684-42fd-ba03-5afe774e5b4a']:
        paths += [directory/n for n in ['leads.sqlite3','osm_leads.sqlite3','worker.sqlite3','management.sqlite3','protocol.sqlite3','crm.sqlite3','material.sqlite3'] if (directory/n).is_file()]
    records=[]
    for p in paths:
        if not p.is_file():records.append(dict(path=p.relative_to(ROOT).as_posix(),status='MISSING'));continue
        if p.is_symlink() or p.stat().st_nlink!=1:raise ValueError('linked DB not read')
        start=sha(p)
        wal=p.with_name(p.name+'-wal');shm=p.with_name(p.name+'-shm')
        row=dict(path=p.relative_to(ROOT).as_posix(),sha256_before=start,bytes=p.stat().st_size,
                 wal_exists=wal.exists(),wal_bytes=wal.stat().st_size if wal.exists() else 0,
                 shm_exists_before=shm.exists(),read_mode='mode=ro&immutable=1; PRAGMA query_only=ON; no Store or migration')
        if row['wal_bytes']:
            row.update(status='BLOCKED_CURRENT_VIEW_WAL',reason='Immutable reads would ignore current WAL; not treating old pages as current evidence')
            records.append(row);continue
        con=sqlite3.connect(p.resolve().as_uri()+'?mode=ro&immutable=1',uri=True)
        try:
            con.execute('PRAGMA query_only=ON')
            master=con.execute("SELECT type,name,tbl_name,sql FROM sqlite_master WHERE name NOT LIKE 'sqlite_%' ORDER BY type,name").fetchall()
            row['schema']=[dict(type=x[0],name=x[1],table=x[2],sql=x[3]) for x in master]
            tables={x[1] for x in master if x[0]=='table'}
            row['user_version']=con.execute('PRAGMA user_version').fetchone()[0]
            row['quick_check']=con.execute('PRAGMA quick_check').fetchall()
            summaries={}
            for name in TABLES:
                if name not in tables:continue
                columns=[dict(cid=x[0],name=x[1],type=x[2],notnull=x[3],pk=x[5]) for x in con.execute(f'PRAGMA table_info("{name}")')]
                names={x['name'] for x in columns}
                item=dict(count=con.execute(f'SELECT count(*) FROM "{name}"').fetchone()[0],columns=columns,
                          foreign_keys=con.execute(f'PRAGMA foreign_key_list("{name}")').fetchall())
                for col in ['provider','source_provider','status','state','synthetic','review_status']:
                    if col in names:
                        item['by_'+col]=con.execute(f'SELECT "{col}",count(*) FROM "{name}" GROUP BY "{col}" LIMIT 30').fetchall()
                if name=='business_ingress_receipts' and 'receipt_json' in names:
                    item['receipt_scope_counts']=con.execute("""SELECT json_extract(receipt_json,'$.synthetic'),
                        json_extract(receipt_json,'$.production_authorized'),json_extract(receipt_json,'$.new_collection'),
                        json_extract(receipt_json,'$.storage_scope'),count(*) FROM business_ingress_receipts GROUP BY 1,2,3,4""").fetchall()
                if name=='acra_candidates' and 'dto_json' in names:
                    item['synthetic_counts']=con.execute("SELECT json_extract(dto_json,'$.synthetic'),count(*) FROM acra_candidates GROUP BY 1").fetchall()
                summaries[name]=item
            row['tables']=summaries
            row['migration_versions']={}
            for name,col in [('alembic_version','version_num'),('management_version','version'),('crm_version','version'),('material_version','version')]:
                if name in tables:row['migration_versions'][name]=[x[0] for x in con.execute(f'SELECT "{col}" FROM "{name}"')]
            row['status']='PASS_READ_ONLY_METADATA'
        finally:con.close()
        row['sha256_after']=sha(p);row['shm_exists_after']=shm.exists()
        if row['sha256_after']!=start or row['shm_exists_after']!=row['shm_exists_before']:raise RuntimeError('Database changed during read-only inspection; stop')
        records.append(row)
    dump('database-schema-audit.json',dict(task='LEAD-REAL-INGRESS-AUDIT-01',daily_workspace=daily.relative_to(ROOT).as_posix(),
         daily_profile=current['profile'],databases=records,limits='No business names, contacts, credentials, Owner SID, raw command payloads or authorisation bodies queried. Counts do not prove data rights or source truth.'))
    print(json.dumps(dict(databases=len(records),daily_workspace=str(daily.relative_to(ROOT)),states=dict(Counter(x['status'] for x in records)))))

if __name__=='__main__':{'inventory':inventory,'schemas':schemas}[sys.argv[1]]()
