"""Release-candidate evidence only. Runs in system Python isolated/no-site mode."""
import hashlib,importlib.util,json,os,subprocess,sys
from datetime import datetime,timezone
from pathlib import Path
ROOT=Path(__file__).resolve().parents[5];OUT=Path(__file__).resolve().parent
SHARED=['docs/acceptance/catalog.json','docs/acceptance/INDEX.md','docs/coverage/features.json','docs/coverage/SOURCE_MAP.json','docs/acceptance/platform/generated/REQUIREMENTS_INDEX.md']
ENV=os.environ|{'GIT_OPTIONAL_LOCKS':'0','GIT_NO_LAZY_FETCH':'1','GIT_TERMINAL_PROMPT':'0','PYTHONDONTWRITEBYTECODE':'1'}
def sha(p):
    with Path(p).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def dump(name,data):(OUT/name).write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
def load(name):return json.loads((OUT/name).read_text('utf-8'))
prior=json.loads((OUT.parent/'d22_03/baseline.json').read_text('utf-8'))
VERIFIED=['docs/acceptance/d-series/evidence/d22_02/audit.py','docs/oss/evidence/oss_strategy_01/audit.py','tools/doc_archive/archive.py','tools/doc_archive/relocate.py','tools/doc_archive/task_documents.py','scripts/feature_coverage.py','docs/acceptance/d-series/evidence/d22_01/inspect_windows.py']
for rel in VERIFIED:
    assert sha(ROOT/rel)==prior['files'][rel], 'Do not load changed Low-workspace helper: '+rel
spec=importlib.util.spec_from_file_location('verified_protection_helpers',OUT.parent/'d22_02/audit.py');m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
git=m.git;state=m.state;protection=m.protection

def baseline():
    if (OUT/'baseline.json').exists():raise FileExistsError('Preserve original baseline')
    g=state();files={}
    for rel in git('ls-files','--cached','--others','--exclude-standard','-z').split('\0'):
        p=ROOT/rel
        if not rel or rel.startswith(OUT.relative_to(ROOT).as_posix()+'/') or not p.is_file():continue
        if any(x.startswith('.env') or any(s in x.lower() for s in ['credentials','private-key','secret-key']) for x in Path(rel).parts):continue
        files[rel]=sha(p)
    previous=json.loads((OUT.parent/'d22_03/final-integrity.json').read_text('utf-8'))
    databases=[dict(path=r['path'],sha256=sha(ROOT/r['path'])) for r in previous['databases']]
    pr=protection();host=ROOT/'data/test_tmp/d1_3_d5cf0d0c-4bb4-455c-86b0-9f0fb1542bc1/owner-host.json'
    drift=[r['path'] for r,old in zip(databases,previous['databases']) if r['sha256']!=old['sha256']]
    dump('baseline.json',dict(task='D22-RELEASE-CANDIDATE',utc=datetime.now(timezone.utc).isoformat(),git=g,files=files,databases=databases,protection=pr,
        owner_host_sha256=sha(host),inherited_database_drift=drift,verified_helper_sources=[dict(path=p,sha256=sha(ROOT/p)) for p in VERIFIED],
        actual_candidate_sha256=None,source_snapshot='NOT CREATED at baseline; no build executed'))
    assert not drift and not pr['errors'] and sha(host)==previous['owner_host_sha256']
    print(json.dumps(dict(files=len(files),databases=len(databases),status='PASS',git={k:g[k] for k in ['branch','head','tracked','untracked','staged']})),flush=True)

def run(name,args):
    path=OUT/(name+'.txt')
    if path.exists():raise FileExistsError(name)
    bootstrap='import runpy,sys;sys.path.insert(0,sys.argv[1]);sys.argv=sys.argv[2:];runpy.run_path(sys.argv[0],run_name="__main__")'
    command=[sys.executable,'-I','-S','-B','-c',bootstrap,str(OUT),*args]
    with path.open('w',encoding='utf-8') as f:r=subprocess.run(command,cwd=ROOT,env=ENV,stdout=f,stderr=subprocess.STDOUT)
    rows=load('command-results.json') if (OUT/'command-results.json').exists() else []
    rows.append(dict(id=name,command=command,exit_code=r.returncode,log=path.relative_to(ROOT).as_posix(),sha256=sha(path),utc=datetime.now(timezone.utc).isoformat()));dump('command-results.json',rows)
    print(json.dumps(dict(id=name,exit_code=r.returncode,tail=path.read_text('utf-8',errors='replace')[-1500:])),flush=True)
    return r.returncode
if __name__=='__main__':
    assert sys.flags.isolated and sys.flags.no_site, 'Diagnostics require -I -S; do not load original site packages'
    assert Path(sys.executable).resolve()==Path('D:/Python/python.exe').resolve()
    if sys.argv[1]=='baseline':baseline()
    elif sys.argv[1]=='run':raise SystemExit(run(sys.argv[2],sys.argv[3:]))
