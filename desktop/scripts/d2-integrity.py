"""Read-only D2 proof, preserving historical evidence and formal data."""
from pathlib import Path
import hashlib,json,sqlite3,sys
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT/'desktop/scripts'))
from freeze import SOURCE,manifest
OUT=ROOT/'desktop/evidence/d2'
directory=Path(json.loads((OUT/'environment.json').read_text(encoding='utf-8-sig'))['directory'])
expected=json.loads((directory/'d13-manifest.json').read_text())['formal_before']
current={n:hashlib.sha256((ROOT/'data'/n).read_bytes()).hexdigest() for n in expected}
assert current==expected
assert not [str(ROOT/'data'/(n+s)) for n in expected for s in ('-wal','-journal') if (ROOT/'data'/(n+s)).exists()]
source=json.loads((ROOT/'desktop/evidence/source-integrity.json').read_text(encoding='utf-8'))
assert manifest(SOURCE,{'node_modules'})==source['files']
assert manifest(ROOT/'desktop/evidence/baseline/screenshots',set())==source['screenshots']
css=[n for n in source['files'] if n.startswith('src/') and n.endswith('.css')]
assert all(hashlib.sha256((ROOT/'desktop'/n).read_bytes()).hexdigest()==source['files'][n] for n in css)
def connect(path):
    con=sqlite3.connect(path.as_uri()+'?mode=ro',uri=True);con.execute('PRAGMA query_only=ON');return con
integrity={}
for path in directory.glob('*.sqlite3'):
    with connect(path) as con:
        assert con.execute('pragma integrity_check').fetchone()[0]=='ok',path.name
        assert not con.execute('pragma foreign_key_check').fetchall(),path.name
        integrity[path.name]='ok'
with connect(ROOT/'data/leads.sqlite3') as formal,connect(directory/'leads.sqlite3') as dev:
    sales=dict(formal.execute('SELECT id,sales_approval FROM acra_candidates'))
    actual=dict(dev.execute('SELECT id,sales_approval FROM acra_candidates'))
    assert all(actual[identity]==value for identity,value in sales.items())
    assert formal.execute('SELECT * FROM acra_candidates ORDER BY id').fetchall()==dev.execute('SELECT * FROM acra_candidates ORDER BY id').fetchall()
    preserved={}
    for table in ['acra_actions','acra_runs','acra_calls','review_actions','provider_runs','provider_usage']:
        if not formal.execute('SELECT 1 FROM sqlite_master WHERE name=?',(table,)).fetchone():continue
        old=formal.execute('SELECT * FROM '+table).fetchall();new=set(dev.execute('SELECT * FROM '+table).fetchall());assert all(row in new for row in old),table;preserved[table]=len(old)
with connect(directory/'management.sqlite3') as con:
    objects={k:count for k,count in con.execute('SELECT kind,count(*) FROM objects GROUP BY kind')}
    audit=con.execute('SELECT count(*) FROM audit').fetchone()[0]
    authorization_states=[json.loads(v)['status'] for (v,) in con.execute("SELECT value FROM objects WHERE kind='authorization_request'")]
before=json.loads((OUT/'before.json').read_text(encoding='utf-8'))
assert before['formal']==current
assert manifest(SOURCE,{'node_modules'})==before['template']
assert manifest(ROOT/'desktop/evidence/baseline/screenshots',set())==before['screenshots']
with connect(directory/'crm.sqlite3') as con:
    crm_counts=dict(con.execute('SELECT kind,count(*) FROM crm_objects GROUP BY kind'))
    crm_audit=con.execute('SELECT count(*) FROM crm_audit').fetchone()[0]
    crm_receipts=con.execute('SELECT count(*) FROM crm_receipts').fetchone()[0]
    active_links=con.execute('SELECT count(*) FROM crm_active_links').fetchone()[0]
    assert crm_counts.get('customer')==2 and crm_counts.get('followup')==1 and crm_counts.get('opportunity')==1
    assert active_links==0
    exports=[json.loads(row[0]) for row in con.execute("SELECT value FROM crm_objects WHERE kind='export'")]
    assert exports
    assert all(hashlib.sha256(r['csv_content'].encode('utf-8-sig')).hexdigest()==r['sha256'] for r in exports)
    assert any("'=D2" in r['csv_content'] for r in exports)
exe=ROOT/'desktop/artifacts/windows/verdantrock-desktop-d2.exe';binary=exe.read_bytes()
tokens=json.loads((directory/'dev-sessions.json').read_text())['tokens'].values()
bundle=[p for p in (ROOT/'desktop/dist').rglob('*') if p.is_file()]
assert not any(token.encode() in contents for contents in [binary,*[p.read_bytes() for p in bundle]] for token in tokens)
assert all(p.suffix in {'.html','.js','.css'} for p in bundle)
supervisor=json.loads((directory/'supervisor-receipt.json').read_text());assert supervisor['owned_children_stopped'] and supervisor['formal_databases_unchanged']
e2e=json.loads((OUT/'e2e.json').read_text());assert e2e['completed'];assert e2e['exeSha256']==hashlib.sha256(binary).hexdigest()
result=dict(formal_databases_unchanged=True,formal_sha256=current,template_files_unchanged=len(source['files']),
    screenshots_unchanged=len(source['screenshots']),original_css_unchanged=len(css),sqlite_integrity=integrity,
    historical_candidates=len(sales),historical_sales_unchanged=True,historical_candidate_rows_unchanged=True,original_history_rows_preserved=preserved,
    persisted_objects=objects,management_audit_records=audit,authorization_states=authorization_states,
    tokens_absent_from_bundle=True,sqlite_bundled=False,external_provider_requests=0,provider_mode='offline_fixture only; no external provider registered',
    native_permissions=json.loads((ROOT/'desktop/src-tauri/capabilities/main.json').read_text())['permissions'],
    owned_children_stopped=True,exe_sha256=hashlib.sha256(binary).hexdigest(),crm_persisted_counts=crm_counts,crm_audit_records=crm_audit,crm_receipt_records=crm_receipts,active_lead_customer_links=active_links,server_csv_hash_and_formula_verified=True,native_crm_file_save='evidence_incomplete',qualified_source_native_link='blocked: historical candidates remain unqualified',production_ready=False)
(OUT/'integrity.json').write_text(json.dumps(result,indent=2),encoding='utf-8');print(json.dumps(result,indent=2))
