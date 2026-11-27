"""Bounded read-only evidence for D22-03; never imports application services."""
import ast,ctypes,hashlib,importlib.metadata as md,importlib.util,json,os,sqlite3
from pathlib import Path
from audit import ROOT,OUT,dump,sha

def main():
    files=['scripts/d22_fix_rebind.py','scripts/d22_owner_host.py','scripts/d22_windows.py','scripts/d22_environment.py',
        'scripts/d4_workspaces.py','scripts/d1_3_desktop.py','scripts/d18_environment.py','scripts/d14c_environment.py',
        'src/verdantrock_leads/management/owner_runtime.py','src/verdantrock_leads/management/service.py',
        'src/verdantrock_leads/worker/store.py','src/verdantrock_leads/worker/autonomy.py',
        'desktop/src-tauri/src/main.rs','desktop/src-tauri/src/owner.rs','desktop/src-tauri/src/bridge.rs',
        'desktop/src-tauri/tauri.conf.json','desktop/src-tauri/Cargo.toml','desktop/src-tauri/Cargo.lock',
        'desktop/package.json','desktop/package-lock.json','docs/d22/GOVERNANCE_POLICY.md']
    evidence=[]
    for rel in files:
        p=ROOT/rel;row=dict(path=rel,sha256=sha(p),bytes=p.stat().st_size)
        if p.suffix=='.py':
            tree=ast.parse(p.read_text('utf-8'));row['functions']=[dict(name=n.name,line=n.lineno) for n in ast.walk(tree) if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef))]
        evidence.append(row)
    dump('source-evidence.json',evidence)
    candidate=ROOT/'desktop/src-tauri/target/debug/verdantrock-desktop.exe'
    dump('candidate-decision.json',dict(existing_path=str(candidate),existing_sha256=sha(candidate),existing_bytes=candidate.stat().st_size,
        historical_comparison_sha256='893de9c328446f46d51b0b4e1b45d6b8475e35c895182eb7d883f55e2e25f061',
        decision='Do not select existing Debug for final trusted rebind. Select a dedicated offline Release + custom-protocol build from reviewed frozen source after approval.',
        exact_final_binary_status='BLOCKED: not built in this planning-only stage; final SHA must be produced and reviewed before any rebind',
        planned_final_path='D:/Thoma/VerdantRock-D22-Trusted/releases/d22-r001/desktop/verdantrock-desktop.exe',
        final_sha256=None,no_build_deployment_or_execution=True,
        rationale=['Existing artifact lacks exact current-source/build-input binding evidence',
                   'Current Debug source permits 127.0.0.1:1420 navigation; historical D22 build log is not proof of this specific binary',
                   'Release removes debug-only navigation; dedicated startup guard must constrain fixed runtime/source/config/workspace before final build'],
        reproducibility='Freeze source/lock/tool hashes, offline build log and actual output SHA. Byte-identical rebuilding not established; no claim of reproducibility PASS.'))
    spec=importlib.util.spec_from_file_location('d2201_windows_readonly',OUT.parent/'d22_01/inspect_windows.py');wm=importlib.util.module_from_spec(spec);spec.loader.exec_module(wm)
    workspace=ROOT/'data/test_tmp/d1_3_d5cf0d0c-4bb4-455c-86b0-9f0fb1542bc1'
    paths=[Path('D:/Thoma'),Path('D:/Thoma/VerdantRock-D22-Trusted'),ROOT,workspace,workspace/'owner-host.json',workspace/'desktop-connection.json',workspace/'management.sqlite3',Path('D:/Python'),Path('D:/Python/python.exe'),candidate]
    dump('security-descriptors-before.json',[wm.descriptor(p) for p in paths])
    records=[]
    for p in sorted(workspace.glob('*.sqlite3')):
        before=sha(p);wal=Path(str(p)+'-wal');row=dict(path=str(p),sha256_before=before)
        if wal.exists() and wal.stat().st_size:row.update(status='BLOCKED',reason='Nonempty WAL: no immutable read');records.append(row);continue
        with sqlite3.connect(p.as_uri()+'?mode=ro&immutable=1',uri=True) as con:
            con.execute('PRAGMA query_only=ON')
            row['quick_check']=[r[0] for r in con.execute('PRAGMA quick_check')]
            names={r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            if 'objects' in names:
                row['owner_kind_counts']={r[0]:r[1] for r in con.execute("SELECT kind,COUNT(*) FROM objects WHERE kind LIKE 'owner_%' GROUP BY kind")}
                row['counts']={t:con.execute('SELECT COUNT(*) FROM '+t).fetchone()[0] for t in ['challenges','sessions','audit']}
            if 'worker_meta' in names:
                row['bindings']=dict(con.execute("SELECT key,value FROM worker_meta WHERE key IN ('authority_id','authority_path','collection_management_path','collection_fixture_step_delay_seconds','mode')"))
                row['counts']={t:con.execute('SELECT COUNT(*) FROM '+t).fetchone()[0] for t in ['worker_runs','worker_plans','worker_events','provider_usage']}
        row['sha256_after']=sha(p);row['status']='PASS' if before==row['sha256_after'] and row['quick_check']==['ok'] else 'FAIL';records.append(row)
    dump('current-d22-readonly.json',records)
    versions={}
    for name in ['fastapi','starlette','uvicorn','pydantic','SQLAlchemy','alembic','psutil','requests','pyarrow','PyYAML','shapely','rapidfuzz']:
        versions[name]=md.version(name)
    dump('runtime-inputs.json',dict(python=__import__('sys').version,packages=versions,venv_cfg_sha256=sha(ROOT/'.venv/pyvenv.cfg'),
        node_executable_sha256=sha(Path('C:/Program Files/nodejs/node.exe')),base_python_sha256=sha(Path('D:/Python/python.exe')),
        no_install_or_upgrade=True,source_manifest='source-evidence.json',existing_low_development_dependencies_not_automatically_trusted=True))
    # Token query only: no DPAPI decrypt, no credential prompt.
    p=ROOT/'src/verdantrock_leads/management/owner_runtime.py';tree=ast.parse(p.read_text('utf-8'));fn=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='current_windows_sid_sha256')
    scope=dict(os=os,ctypes=ctypes,hashlib=hashlib);exec(compile(ast.Module(body=[fn],type_ignores=[]),str(p),'exec'),scope)
    dump('identity-before.json',dict(sid_fingerprint_double_sha256=hashlib.sha256(scope['current_windows_sid_sha256']().encode()).hexdigest(),
        owner_host_sha256=sha(workspace/'owner-host.json'),no_dpapi_or_credential_operation=True))
    print(json.dumps(dict(source_files=len(evidence),databases=len(records),database_statuses=[r['status'] for r in records],candidate_decision='Release required; exact hash BLOCKED until candidate built and reviewed')),flush=True)
if __name__=='__main__':main()
