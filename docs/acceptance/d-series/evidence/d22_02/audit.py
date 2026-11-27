"""D22-02 read-only file recovery bookkeeping. Never launches services or candidates."""
from pathlib import Path
import hashlib,importlib.util,json,os,subprocess,sys
from datetime import datetime,timezone
ROOT=Path(__file__).resolve().parents[5];OUT=Path(__file__).resolve().parent
TARGET='0cdb46cd895f347fd6cf358071af8fe16d80e7fb4c5343012df61c0e5e3d1948'
ENV=os.environ|{'GIT_OPTIONAL_LOCKS':'0','GIT_NO_LAZY_FETCH':'1','GIT_TERMINAL_PROMPT':'0','PYTHONDONTWRITEBYTECODE':'1','PYTHONUTF8':'1'}
SHARED=['docs/acceptance/catalog.json','docs/acceptance/INDEX.md','docs/coverage/features.json','docs/coverage/inventory.json','docs/coverage/SOURCE_MAP.json','docs/coverage/check-result.json','docs/acceptance/platform/generated/REQUIREMENTS_INDEX.md']
def sha(p):
    with Path(p).open('rb') as s:return hashlib.file_digest(s,'sha256').hexdigest()
def dump(name,obj):
    (OUT/name).write_text(json.dumps(obj,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
def load(name):return json.loads((OUT/name).read_text('utf-8'))
def git(*args):return subprocess.check_output(['git',*args],cwd=ROOT,env=ENV).decode('utf-8')
def state():
    rows=git('status','--porcelain=v1','-uall').splitlines()
    return dict(branch=git('branch','--show-current').strip(),head=git('rev-parse','HEAD').strip(),status=rows,
        tracked=sum(not r.startswith('?? ') for r in rows),untracked=sum(r.startswith('?? ') for r in rows),staged=git('diff','--cached','--name-only').splitlines(),index_sha256=sha(ROOT/'.git/index'))
def protection():
    spec=importlib.util.spec_from_file_location('original_protection',ROOT/'docs/oss/evidence/oss_strategy_01/audit.py');m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m.protected()
def baseline():
    if (OUT/'baseline.json').exists():raise FileExistsError('Do not replace original evidence')
    initial=state();files={}
    for rel in git('ls-files','--cached','--others','--exclude-standard','-z').split('\0'):
        p=ROOT/rel
        if not rel or rel.startswith(OUT.relative_to(ROOT).as_posix()+'/') or not p.is_file():continue
        if any(x.startswith('.env') or any(s in x.lower() for s in ['credentials','private-key','secret-key']) for x in Path(rel).parts):continue
        files[rel]=sha(p)
    prior=json.loads((ROOT/'docs/acceptance/d-series/evidence/d22_01/final-integrity.json').read_text('utf-8'))
    db=[dict(path=r['path'],sha256=sha(ROOT/r['path'])) for r in prior['databases']]
    protect=protection();host=ROOT/'data/test_tmp/d1_3_d5cf0d0c-4bb4-455c-86b0-9f0fb1542bc1/owner-host.json'
    drift=[r['path'] for r in db if r['sha256']!=next(o['sha256'] for o in prior['databases'] if o['path']==r['path'])]
    inheritance=[]
    for r in json.loads((ROOT/'docs/acceptance/d-series/evidence/d22_01/delivery-manifest.json').read_text('utf-8'))['files']:
        if r['change']=='added':
            actual=sha(ROOT/r['path']);inheritance.append(dict(path=r['path'],sha256=actual,unchanged=actual==r['sha256']))
    dump('baseline.json',dict(utc=datetime.now(timezone.utc).isoformat(),target_sha256=TARGET,git=initial,files=files,databases=db,protection=protect,
        owner_host_sha256=sha(host),d22_01_database_drift=drift,d22_01_new_evidence=inheritance,
        operations_excluded=['DPAPI decrypt','SID change','Host write','Candidate execution','ACL/MIC change','Network','Git mutation']))
    assert sha(host)=='41d7cfe73b229bf4a9bcd82821f73e5656d503907dcf39d26ab2df51ded0ee8d'
    assert not drift and not protect['errors'] and all(r['unchanged'] for r in inheritance)
    print(json.dumps(dict(files=len(files),databases=len(db),git={k:initial[k] for k in ['branch','head','tracked','untracked','staged']},status='PASS')),flush=True)
def run(name,args):
    path=OUT/(name+'.txt')
    if path.exists():raise FileExistsError(name)
    with path.open('w',encoding='utf-8') as f:r=subprocess.run([sys.executable,'-B',*args],cwd=ROOT,env=ENV,stdout=f,stderr=subprocess.STDOUT)
    rows=load('command-results.json') if (OUT/'command-results.json').exists() else []
    rows.append(dict(id=name,arguments=args,exit_code=r.returncode,log=path.relative_to(ROOT).as_posix(),sha256=sha(path),utc=datetime.now(timezone.utc).isoformat()));dump('command-results.json',rows)
    print(json.dumps(dict(id=name,exit_code=r.returncode,tail=path.read_text('utf-8',errors='replace')[-1500:])),flush=True)
    return r.returncode
if __name__=='__main__':
    if sys.argv[1]=='baseline':baseline()
    elif sys.argv[1]=='run':raise SystemExit(run(sys.argv[2],sys.argv[3:]))
