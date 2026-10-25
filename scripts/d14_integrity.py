"""Read-only D14 protection check. Does not create an authorization or request."""
from pathlib import Path
import hashlib,json,sqlite3,sys

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'src'),str(ROOT/'desktop/scripts')]


def verify():
    from freeze import SOURCE,manifest
    from verdantrock_leads.lead_collection.acra_capture_host import OUT,PAYLOAD,status
    evidence=ROOT/'desktop/evidence/d14';before=json.loads((evidence/'before.json').read_text())['hashes']
    after={p:hashlib.sha256((ROOT/p).read_bytes()).hexdigest() for p in before}
    assert before==after,[p for p in before if before[p]!=after[p]]
    baseline=json.loads((ROOT/'desktop/evidence/source-integrity.json').read_text())
    assert manifest(SOURCE,{'node_modules'})==baseline['files']
    assert manifest(ROOT/'desktop/evidence/baseline/screenshots',set())==baseline['screenshots']
    databases={}
    for name in before:
        if not name.endswith('.sqlite3'):continue
        with sqlite3.connect((ROOT/name).resolve().as_uri()+'?mode=ro',uri=True) as con:
            con.execute('PRAGMA query_only=ON');result=con.execute('PRAGMA integrity_check').fetchone()[0]
            assert result=='ok';databases[name]=result
    assert not OUT.exists() and not PAYLOAD.exists(),'Real capture/approval area unexpectedly created'
    host=status();assert not host['attempt_consumed'] and not host['owner_approval_installed'] and not host['network_permission_installed']
    exe=ROOT/'desktop/artifacts/windows/verdantrock-desktop-d13-sources.exe'
    exe_sha=hashlib.sha256(exe.read_bytes()).hexdigest()
    assert exe_sha==json.loads((ROOT/'desktop/evidence/d13/e2e.json').read_text())['exeSha256']
    import psutil
    owned=[]
    for process in psutil.process_iter(['pid','name','cmdline']):
        try:
            if process.info['name'].lower()=='python.exe' and any(str(arg).endswith('d14_acra_once.py') for arg in process.info['cmdline'] or []) and '--child' in process.info['cmdline']:
                owned.append(process.pid)
        except (psutil.AccessDenied,psutil.NoSuchProcess):pass
    assert not owned
    value=dict(all_protected_hashes_unchanged=True,protected_hashes=after,sqlite_integrity=databases,workbuddy_files=len(baseline['files']),screenshots=len(baseline['screenshots']),
        real_capture_directory_created=False,real_approvals_installed=False,source_http_attempts=0,new_real_business_ingress=False,
        real_windows_readback_verified=False,previous_desktop_binary_unchanged=exe_sha,owned_capture_processes=owned)
    (evidence/'integrity.json').write_text(json.dumps(value,indent=2),encoding='utf-8')
    return dict(protected_files=len(after),protected_databases=len(databases),all_unchanged=True,real_http_attempts=0)


if __name__=='__main__':print(json.dumps(verify()))
