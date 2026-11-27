"""Read-only SQLite and provenance audit. Never loads a Store, token or DPAPI key."""
import ast, csv, json, sqlite3
from datetime import datetime, timezone
from pathlib import Path
from audit import ROOT, OUT, dump, sha

NOW=datetime.now(timezone.utc)
COUNTS=['companies','business_locations','source_records','acra_candidates','acra_observations','provider_runs','provider_usage','worker_plans','worker_runs','worker_events','worker_commands','worker_authorizations','business_ingress_receipts','business_ingress_links','objects','commands','audit','osm_records']
OWNER_FIELDS=['employee_id','revoked','emergency_stopped','valid_until','fresh_auth_until','document_sha256','code_sha256','policy_id','policy_revision','subject_sha256','owner_employee_id','action']

def load(p): return json.loads(Path(p).read_text('utf-8-sig'))

def inspect_db(path):
    before=sha(path); wal=Path(str(path)+'-wal'); shm=Path(str(path)+'-shm')
    row=dict(path=path.relative_to(ROOT).as_posix(),absolute_path=str(path.resolve()),bytes=path.stat().st_size,sha256_before=before,
        wal_bytes=wal.stat().st_size if wal.exists() else 0,shm_exists_before=shm.exists(),hard_links=path.stat().st_nlink,
        mode='mode=ro&immutable=1; query_only; no Store initialization',status='PASS',counts={},bindings={},owners=[],pending=[])
    if row['wal_bytes']:
        row.update(status='BLOCKED',reason='Nonempty WAL: immutable main-file view could be stale; no checkpoint performed')
    else:
        con=sqlite3.connect(path.resolve().as_uri()+'?mode=ro&immutable=1',uri=True)
        con.row_factory=sqlite3.Row
        try:
            con.execute('PRAGMA query_only=ON')
            tables={r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            row['tables']=sorted(tables)
            row['schema_sha256']=__import__('hashlib').sha256(json.dumps([tuple(r) for r in con.execute('SELECT type,name,tbl_name,sql FROM sqlite_master ORDER BY type,name')]).encode()).hexdigest()
            row['quick_check']=[r[0] for r in con.execute('PRAGMA quick_check')]
            row['foreign_key_violations']=len(con.execute('PRAGMA foreign_key_check').fetchall())
            row['counts']={t:con.execute('SELECT count(*) FROM "'+t+'"').fetchone()[0] for t in COUNTS if t in tables}
            for table in ['alembic_version','management_version','business_ingress_meta','business_ingress_source_mode']:
                if table in tables:row['bindings'][table]=[dict(r) for r in con.execute('SELECT * FROM '+table)]
            if 'worker_meta' in tables:
                allowed=['authority_id','authority_path','mode','collection_management_path','usage_governance_company','queue_guard_version']
                row['bindings']['worker_meta']={r['key']:r['value'] for r in con.execute('SELECT key,value FROM worker_meta WHERE key IN ('+','.join('?' for _ in allowed)+')',allowed)}
            if 'objects' in tables:
                row['object_counts']={r[0]:r[1] for r in con.execute('SELECT kind,count(*) FROM objects GROUP BY kind')}
                fields=','.join("json_extract(value,'$."+f+"') AS "+f for f in OWNER_FIELDS)
                row['owners']=[dict(r) for r in con.execute("SELECT id,kind,revision,"+fields+" FROM objects WHERE kind IN ('owner_identity','owner_policy','owner_decision','owner_worker_binding')")]
                for obj in con.execute("SELECT id,revision,json_extract(value,'$.sha256') AS hash,json_extract(value,'$.payload') AS payload FROM objects WHERE kind='acra_csv_pending'"):
                    value=json.loads(obj['payload']);ret=value.get('retention_until');rows=value.get('rows',[])
                    row['pending'].append(dict(id=obj['id'],revision=obj['revision'],payload_sha256=obj['hash'],file_sha256=value.get('file_sha256'),
                        projection_sha256=value.get('projection_sha256'),synthetic=value.get('synthetic'),bytes=value.get('bytes'),metadata=value.get('metadata'),
                        statistics=value.get('statistics'),retention_until=ret,retention_current=bool(ret and datetime.fromisoformat(ret)>NOW),
                        fields=sorted({k for x in rows for k in x}),row_count=len(rows),grant=value.get('grant'),
                        uen_unique=len({x.get('uen') for x in rows})==len(rows),all_local_company=all(x.get('entity_type_description')=='Local Company' for x in rows),
                        ssic_values=sorted({x.get('primary_ssic_code','UNKNOWN') for x in rows}),status_values=sorted({x.get('entity_status_description','UNKNOWN') for x in rows})))
            if 'business_ingress_receipts' in tables:
                keys=['execution_id','plan_id','content_hash','snapshot_id','committed','synthetic','input_origin','production_authorized','storage_scope','candidate_ids','counts']
                row['receipts']=[{k:v.get(k) for k in keys} for r in con.execute('SELECT receipt_json FROM business_ingress_receipts') for v in [json.loads(r[0])]]
            if 'provider_usage' in tables:
                columns={r['name'] for r in con.execute('PRAGMA table_info(provider_usage)')}
                row['usage_columns']=sorted(columns)
                for field in ['status','state']:
                    if field in columns:row['usage_'+field]={str(r[0]):r[1] for r in con.execute('SELECT '+field+',count(*) FROM provider_usage GROUP BY '+field)}
        except sqlite3.DatabaseError as exc:
            row.update(status='BLOCKED',reason=type(exc).__name__+': metadata query unavailable')
        finally:con.close()
    row.update(sha256_after=sha(path),shm_exists_after=shm.exists())
    if row['sha256_after']!=before or shm.exists()!=row['shm_exists_before']:raise RuntimeError('Database changed during read-only inspection: '+row['path'])
    return row

def main():
    daily=load(ROOT/'data/test_tmp/windows-dev-local.json')['workspace_id']
    prior=load(ROOT/'docs/acceptance/lead-collection/evidence/lead_real_ingress_audit_01/database-schema-audit.json')
    paths={ROOT/x['path'] for x in prior['databases']}
    paths.update((ROOT/'data/test_tmp').glob('d1_3_*/*.sqlite3'))
    paths.update((ROOT/'data').glob('*.sqlite3'))
    paths.update((ROOT/'data/backups').glob('*.sqlite3'))
    protected=load(OUT/'baseline.json')['protection']
    for group in ['databases','prior_copies']:
        for r in protected['groups'][group]:
            p=Path(r['path'])
            if p.is_file():paths.add(p)
    results=[]
    for p in sorted(paths):
        results.append(inspect_db(p))
    dump('database-audit.json',dict(task='LRI-02',utc=NOW.isoformat(),daily_workspace_id=daily,databases=results,
        limits='All direct historical/desktop workspace and backup SQLite candidates plus protected migration copies; unrelated pytest throwaway databases are not formal targets. Nonempty WAL is BLOCKED, not a claim of freshness.'))
    # Source and identity metadata only; never open desktop-connection.json or owner-host.json.
    workspaces=[]
    for directory in sorted((ROOT/'data/test_tmp').glob('d1_3_*')):
        if not directory.is_dir():continue
        r=dict(path=directory.relative_to(ROOT).as_posix(),owner_host_exists=(directory/'owner-host.json').is_file(),owner_bound_exists=(directory/'owner-bound').exists(),owner_session_exists=(directory/'owner-session.dpapi').exists())
        for name,keys in [('settings.json',['mode','host','port','database','osm_database','worker_database','isolated_root','config_dir']),('d13-manifest.json',['directory','development_only','real_network_enabled','d8_mode','d12_mode','d6_mode','d18_mode','control_writes','configuration_writes'])]:
            p=directory/name
            if p.exists():
                value=load(p);r[name]={k:value.get(k) for k in keys}
        workspaces.append(r)
    dump('workspace-audit.json',dict(workspaces=workspaces,current_pointer=load(ROOT/'data/test_tmp/windows-dev-local.json'),last_launcher=load(ROOT/'data/test_tmp/windows-dev-launch.json'),
        host_verification='NOT RUN: DPAPI key, session and bearer were not opened. File presence is not trusted-host proof.'))
    # The registered source's expected hash is read from the existing literal, not by invoking intake.
    tree=ast.parse((ROOT/'src/verdantrock_leads/lead_collection/acra_csv.py').read_text('utf-8'))
    fn=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='registered_asset')
    call=next(n.value for n in fn.body if isinstance(n,ast.Return))
    literal={k.arg:ast.literal_eval(k.value) for k in call.keywords if isinstance(k.value,ast.Constant)}
    b=load(OUT/'baseline.json');candidates={ROOT/p for p in b['files'] if p.lower().endswith('.csv')}
    for d in ['data','data/received','data/acra','desktop/evidence/acra_csv','desktop/evidence/d19','desktop/evidence/d20']:
        if (ROOT/d).is_dir():candidates.update((ROOT/d).glob('*.csv'))
    asset_rows=[]
    for p in sorted(candidates):
        h=sha(p);asset_rows.append(dict(path=p.relative_to(ROOT).as_posix(),bytes=p.stat().st_size,sha256=h,matches_registered_real_csv=h==literal['sha256']))
    dump('csv-file-audit.json',dict(expected_registered_asset=literal,files=asset_rows,matching_files=[r for r in asset_rows if r['matches_registered_real_csv']],
        search_scope='Existing tracked/untracked CSV paths plus known source/evidence folders; no user Downloads or full-machine search; embedded pending projections are not complete CSV files.',
        real_file_presence='PASS' if any(r['matches_registered_real_csv'] for r in asset_rows) else 'UNKNOWN'))
    print(json.dumps(dict(databases=len(results),metadata_pass=sum(r['status']=='PASS' for r in results),metadata_blocked=sum(r['status']=='BLOCKED' for r in results),workspaces=len(workspaces),csv_candidates=len(asset_rows),real_csv_matches=sum(r['matches_registered_real_csv'] for r in asset_rows))),flush=True)

if __name__=='__main__':main()
