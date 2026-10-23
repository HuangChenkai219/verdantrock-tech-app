"""Read-only final D6 protection checks. Never checkpoints or repairs SQLite."""
from pathlib import Path
import hashlib,json,sqlite3,sys
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'desktop/scripts'))
from freeze import SOURCE,manifest
OUT=ROOT/'desktop/evidence/d6'
before=json.loads((OUT/'before.json').read_text(encoding='utf-8'))
workspace=json.loads((OUT/'workspace.json').read_text(encoding='utf-8'))
directory=Path(workspace['directory'])
digest=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
assert directory.parent==ROOT/'data/test_tmp' and directory.name=='d1_3_'+workspace['workspace_id']
print('checking protected files',flush=True)
formal={n:digest(ROOT/'data'/n) for n in before['formal']};assert formal==before['formal']
assert manifest(SOURCE,{'node_modules'})==before['template']
assert manifest(ROOT/'desktop/evidence/baseline/screenshots',set())==before['screenshots']
old={n:digest(ROOT/n) for n in before['existing_isolated_databases']}
assert old==before['existing_isolated_databases']
exe_key='artifacts'
assert {n:digest(ROOT/'desktop/artifacts/windows'/n) for n in before[exe_key]}==before[exe_key]

def readonly(path):
    con=sqlite3.connect(path.as_uri()+'?mode=ro',uri=True);con.execute('PRAGMA query_only=ON');return con

checks={}
for path in [*(ROOT/'data'/n for n in formal),*directory.glob('*.sqlite3')]:
    with readonly(path) as con:
        assert con.execute('PRAGMA integrity_check').fetchall()==[('ok',)]
        assert con.execute('PRAGMA foreign_key_check').fetchall()==[]
        checks[str(path.relative_to(ROOT))]='ok'
with readonly(ROOT/'data/leads.sqlite3') as original,readonly(directory/'leads.sqlite3') as dev:
    assert original.execute('SELECT * FROM acra_candidates ORDER BY id').fetchall()==dev.execute('SELECT * FROM acra_candidates ORDER BY id').fetchall()
    unchanged={}
    for table in ('acra_calls','acra_runs','provider_runs','provider_usage','rights_grants'):
        if not original.execute('SELECT 1 FROM sqlite_master WHERE name=?',(table,)).fetchone():continue
        rows=original.execute('SELECT * FROM '+table+' ORDER BY rowid').fetchall()
        assert rows==dev.execute('SELECT * FROM '+table+' ORDER BY rowid').fetchall(),table
        unchanged[table]=len(rows)
    assert dev.execute('SELECT count(*) FROM acra_candidates').fetchone()[0]==7
    fields=dev.execute('SELECT action,actor,reason FROM field_actions ORDER BY created_at,id').fetchall()
    email=dev.execute('SELECT email FROM companies WHERE internal_id=?',(workspace['fields']['company_id'],)).fetchone()[0]
    assert fields and email is None
for name,table in [('crm.sqlite3','crm_objects'),('material.sqlite3','material_objects')]:
    with readonly(directory/name) as con:assert con.execute('SELECT count(*) FROM '+table).fetchone()[0]==0
run=json.loads((directory/'d4-run.json').read_text(encoding='utf-8'));assert run['state']=='stopped'
receipt=json.loads((directory/'d4-runs'/run['run_id']/'receipt.json').read_text(encoding='utf-8'))
assert receipt['owned_children_stopped'] is True and receipt['external_http_requests']==0
with readonly(directory/'worker.sqlite3') as con:
    completed=con.execute("SELECT status,spec_json,receipt_json FROM worker_runs WHERE status='completed'").fetchall()
    compiled=[json.loads(r[2]) for r in completed if json.loads(r[1])['handler']=='offline_compiled']
    assert len(compiled)==2 and all(r['actual_requests']==0 for r in compiled)
result=dict(formal_unchanged=True,formal_sha256=formal,template_files_unchanged=len(before['template']),
    baseline_screenshots_unchanged=len(before['screenshots']),existing_isolated_databases_unchanged=len(old),
    historical_exes_unchanged=len(before[exe_key]),database_integrity=checks,all_seven_candidates_preserved=True,
    collection_and_rights_tables_unchanged=unchanged,new_crm_material_empty=True,field_actions=len(fields),
    field_email_restored=True,compiled_completed_runs=2,owned_processes_stopped=True,external_http_requests=0,
    network_scope='owned D6 processes and request ledgers; not a machine-wide packet capture',
    final_exe_sha256=digest(ROOT/'desktop/artifacts/windows/verdantrock-desktop-d6-r2.exe'))
(OUT/'integrity.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
print(json.dumps(result,ensure_ascii=False,indent=2))
