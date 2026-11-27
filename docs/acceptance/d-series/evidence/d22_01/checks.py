"""D22-01 bounded, read-only checks. No Store construction or host provisioning."""
import ast, json, sqlite3, subprocess, sys
from pathlib import Path
from audit import ROOT, OUT, dump, sha
from inspect_windows import token_rid

def main():
    baseline=json.loads((OUT/'baseline.json').read_text('utf-8'))
    source=ROOT/'scripts/d22_windows.py'
    assert sha(source)==baseline['files']['scripts/d22_windows.py']
    tree=ast.parse(source.read_text('utf-8'))
    main_node=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='main')
    guards=[n for n in ast.walk(main_node) if isinstance(n,ast.Compare) and ast.unparse(n)=='integrity < 8192']
    assert len(guards)==1
    assert guards[0].lineno < next(n.lineno for n in ast.walk(main_node) if isinstance(n,ast.Call) and ast.unparse(n.func)=='provision')
    actual_rid=token_rid()
    if actual_rid>=8192:raise RuntimeError('Do not run the real launcher in Medium: original databases must not be written')
    host=ROOT/'data/test_tmp/d1_3_d5cf0d0c-4bb4-455c-86b0-9f0fb1542bc1/owner-host.json'
    before=sha(host)
    if not (OUT/'low-launch-result.json').exists():
        run=subprocess.run([sys.executable,'-I','-B','-X','utf8',str(source)],cwd=ROOT,capture_output=True,text=True,encoding='utf-8',timeout=20)
        (OUT/'low-launch-first-attempt.txt').write_text(run.stdout+run.stderr,encoding='utf-8')
        assert run.returncode!=0 and 'normal_windows_desktop_launch_required: integrity RID 4096' in run.stderr
        assert sha(host)==before==baseline['owner_host_sha256']
        dump('low-launch-result.json',dict(status='PASS',actual_rid=actual_rid,exit_code=run.returncode,
            command=[sys.executable,'-I','-B','-X','utf8',str(source)],
            stdout_stderr='low-launch-first-attempt.txt',before_provision=True,host_unchanged=True,
            threshold_cases=[dict(rid=v,rejected=v<8192,kind='static predicate evaluation, not a process launch') for v in [0,4096,8192,8448,12288]]))
    else:
        assert json.loads((OUT/'low-launch-result.json').read_text('utf-8'))['status']=='PASS'
        print('Reuse this task original Low negative result; do not repeat or overwrite it')
    rows=[]
    for identity in ['d5cf0d0c-4bb4-455c-86b0-9f0fb1542bc1','66709c82-9db4-4896-903c-546aa261a430']:
        workspace=ROOT/'data/test_tmp'/('d1_3_'+identity)
        for p in sorted(workspace.glob('*.sqlite3')):
            row=dict(path=p.relative_to(ROOT).as_posix(),before_sha256=sha(p),mode='mode=ro&immutable=1; query_only; no Store')
            wal=Path(str(p)+'-wal')
            if wal.exists() and wal.stat().st_size:
                row.update(status='BLOCKED',reason='Nonempty WAL: immutable read deliberately not attempted');rows.append(row);continue
            with sqlite3.connect(p.resolve().as_uri()+'?mode=ro&immutable=1',uri=True) as con:
                con.execute('PRAGMA query_only=ON')
                row['quick_check']=[r[0] for r in con.execute('PRAGMA quick_check')]
                row['foreign_key_violations']=len(con.execute('PRAGMA foreign_key_check').fetchall())
                tables={r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'")}
                row['counts']={t:con.execute('SELECT COUNT(*) FROM '+t).fetchone()[0] for t in ['objects','challenges','sessions','audit','companies','worker_runs','worker_plans','worker_events','provider_usage'] if t in tables}
                if 'worker_meta' in tables:
                    row['bindings']=dict(con.execute("SELECT key,value FROM worker_meta WHERE key IN ('authority_id','authority_path','collection_management_path','mode')"))
                    assert row['bindings']['authority_path']==str(p.resolve())
                if 'management_version' in tables:
                    row['management_binding']=[list(r) for r in con.execute('SELECT version,bound_path FROM management_version')]
                    assert all(r[1]==str(p.resolve()) for r in row['management_binding'])
                if 'objects' in tables:
                    row['object_types']={r[0]:r[1] for r in con.execute('SELECT kind,COUNT(*) FROM objects GROUP BY kind')}
                if 'provider_usage' in tables:
                    row['usage_status']={r[0]:r[1] for r in con.execute('SELECT status,COUNT(*) FROM provider_usage GROUP BY status')}
            row['after_sha256']=sha(p)
            assert row['before_sha256']==row['after_sha256']
            assert row['quick_check']==['ok'] and not row['foreign_key_violations']
            row['status']='PASS';rows.append(row)
    dump('database-readonly-check.json',dict(rows=rows,owner_host_unchanged=sha(host)==before))
    print(json.dumps(dict(low_rejection='PASS',databases=len(rows),database_statuses=[r['status'] for r in rows])))

if __name__=='__main__':main()
