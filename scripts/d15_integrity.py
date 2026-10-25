"""D15 read-only protection verification. Never migrate/checkpoint source DBs."""
from pathlib import Path
from hashlib import sha256
import json,sqlite3,sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'desktop/scripts'))


def verify():
    from freeze import SOURCE,manifest
    out=ROOT/'desktop/evidence/d15'
    old=json.loads((out/'before.json').read_text())['hashes']
    hashes={n:sha256((ROOT/n).read_bytes()).hexdigest() for n in old}
    assert hashes==old,[n for n in old if hashes[n]!=old[n]]
    baseline=json.loads((ROOT/'desktop/evidence/source-integrity.json').read_text())
    assert manifest(SOURCE,{'node_modules'})==baseline['files']
    assert manifest(ROOT/'desktop/evidence/baseline/screenshots',set())==baseline['screenshots']
    checks={}
    for n in old:
        if not n.endswith('.sqlite3'):continue
        with sqlite3.connect((ROOT/n).resolve().as_uri()+'?mode=ro',uri=True) as con:
            con.execute('PRAGMA query_only=ON')
            checks[n]=con.execute('PRAGMA integrity_check').fetchone()[0]
            assert checks[n]=='ok'
    assert all(sha256((ROOT/n).read_bytes()).hexdigest()==old[n] for n in old)
    assert not (ROOT/'desktop/evidence/d15_trial').exists()
    assert not (ROOT/'data/test_tmp/d15_acra_capture').exists()
    result=dict(all_protected_hashes_unchanged=True,protected_files=len(old),protected_hashes=hashes,
        sqlite_integrity=checks,workbuddy_files=len(baseline['files']),screenshots=len(baseline['screenshots']),
        d14_evidence_unchanged=True,original_capture_authority_unchanged=True,new_source_requests=0,
        fresh_owner_or_network_approval_installed=False,new_trial_intent_created=False,new_real_business_ingress=False,
        d15_native_validation=False)
    (out/'integrity.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
    return {k:v for k,v in result.items() if k not in ('protected_hashes','sqlite_integrity')}


if __name__=='__main__':print(json.dumps(verify()))
