"""D5 read-only proof. Never checkpoints, migrates or repairs protected stores."""
from pathlib import Path
import hashlib,json,sqlite3,sys
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'desktop/scripts'))
from freeze import SOURCE,manifest
OUT=ROOT/'desktop/evidence/d5'
before=json.loads((OUT/'before.json').read_text(encoding='utf-8'))
e2e=json.loads((OUT/'e2e.json').read_text(encoding='utf-8'))
assert e2e['completed'] is True
hashfile=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
formal={n:hashfile(ROOT/'data'/n) for n in before['formal']}
assert formal==before['formal']
assert manifest(SOURCE,{'node_modules'})==before['template']
assert manifest(ROOT/'desktop/evidence/baseline/screenshots',set())==before['screenshots']
old={n:hashfile(ROOT/n) for n in before['existing_isolated_databases']}
assert old==before['existing_isolated_databases']
css=[n for n in before['template'] if n.startswith('src/') and n.endswith('.css')]
assert all(hashfile(ROOT/'desktop'/n)==before['template'][n] for n in css)
directory=ROOT/'data/test_tmp'/('d1_3_'+e2e['workspace'])
def readonly(path):
    con=sqlite3.connect(path.as_uri()+'?mode=ro',uri=True);con.execute('PRAGMA query_only=ON');return con
checks={}
for path in [*(ROOT/'data'/n for n in formal),*directory.glob('*.sqlite3')]:
    with readonly(path) as con:
        assert con.execute('PRAGMA integrity_check').fetchone()[0]=='ok'
        assert con.execute('PRAGMA foreign_key_check').fetchall()==[]
        checks[str(path.relative_to(ROOT))]='ok'
with readonly(ROOT/'data/leads.sqlite3') as original,readonly(directory/'leads.sqlite3') as dev:
    assert original.execute('SELECT * FROM acra_candidates ORDER BY id').fetchall()==dev.execute('SELECT * FROM acra_candidates ORDER BY id').fetchall()
    unchanged={}
    for table in ('acra_calls','acra_runs','provider_runs','provider_usage','rights_grants'):
        if not original.execute('SELECT 1 FROM sqlite_master WHERE name=?',(table,)).fetchone():continue
        prior=original.execute('SELECT * FROM '+table+' ORDER BY rowid').fetchall()
        assert prior==dev.execute('SELECT * FROM '+table+' ORDER BY rowid').fetchall(),table
        unchanged[table]=len(prior)
    assert dev.execute('SELECT count(*) FROM acra_candidates').fetchone()[0]==7
with readonly(directory/'crm.sqlite3') as con:assert con.execute('SELECT count(*) FROM crm_objects').fetchone()[0]==0
with readonly(directory/'material.sqlite3') as con:assert con.execute('SELECT count(*) FROM material_objects').fetchone()[0]==0
run=json.loads((directory/'d4-run.json').read_text(encoding='utf-8'))
assert run['state']=='stopped'
receipt=json.loads((directory/'d4-runs'/run['run_id']/'receipt.json').read_text(encoding='utf-8'))
assert receipt['external_http_requests']==0 and receipt['owned_children_stopped'] is True
result=dict(formal_unchanged=True,formal_sha256=formal,template_files_unchanged=len(before['template']),baseline_screenshots_unchanged=len(before['screenshots']),existing_isolated_databases_unchanged=len(old),css_unchanged=len(css),database_integrity=checks,all_seven_candidates_preserved=True,collection_and_rights_tables_unchanged=unchanged,new_crm_material_empty=True,owned_processes_stopped=True,external_http_requests=0,exe_sha256=hashfile(ROOT/'desktop/artifacts/windows/verdantrock-desktop-d5.exe'))
assert result['exe_sha256']==e2e['exeSha256']
(OUT/'integrity.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
print(json.dumps(result,ensure_ascii=False,indent=2))
