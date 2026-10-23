"""Read-only D7 protection and committed-target verification; no repairs."""
from pathlib import Path
import hashlib,json,sqlite3,sys
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'desktop/scripts'))
from freeze import SOURCE,manifest
OUT=ROOT/'desktop/evidence/d7'
before=json.loads((OUT/'before.json').read_text(encoding='utf-8'))
workspace=json.loads((OUT/'workspace-r2.json').read_text(encoding='utf-8'))
directory=Path(workspace['directory']);assert directory.parent==ROOT/'data/test_tmp'
digest=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
print('checking protected files',flush=True)
formal={n:digest(ROOT/'data'/n) for n in before['formal']};assert formal==before['formal']
assert manifest(SOURCE,{'node_modules'})==before['template']
assert manifest(ROOT/'desktop/evidence/baseline/screenshots',set())==before['screenshots']
for name,value in before['existing_isolated_databases'].items():assert digest(ROOT/name)==value,name
for name,value in before['artifacts'].items():assert digest(ROOT/'desktop/artifacts/windows'/name)==value,name

def connect(path):
    con=sqlite3.connect(path.resolve().as_uri()+'?mode=ro',uri=True);con.execute('PRAGMA query_only=ON');return con

integrity={}
for p in [*(ROOT/'data'/n for n in formal),*directory.glob('*.sqlite3')]:
    with connect(p) as c:
        assert c.execute('PRAGMA integrity_check').fetchall()==[('ok',)]
        assert c.execute('PRAGMA foreign_key_check').fetchall()==[]
        integrity[str(p.relative_to(ROOT))]='ok'
unchanged={}
with connect(ROOT/'data/leads.sqlite3') as original,connect(directory/'leads.sqlite3') as dev:
    for table in ['acra_candidates','acra_actions','acra_observations','acra_calls','acra_runs','rights_grants','companies','business_locations','source_records','field_actions']:
        if not original.execute('SELECT 1 FROM sqlite_master WHERE name=?',(table,)).fetchone():continue
        rows=original.execute('SELECT * FROM '+table+' ORDER BY rowid').fetchall()
        assert rows==dev.execute('SELECT * FROM '+table+' ORDER BY rowid').fetchall(),table
        unchanged[table]=len(rows)
    assert dev.execute("SELECT count(*) FROM test_ingress_observations WHERE provider='osm'").fetchone()[0]==0
with connect(ROOT/'data/osm_leads.sqlite3') as old,connect(directory/'osm_leads.sqlite3') as dev:
    assert old.execute('SELECT * FROM osm_records ORDER BY source_record_id').fetchall()==dev.execute('SELECT * FROM osm_records ORDER BY source_record_id').fetchall()
for name,table in [('crm.sqlite3','crm_objects'),('material.sqlite3','material_objects')]:
    with connect(directory/name) as c:assert c.execute('SELECT count(*) FROM '+table).fetchone()[0]==0
targets={}
for source,name,expected in [('osm','osm_leads.sqlite3',2),('overture','leads.sqlite3',1)]:
    with connect(directory/name) as c:
        assert c.execute('SELECT count(*) FROM test_ingress_candidates').fetchone()[0]==expected
        receipts=[json.loads(r[0]) for r in c.execute('SELECT receipt_json FROM test_ingress_receipts')]
        assert len(receipts)==1 and all(r['committed'] and not r['business_ingested'] for r in receipts)
        assert c.execute('SELECT count(*) FROM test_ingress_audit').fetchone()[0]==1
        targets[source]=dict(persisted_test_candidates=expected,receipts=receipts)
run=json.loads((directory/'d4-run.json').read_text(encoding='utf-8'));assert run['state']=='stopped'
owned=json.loads((directory/'d4-runs'/run['run_id']/'receipt.json').read_text(encoding='utf-8'))
assert owned['owned_children_stopped'] and owned['external_http_requests']==0
with connect(directory/'worker.sqlite3') as c:
    compiled=[json.loads(r[1]) for r in c.execute("SELECT spec_json,receipt_json FROM worker_runs WHERE status='completed'") if json.loads(r[0])['handler']=='offline_compiled']
    assert len(compiled)==2 and all(r['actual_requests']==0 for r in compiled)
result=dict(formal_unchanged=True,formal_sha256=formal,template_files_unchanged=len(before['template']),
    baseline_screenshots_unchanged=len(before['screenshots']),existing_isolated_databases_unchanged=len(before['existing_isolated_databases']),
    historical_exes_unchanged=len(before['artifacts']),database_integrity=integrity,business_tables_unchanged=unchanged,
    historical_osm_records_unchanged=True,odbl_partition_isolated=True,new_crm_material_empty=True,
    targets=targets,compiled_completed_runs=2,owned_processes_stopped=True,external_http_requests=0,
    network_scope='owned processes and actual request ledgers, not machine-wide packet capture',
    final_exe_sha256=digest(ROOT/'desktop/artifacts/windows/verdantrock-desktop-d7-r2.exe'))
(OUT/'integrity.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
print(json.dumps({k:v for k,v in result.items() if k not in ['targets','database_integrity']},ensure_ascii=True,indent=2))
