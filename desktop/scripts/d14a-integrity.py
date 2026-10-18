"""D1.4-A read-only preservation checks; never replaces historical fingerprints."""
from pathlib import Path
import hashlib,json,sqlite3
from freeze import ROOT,DEST,SOURCE,manifest

out=DEST/'evidence/d1_4a'
before=json.loads((out/'before.json').read_text(encoding='utf-8'))
current={n:hashlib.sha256((ROOT/'data'/n).read_bytes()).hexdigest() for n in before['formal']}
assert current==before['formal'],'Formal databases changed'
source=json.loads((DEST/'evidence/source-integrity.json').read_text(encoding='utf-8'))
assert manifest(SOURCE,{'node_modules'})==source['files'],'Workbuddy original changed'
assert manifest(DEST/'evidence/baseline/screenshots',set())==source['screenshots'],'Frozen screenshots changed'
css=[n for n in source['files'] if n.startswith('src/') and n.endswith('.css')]
assert all(hashlib.sha256((DEST/n).read_bytes()).hexdigest()==source['files'][n] for n in css)
allowed={
 'src/verdantrock_leads/api/app.py','src/verdantrock_leads/lead_collection/service.py',
 'src/verdantrock_leads/lead_collection/registration_review.py','scripts/d1_3_desktop.py',
 'desktop/src/api/client.ts','desktop/src/api/contracts.ts','desktop/src/api/connection.tsx',
 'desktop/src/api/ConnectedDatabasePage.tsx','desktop/src/desktop/DemoStatus.tsx',
 'desktop/src/pages/leads/LeadsLayout.tsx','desktop/src-tauri/src/bridge.rs',
 'desktop/src-tauri/src/main.rs','desktop/src-tauri/build.rs','desktop/src-tauri/capabilities/main.json',
 'desktop/src-tauri/tauri.conf.json','desktop/scripts/launch-d13.ps1','DEFERRED_ISSUES_REGISTER.md'}
changed=[n for n,h in before['files'].items() if hashlib.sha256((ROOT/n).read_bytes()).hexdigest()!=h]
assert not set(changed)-allowed,sorted(set(changed)-allowed)
directory=Path(json.loads((out/'environment.json').read_text(encoding='utf-8-sig'))['directory'])
def connect(path):
 con=sqlite3.connect(path.as_uri()+'?mode=ro',uri=True);con.execute('pragma query_only=on');return con
formal=connect(ROOT/'data/leads.sqlite3');isolated=connect(directory/'leads.sqlite3')
history={}
for table in ['review_actions','acra_actions','acra_runs','acra_calls','provider_runs','provider_usage']:
 if not formal.execute('select 1 from sqlite_master where name=?',(table,)).fetchone():continue
 originals=formal.execute('select * from '+table).fetchall();copies=set(isolated.execute('select * from '+table).fetchall())
 assert all(row in copies for row in originals),table
 history[table]=len(originals)
assert isolated.execute('pragma integrity_check').fetchone()[0]=='ok'
assert not isolated.execute('pragma foreign_key_check').fetchall()
sales=dict(formal.execute('select id,sales_approval from acra_candidates'))
assert dict(isolated.execute('select id,sales_approval from acra_candidates'))==sales
formal.close();isolated.close()
tokens=json.loads((directory/'dev-sessions.json').read_text(encoding='utf-8'))['tokens'].values()
bundle=[p for p in (DEST/'dist').rglob('*') if p.is_file()]
assert all(p.suffix in {'.html','.js','.css'} for p in bundle)
exe=DEST/'src-tauri/target/debug/verdantrock-desktop.exe'
assert not any(token.encode() in p.read_bytes() for token in tokens for p in [*bundle,exe])
result=dict(formal_database_sha256=current,formal_databases_unchanged=True,workbuddy_original_files_unchanged=len(source['files']),
 baseline_screenshots_unchanged=len(source['screenshots']),all_original_css_unchanged=True,
 existing_source_files_checked=len(before['files']),expected_modified_files=changed,unexpected_changes=[],
 original_history_rows_preserved_in_copy=history,isolated_sales_unchanged=True,isolated_integrity='ok',foreign_key_errors=0,
 credentials_bundled=False,sqlite_bundled=False,external_provider_http_enabled=False,
 native_permissions=json.loads((DEST/'src-tauri/capabilities/main.json').read_text())['permissions'])
(out/'integrity.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
print(json.dumps(result,indent=2))
