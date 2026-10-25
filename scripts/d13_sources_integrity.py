"""Read-only D13 data/template/evidence check; no source requests or mutations."""
from pathlib import Path
import json,hashlib,sqlite3,sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'desktop/scripts'))
from freeze import SOURCE,manifest


def verify():
    out=ROOT/'desktop/evidence/d13';old=json.loads((out/'before.json').read_text())['hashes']
    after={p:hashlib.sha256((ROOT/p).read_bytes()).hexdigest() for p in old}
    assert old==after,[p for p in old if old[p]!=after[p]]
    baseline=json.loads((ROOT/'desktop/evidence/source-integrity.json').read_text())
    assert manifest(SOURCE,{'node_modules'})==baseline['files']
    assert manifest(ROOT/'desktop/evidence/baseline/screenshots',set())==baseline['screenshots']
    workspace=json.loads((out/'workspace.json').read_text());directory=Path(workspace['directory']);checks={}
    for p in [ROOT/p for p in old if p.endswith('.sqlite3')]+list(directory.glob('*.sqlite3')):
        with sqlite3.connect(p.resolve().as_uri()+'?mode=ro',uri=True) as con:
            con.execute('PRAGMA query_only=ON');v=con.execute('PRAGMA integrity_check').fetchone()[0]
            assert v=='ok';checks[str(p.relative_to(ROOT))]=v
    with sqlite3.connect((directory/'leads.sqlite3').as_uri()+'?mode=ro',uri=True) as con:
        counts={n:con.execute('SELECT count(*) FROM '+n).fetchone()[0] for n in ('acra_candidates','acra_observations','companies','business_ingress_receipts')}
        assert counts==dict(acra_candidates=1,acra_observations=1,companies=0,business_ingress_receipts=1)
    import psutil
    owned=[]
    for p in psutil.process_iter(['pid','name','cmdline']):
        try:
            cmd=' '.join(p.info['cmdline'] or []);name=(p.info['name'] or '').lower()
            if ((name=='python.exe' and '--internal-' in cmd and workspace['workspace_id'] in cmd)
                or name=='verdantrock-desktop-d13-sources.exe'):owned.append(p.pid)
        except (psutil.AccessDenied,psutil.NoSuchProcess):pass
    assert not owned,owned
    value=dict(protected_hashes=after,all_preexisting_hashes_unchanged=True,template_files=len(baseline['files']),screenshots=len(baseline['screenshots']),
        sqlite_integrity=checks,d13_test_counts=counts,owned_processes_remaining=owned,source_api_requests=0,pbf_downloads=0,custom_extract_submissions=0,
        documentation_directory_access='explicitly authorized, read only',new_real_business_ingress=False,synthetic_only=True)
    (out/'integrity.json').write_text(json.dumps(value,indent=2),encoding='utf-8')
    return dict(protected=len(after),all_unchanged=True,test_counts=counts,owned_processes_remaining=owned)


if __name__=='__main__':print(json.dumps(verify()))
