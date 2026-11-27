"""Read-only audit collection and documentary output. No service startup.

Never load project settings, .env, credentials, Provider/Worker instances or
database Stores. Only selected immutable SQLite schema metadata may be queried.
"""
from pathlib import Path
from datetime import datetime,timezone
import hashlib
import importlib.util
import json
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[5]
OUT=Path(__file__).resolve().parent
TASK='LEAD-REAL-INGRESS-AUDIT-01'
SHARED=['docs/acceptance/catalog.json','docs/acceptance/INDEX.md',
 'docs/acceptance/platform/generated/REQUIREMENTS_INDEX.md','docs/coverage/features.json',
 'docs/coverage/inventory.json','docs/coverage/SOURCE_MAP.json','docs/coverage/check-result.json']
def sha(p):
 h=hashlib.sha256()
 with Path(p).open('rb') as f:
  for block in iter(lambda:f.read(1024*1024),b''):h.update(block)
 return h.hexdigest()
def dump(name,obj):
 (OUT/name).write_text(json.dumps(obj,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
def git(*args):return subprocess.check_output(['git',*args],cwd=ROOT).decode('utf-8')
def state():
 s=git('status','--porcelain=v1','-uall').splitlines()
 return dict(branch=git('branch','--show-current').strip(),head=git('rev-parse','HEAD').strip(),
  status=s,tracked_changed=sum(not x.startswith('??') for x in s),untracked=sum(x.startswith('??') for x in s),
  staged=git('diff','--cached','--name-only').splitlines(),index_sha256=sha(ROOT/'.git/index'))
def protection():
 p=ROOT/'docs/oss/evidence/oss_strategy_01/audit.py'
 spec=importlib.util.spec_from_file_location('prior_readonly_protection',p)
 module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
 return module.protected()
def baseline():
 if (OUT/'baseline.json').exists():raise SystemExit('Baseline exists; do not overwrite')
 files={}
 for name in sorted(set(git('ls-files','--cached','--others','--exclude-standard','-z').split('\0'))):
  if not name or name.startswith(OUT.relative_to(ROOT).as_posix()+'/'):continue
  if any(x=='.env' or x.startswith('.env.') or any(v in x.lower() for v in ['credentials','private-key','secret-key']) for x in Path(name).parts):continue
  p=ROOT/name
  if p.is_file():files[name]=sha(p)
 protected=protection()
 b=dict(task=TASK,utc=datetime.now(timezone.utc).isoformat(),git=state(),files=files,protection=protected,
    allowed_existing_changes=SHARED,business_features=json.loads((ROOT/'docs/coverage/features.json').read_text('utf-8'))['features'])
 dump('baseline.json',b)
 print(json.dumps(dict(files=len(files),git={k:b['git'][k] for k in ['branch','head','tracked_changed','untracked','staged']},protection_errors=protected['errors'])))
 if protected['errors']:raise SystemExit(1)
def final():
 b=json.loads((OUT/'baseline.json').read_text('utf-8'));changes=[];errors=[]
 for name,expected in b['files'].items():
  p=ROOT/name;actual=sha(p) if p.is_file() else None
  if actual!=expected:
   row=dict(path=name,before=expected,after=actual);changes.append(row)
   if name not in SHARED:errors.append(row)
 s=state()
 for key in ['branch','head','staged','index_sha256']:
  if s[key]!=b['git'][key]:errors.append(dict(git_changed=key))
 protected=protection();errors+=protected['errors']
 dbs=json.loads((OUT/'database-schema-audit.json').read_text('utf-8'))['databases']
 database_checks=[]
 for d in dbs:
  if 'sha256_before' not in d:continue
  p=ROOT/d['path'];actual=sha(p) if p.is_file() else None
  ok=actual==d['sha256_before']
  database_checks.append(dict(path=d['path'],expected=d['sha256_before'],actual=actual,unchanged=ok))
  if not ok:errors.append(dict(database_changed=d['path']))
 f=json.loads((ROOT/'docs/coverage/features.json').read_text('utf-8'))['features']
 if f!=b['business_features']:errors.append(dict(business_feature_objects_changed=True))
 result=dict(task=TASK,utc=datetime.now(timezone.utc).isoformat(),git=s,existing_file_changes=changes,
    unexpected_changes=errors,protection=protected,databases=database_checks,feature_objects_unchanged=f==b['business_features'],passed=not errors)
 dump('final-integrity.json',result)
 print(json.dumps(dict(passed=result['passed'],errors=errors,existing_changes=[x['path'] for x in changes],git_counts={k:s[k] for k in ['tracked_changed','untracked','staged']})))
 if errors:raise SystemExit(1)
if __name__=='__main__':{'baseline':baseline,'final':final}[sys.argv[1]]()
