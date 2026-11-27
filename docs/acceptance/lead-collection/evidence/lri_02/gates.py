"""Execute the existing project documentary gates, preserving each attempt."""
import json, os, shutil, subprocess, sys
from datetime import datetime, timezone
from audit import ROOT, OUT, dump, sha

if __name__=='__main__':
    attempt=sys.argv[1] if len(sys.argv)>1 else '01'
    rows=[]
    for name,args in [('coverage-render-'+attempt,['-Render']),('coverage-check-'+attempt,[])]:
        path=OUT/(name+'.txt')
        if path.exists():raise FileExistsError('Keep original attempt')
        env=os.environ.copy();env.update(PYTHONDONTWRITEBYTECODE='1',PYTHONUTF8='1',PYTEST_ADDOPTS='-p no:cacheprovider --junitxml='+(OUT/(name+'.xml')).relative_to(ROOT).as_posix())
        command=[shutil.which('pwsh'),'-NoProfile','-File',str(ROOT/'scripts/check-feature-coverage.ps1'),*args]
        with path.open('w',encoding='utf-8') as stream:result=subprocess.run(command,cwd=ROOT,env=env,stdout=stream,stderr=subprocess.STDOUT)
        row=dict(id=name,command=command,exit_code=result.returncode,log=path.relative_to(ROOT).as_posix(),sha256=sha(path),utc=datetime.now(timezone.utc).isoformat())
        rows.append(row);dump('gate-results-'+attempt+'.json',rows);dump('gate-results.json',rows)
        print(json.dumps(dict(**row,tail=path.read_text('utf-8',errors='replace')[-1200:]),ensure_ascii=True),flush=True)
        if result.returncode:raise SystemExit(result.returncode)
