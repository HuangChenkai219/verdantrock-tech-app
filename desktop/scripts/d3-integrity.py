"""Read-only D3 acceptance proof; never repairs or checkpoints protected stores."""
from pathlib import Path
import hashlib,json,sqlite3,sys,time

ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT/'desktop/scripts'))
from freeze import SOURCE,manifest
OUT=ROOT/'desktop/evidence/d3'
directory=Path(json.loads((OUT/'environment.json').read_text(encoding='utf-8-sig'))['directory'])
before=json.loads((OUT/'before.json').read_text(encoding='utf-8'))
formal={n:hashlib.sha256((ROOT/'data'/n).read_bytes()).hexdigest() for n in before['formal']}
assert formal==before['formal']
assert manifest(SOURCE,{'node_modules'})==before['template']
assert manifest(ROOT/'desktop/evidence/baseline/screenshots',set())==before['screenshots']
css=[n for n in before['template'] if n.startswith('src/') and n.endswith('.css')]
assert all(hashlib.sha256((ROOT/'desktop'/n).read_bytes()).hexdigest()==before['template'][n] for n in css)

def connection(path):
    con=sqlite3.connect(path.as_uri()+'?mode=ro',uri=True)
    con.execute('PRAGMA query_only=ON');return con

integrity={}
for path in [*(ROOT/'data'/n for n in formal),*directory.glob('*.sqlite3')]:
    with connection(path) as con:
        assert con.execute('PRAGMA integrity_check').fetchone()[0]=='ok',path
        assert con.execute('PRAGMA foreign_key_check').fetchall()==[],path
        integrity[str(path.relative_to(ROOT))]='ok'
with connection(ROOT/'data/leads.sqlite3') as original,connection(directory/'leads.sqlite3') as dev:
    candidates=original.execute('SELECT * FROM acra_candidates ORDER BY id').fetchall()
    assert candidates==dev.execute('SELECT * FROM acra_candidates ORDER BY id').fetchall()
    preserved={}
    for table in ['acra_actions','acra_runs','acra_calls','review_actions','provider_runs','provider_usage']:
        if not original.execute('SELECT 1 FROM sqlite_master WHERE name=?',(table,)).fetchone():continue
        old=original.execute('SELECT * FROM '+table).fetchall();new=set(dev.execute('SELECT * FROM '+table).fetchall())
        assert all(row in new for row in old),table;preserved[table]=len(old)
with connection(directory/'material.sqlite3') as con:
    counts=dict(con.execute('SELECT kind,count(*) FROM material_objects GROUP BY kind'))
    assert counts==dict(product=3,project=1,template=1,formula=1,trial=1,folder=1,file=1,plan=1,result=1),counts
    rows=[json.loads(v) for (v,) in con.execute('SELECT value FROM material_objects WHERE kind="trial"')]
    assert rows[0]['template_snapshot']['revision'] and rows[0]['formula_snapshot']['revision']
    blobs=con.execute('SELECT content,sha256,size FROM material_blobs').fetchall();assert len(blobs)==2
    for content,sha,size in blobs:assert len(content)==size and hashlib.sha256(content).hexdigest()==sha
    audit=con.execute('SELECT count(*) FROM material_audit').fetchone()[0]
    receipts=con.execute('SELECT count(*) FROM material_receipts').fetchone()[0]
    history=con.execute('SELECT count(*) FROM material_history').fetchone()[0]
    assert audit==receipts and audit>=history+2
    result=json.loads(con.execute('SELECT value FROM material_objects WHERE kind="result"').fetchone()[0])
    assert result['trial_snapshots'] and result['file_snapshots']
with connection(directory/'crm.sqlite3') as con:
    assert con.execute('SELECT count(*) FROM crm_objects WHERE kind="customer"').fetchone()[0]==1
    assert con.execute('SELECT count(*) FROM crm_active_links').fetchone()[0]==0
original_bytes=(directory/'material-research.pdf').read_bytes()
assert (directory/'d3-saved-v1.pdf').read_bytes()==original_bytes
assert (directory/'d3-historical-v1.pdf').read_bytes()==original_bytes
assert (directory/'version2/material-research.pdf').read_bytes()!=original_bytes

binary=(ROOT/'desktop/artifacts/windows/verdantrock-desktop-d3.exe').read_bytes()
sha=hashlib.sha256(binary).hexdigest();e2e=json.loads((OUT/'e2e.json').read_text(encoding='utf-8'))
assert e2e['completed'] and all(e2e['checks'].values()) and len(e2e['routes'])==22 and not e2e['pageErrors']
assert sha==e2e['exeSha256']
tokens=json.loads((directory/'dev-sessions.json').read_text(encoding='utf-8'))['tokens'].values()
bundle=[p.read_bytes() for p in (ROOT/'desktop/dist').rglob('*') if p.is_file()]
assert not any(token.encode() in data for token in tokens for data in [binary,*bundle])
assert not any(p.suffix in {'.sqlite3','.sqlite','.db'} for p in (ROOT/'desktop/dist').rglob('*'))
assert not json.loads((ROOT/'desktop/src-tauri/tauri.conf.json').read_text(encoding='utf-8'))['bundle']['resources']
for _ in range(100):
    if (directory/'supervisor-receipt.json').exists():break
    time.sleep(.2)
supervisor=json.loads((directory/'supervisor-receipt.json').read_text(encoding='utf-8'))
assert supervisor['owned_children_stopped'] and supervisor['formal_databases_unchanged'] and supervisor['external_http_requests']==0
result=dict(formal_databases_unchanged=True,formal_sha256=formal,template_files_unchanged=len(before['template']),
    screenshots_unchanged=len(before['screenshots']),original_css_unchanged=len(css),sqlite_integrity=integrity,
    historical_candidates=len(candidates),historical_candidate_rows_and_sales_unchanged=True,history_preserved=preserved,
    material_counts=counts,material_audit=audit,material_receipts=receipts,material_history=history,immutable_file_blobs=len(blobs),
    native_saved_and_historical_bytes_verified=True,original_uploaded_files_preserved=True,
    native_checks=len(e2e['checks']),routes_checked=len(e2e['routes']),tokens_absent_from_bundle=True,sqlite_bundled=False,
    native_permissions=json.loads((ROOT/'desktop/src-tauri/capabilities/main.json').read_text(encoding='utf-8'))['permissions'],
    external_provider_requests=0,owned_children_stopped=True,exe_sha256=sha,production_ready=False)
(OUT/'integrity.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
print(json.dumps(result,indent=2))
