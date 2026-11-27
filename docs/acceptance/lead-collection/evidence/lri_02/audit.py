"""LRI-02 read-only evidence recorder. Does not construct application Stores."""
from pathlib import Path
from datetime import datetime, timezone
import hashlib, importlib.util, json, os, subprocess, sys

ROOT = Path(__file__).resolve().parents[5]
OUT = Path(__file__).resolve().parent
SHARED = ['docs/acceptance/catalog.json','docs/acceptance/INDEX.md','docs/coverage/features.json','docs/coverage/inventory.json','docs/coverage/SOURCE_MAP.json','docs/coverage/check-result.json','docs/acceptance/platform/generated/REQUIREMENTS_INDEX.md']

def sha(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()

def dump(name, data):
    (OUT / name).write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')

def git(*args):
    env = os.environ.copy(); env['GIT_OPTIONAL_LOCKS'] = '0'
    return subprocess.check_output(['git', *args], cwd=ROOT, env=env).decode('utf-8')

def state():
    rows = git('status','--porcelain=v1','-uall').splitlines()
    return dict(branch=git('branch','--show-current').strip(), head=git('rev-parse','HEAD').strip(), status=rows,
        tracked_changed=sum(not x.startswith('??') for x in rows), untracked=sum(x.startswith('??') for x in rows),
        staged=git('diff','--cached','--name-only').splitlines(), index_sha256=sha(ROOT/'.git/index'))

def protection():
    path=ROOT/'docs/oss/evidence/oss_strategy_01/audit.py'
    spec=importlib.util.spec_from_file_location('original_protection',path)
    module=importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
    return module.protected()

def baseline():
    if (OUT/'baseline.json').exists():
        raise FileExistsError('Never overwrite baseline')
    files={}
    for rel in git('ls-files','--cached','--others','--exclude-standard','-z').split('\0'):
        path=ROOT/rel
        if not rel or rel.startswith(OUT.relative_to(ROOT).as_posix()+'/') or not path.is_file(): continue
        if any(x.startswith('.env') or x.lower() in ['.aws','.ssh'] or any(k in x.lower() for k in ['private-key','secret-key','credentials']) for x in Path(rel).parts): continue
        files[rel]=sha(path)
    protected=protection()
    dump('baseline.json',dict(task='LRI-02',utc=datetime.now(timezone.utc).isoformat(),git=state(),files=files,protection=protected))
    print(json.dumps(dict(files=len(files),protection_errors=protected['errors'],groups={k:len(v) for k,v in protected['groups'].items()})),flush=True)
    if protected['errors']: raise SystemExit(1)

def run(name, args):
    path=OUT/(name+'.txt')
    if path.exists(): raise FileExistsError('Use a new attempt ID')
    env=os.environ.copy(); env.update(PYTHONDONTWRITEBYTECODE='1',PYTHONUTF8='1',LRI_EVIDENCE_RUN=name)
    with path.open('w',encoding='utf-8') as stream:
        result=subprocess.run([str(ROOT/'.venv/Scripts/python.exe'),'-B',*args],cwd=ROOT,env=env,stdout=stream,stderr=subprocess.STDOUT)
    history=OUT/'command-results.json'
    rows=json.loads(history.read_text('utf-8')) if history.exists() else []
    rows.append(dict(id=name,args=args,exit_code=result.returncode,log=path.relative_to(ROOT).as_posix(),sha256=sha(path),utc=datetime.now(timezone.utc).isoformat()))
    dump('command-results.json',rows)
    print(json.dumps(dict(id=name,exit_code=result.returncode,tail=path.read_text('utf-8',errors='replace')[-1800:]),ensure_ascii=True),flush=True)
    return result.returncode

if __name__=='__main__':
    if sys.argv[1]=='baseline': baseline()
    elif sys.argv[1]=='run': raise SystemExit(run(sys.argv[2],sys.argv[3:]))
