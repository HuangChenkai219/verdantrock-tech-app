"""D22-01 evidence only. Never starts D22, provisions a host or modifies security."""
from pathlib import Path
import hashlib, importlib.util, json, os, subprocess, sys
from datetime import datetime, timezone
ROOT=Path(__file__).resolve().parents[5];OUT=Path(__file__).resolve().parent
SHARED=['docs/acceptance/catalog.json','docs/acceptance/INDEX.md','docs/coverage/features.json','docs/coverage/inventory.json','docs/coverage/SOURCE_MAP.json','docs/coverage/check-result.json','docs/acceptance/platform/generated/REQUIREMENTS_INDEX.md']

def sha(path):
    with Path(path).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def dump(name,data):(OUT/name).write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
def git(*args):return subprocess.check_output(['git',*args],cwd=ROOT,env=os.environ|{'GIT_OPTIONAL_LOCKS':'0'}).decode('utf-8')
def state():
    rows=git('status','--porcelain=v1','-uall').splitlines()
    return dict(branch=git('branch','--show-current').strip(),head=git('rev-parse','HEAD').strip(),status=rows,
        tracked=sum(not r.startswith('?? ') for r in rows),untracked=sum(r.startswith('?? ') for r in rows),staged=git('diff','--cached','--name-only').splitlines(),index_sha256=sha(ROOT/'.git/index'))
def protection():
    p=ROOT/'docs/oss/evidence/oss_strategy_01/audit.py';s=importlib.util.spec_from_file_location('original_protection',p);m=importlib.util.module_from_spec(s);s.loader.exec_module(m);return m.protected()
def baseline():
    if (OUT/'baseline.json').exists():raise FileExistsError('Never replace baseline')
    files={}
    for rel in git('ls-files','--cached','--others','--exclude-standard','-z').split('\0'):
        p=ROOT/rel
        if not rel or rel.startswith(OUT.relative_to(ROOT).as_posix()+'/') or not p.is_file():continue
        if any(x.startswith('.env') or any(v in x.lower() for v in ['credentials','private-key','secret-key']) for x in Path(rel).parts):continue
        files[rel]=sha(p)
    protected=protection();prior=json.loads((ROOT/'docs/acceptance/lead-collection/evidence/lri_02/database-audit.json').read_text('utf-8'))['databases']
    hashes=[dict(path=r['path'],sha256=sha(ROOT/r['path'])) for r in prior]
    host=ROOT/'data/test_tmp/d1_3_d5cf0d0c-4bb4-455c-86b0-9f0fb1542bc1/owner-host.json'
    dump('baseline.json',dict(utc=datetime.now(timezone.utc).isoformat(),git=state(),actual_initial_git=dict(branch='main',head='da99f8f4b417526aad25c5ca9f50497db986fe94',tracked=56,untracked=1101,staged=[]),files=files,protection=protected,databases=hashes,owner_host_sha256=sha(host)))
    print(json.dumps(dict(files=len(files),databases=len(hashes),errors=protected['errors'])),flush=True)
    if protected['errors']:raise SystemExit(1)
def run(name,args):
    path=OUT/(name+'.txt')
    if path.exists():raise FileExistsError('Keep each original attempt')
    env=os.environ|{'PYTHONDONTWRITEBYTECODE':'1','PYTHONUTF8':'1'}
    with path.open('w',encoding='utf-8') as f:result=subprocess.run([str(ROOT/'.venv/Scripts/python.exe'),'-B',*args],cwd=ROOT,env=env,stdout=f,stderr=subprocess.STDOUT)
    p=OUT/'commands.json';rows=json.loads(p.read_text('utf-8')) if p.exists() else []
    rows.append(dict(id=name,arguments=args,exit_code=result.returncode,log=path.relative_to(ROOT).as_posix(),sha256=sha(path),utc=datetime.now(timezone.utc).isoformat()));dump('commands.json',rows)
    print(json.dumps(dict(id=name,exit_code=result.returncode,tail=path.read_text('utf-8',errors='replace')[-1400:]),ensure_ascii=True));return result.returncode
if __name__=='__main__':
    if sys.argv[1]=='baseline':baseline()
    elif sys.argv[1]=='run':raise SystemExit(run(sys.argv[2],sys.argv[3:]))
