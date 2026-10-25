"""D16 historical protection check, read-only SQLite and original function AST."""
from pathlib import Path
from hashlib import sha256
import ast,json,sqlite3,sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'desktop/scripts'))


def verify():
    from freeze import SOURCE,manifest
    out=ROOT/'desktop/evidence/d16';before=json.loads((out/'before.json').read_text());old=before['hashes']
    after={n:sha256((ROOT/n).read_bytes()).hexdigest() for n in old}
    assert old==after,[n for n in old if old[n]!=after[n]]
    p=ROOT/'src/verdantrock_leads/lead_collection/acra_reception.py';text=p.read_text()
    node=next(n for n in ast.parse(text).body if isinstance(n,ast.FunctionDef) and n.name=='capture_authority')
    assert sha256(ast.get_source_segment(text,node).encode()).hexdigest()==before['capture_authority_sha256']
    baseline=json.loads((ROOT/'desktop/evidence/source-integrity.json').read_text())
    assert manifest(SOURCE,{'node_modules'})==baseline['files']
    assert manifest(ROOT/'desktop/evidence/baseline/screenshots',set())==baseline['screenshots']
    checks={}
    for n in old:
        if n.endswith('.sqlite3'):
            with sqlite3.connect((ROOT/n).resolve().as_uri()+'?mode=ro',uri=True) as con:
                con.execute('PRAGMA query_only=ON');checks[n]=con.execute('PRAGMA integrity_check').fetchone()[0];assert checks[n]=='ok'
    assert not (ROOT/'desktop/evidence/d15_trial').exists() and not (ROOT/'data/test_tmp/d15_acra_capture').exists()
    value=dict(all_protected_hashes_unchanged=True,protected_files=len(old),sqlite_integrity=checks,
        original_capture_authority_unchanged=True,d14_d15_evidence_unchanged=True,workbuddy_files=len(baseline['files']),screenshots=len(baseline['screenshots']),
        new_source_gets=0,real_projection_count=0,real_seal_count=0,real_worker_commit_count=0,
        real_native_query_verified=False,new_owner_or_network_approval_installed=False,production_ready=False)
    (out/'integrity.json').write_text(json.dumps(value,indent=2)+'\n',encoding='utf-8')
    return {k:v for k,v in value.items() if k!='sqlite_integrity'}


if __name__=='__main__':print(json.dumps(verify()))
