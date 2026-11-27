"""LRI-01 evidence and integrity recorder. Never starts services or providers."""
from pathlib import Path
import hashlib,importlib.util,json,subprocess,sys,os
from datetime import datetime,timezone
ROOT=Path(__file__).resolve().parents[5];OUT=Path(__file__).resolve().parent
def sha(p):return hashlib.file_digest(Path(p).open('rb'),'sha256').hexdigest()
def dump(name,obj):(OUT/name).write_text(json.dumps(obj,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
def git(*args):return subprocess.check_output(['git',*args],cwd=ROOT).decode('utf-8')
def state():
 rows=git('status','--porcelain=v1','-uall').splitlines()
 return dict(branch=git('branch','--show-current').strip(),head=git('rev-parse','HEAD').strip(),status=rows,
  tracked_changed=sum(not x.startswith('??') for x in rows),untracked=sum(x.startswith('??') for x in rows),staged=git('diff','--cached','--name-only').splitlines(),index_sha256=sha(ROOT/'.git/index'))
def protection():
 p=ROOT/'docs/oss/evidence/oss_strategy_01/audit.py';s=importlib.util.spec_from_file_location('old_protection',p);m=importlib.util.module_from_spec(s);s.loader.exec_module(m);return m.protected()
def baseline():
 if (OUT/'baseline.json').exists():raise FileExistsError('Never overwrite a baseline')
 files={}
 for rel in git('ls-files','--cached','--others','--exclude-standard','-z').split('\0'):
  p=ROOT/rel
  if not rel or rel.startswith(OUT.relative_to(ROOT).as_posix()+'/') or not p.is_file():continue
  if any(x.startswith('.env') or any(v in x.lower() for v in ['credentials','private-key','secret-key']) for x in Path(rel).parts):continue
  files[rel]=sha(p)
 protected=protection();dump('baseline.json',dict(utc=datetime.now(timezone.utc).isoformat(),git=state(),files=files,protection=protected,
  prior_task_db_hashes=json.loads((ROOT/'docs/acceptance/lead-collection/evidence/lead_real_ingress_audit_01/database-schema-audit.json').read_text('utf-8'))['databases']))
 print(json.dumps(dict(files=len(files),protection_errors=protected['errors'],git={k:state()[k] for k in ['branch','head','tracked_changed','untracked','staged']})))
 if protected['errors']:raise SystemExit(1)
def run(name,args):
 env=os.environ.copy();env['PYTHONDONTWRITEBYTECODE']='1';env['PYTHONUTF8']='1'
 env['LRI_EVIDENCE_RUN']=name
 p=OUT/(name+'.txt')
 if p.exists():raise FileExistsError('Use a unique run id')
 with p.open('w',encoding='utf-8') as stream:
  r=subprocess.run([str(ROOT/'.venv/Scripts/python.exe'),'-B',*args],cwd=ROOT,stdout=stream,stderr=subprocess.STDOUT,env=env)
 record=OUT/'commands.json';rows=json.loads(record.read_text('utf-8')) if record.exists() else []
 rows.append(dict(id=name,args=args,exit_code=r.returncode,log=p.relative_to(ROOT).as_posix(),sha256=sha(p),utc=datetime.now(timezone.utc).isoformat()));dump('commands.json',rows)
 print(json.dumps(dict(id=name,exit_code=r.returncode,tail=p.read_text('utf-8',errors='replace')[-1800:]),ensure_ascii=True));return r.returncode
if __name__=='__main__':
 if sys.argv[1]=='baseline':baseline()
 elif sys.argv[1]=='run':raise SystemExit(run(sys.argv[2],sys.argv[3:]))
