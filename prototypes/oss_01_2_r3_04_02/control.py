"""Documentary baseline/final checks; never opens a business database."""
from pathlib import Path
import hashlib
import importlib.util
import json
import subprocess
import sys
from datetime import datetime, timezone

ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/'docs/oss/evidence/oss_01_2_r3/r3_04_02'
TASK='OSS-01.2-R3-04-02'
SHARED=['docs/acceptance/catalog.json','docs/acceptance/INDEX.md',
 'docs/acceptance/platform/generated/REQUIREMENTS_INDEX.md','docs/coverage/features.json',
 'docs/coverage/inventory.json','docs/coverage/SOURCE_MAP.json','docs/coverage/check-result.json']
def sha(p):
 h=hashlib.sha256()
 with Path(p).open('rb') as f:
  for block in iter(lambda:f.read(1024*1024),b''):h.update(block)
 return h.hexdigest()
def dump(name,obj):
 OUT.mkdir(parents=True,exist_ok=True)
 (OUT/name).write_text(json.dumps(obj,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
def git(*args):return subprocess.check_output(['git',*args],cwd=ROOT).decode('utf-8')
def state():
 s=git('status','--porcelain=v1','-uall').splitlines()
 return dict(branch=git('branch','--show-current').strip(),head=git('rev-parse','HEAD').strip(),
   status=s,tracked_changed=sum(not x.startswith('??') for x in s),untracked=sum(x.startswith('??') for x in s),
   staged=git('diff','--cached','--name-only').splitlines(),index_sha256=sha(ROOT/'.git/index'))
def protection():
 # Reuse the read-only primitive, not the legacy verifier which writes history.
 p=ROOT/'docs/oss/evidence/oss_strategy_01/audit.py'
 spec=importlib.util.spec_from_file_location('prior_strategy_audit',p)
 m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
 return m.protected()
def baseline():
 if (OUT/'baseline.json').exists():raise SystemExit('Baseline exists; never overwrite')
 files={}
 for name in sorted(set(git('ls-files','--cached','--others','--exclude-standard','-z').split('\0'))):
  if not name or name.startswith(('prototypes/oss_01_2_r3_04_02/','docs/oss/evidence/oss_01_2_r3/r3_04_02/')):continue
  if any(x=='.env' or x.startswith('.env.') for x in Path(name).parts):continue
  p=ROOT/name
  if p.is_file():files[name]=sha(p)
 fixtures={str(p.relative_to(ROOT)):sha(p) for p in [
  ROOT/'.pytest-tmp/oss-01-2-r2/real-public-divisions.parquet',
  ROOT/'.pytest-tmp/oss-01-2-r2/synthetic-places.parquet',
  ROOT/'.pytest-tmp/oss-01-2-r2/synthetic-full-places.parquet',
  ROOT/'src/verdantrock_leads/lead_collection/offline_fixtures/sg_overture.parquet']}
 protected=protection()
 b=dict(task=TASK,utc=datetime.now(timezone.utc).isoformat(),git=state(),files=files,fixtures=fixtures,
  protection=protected,allowed_existing_changes=SHARED,
  business_features=json.loads((ROOT/'docs/coverage/features.json').read_text('utf-8'))['features'])
 dump('baseline.json',b)
 print(json.dumps(dict(files=len(files),fixtures=len(fixtures),git={k:b['git'][k] for k in ['branch','head','tracked_changed','untracked','staged']},protection_errors=protected['errors'])))
 if protected['errors']:raise SystemExit(1)
def final():
 b=json.loads((OUT/'baseline.json').read_text('utf-8'));changes=[];errors=[]
 for name,expected in b['files'].items():
  p=ROOT/name;actual=sha(p) if p.exists() else None
  if actual!=expected:
   row=dict(path=name,before=expected,after=actual);changes.append(row)
   if name not in SHARED:errors.append(row)
 for name,expected in b['fixtures'].items():
  if sha(ROOT/name)!=expected:errors.append(dict(fixture_changed=name))
 s=state()
 for k in ['branch','head','staged','index_sha256']:
  if b['git'][k]!=s[k]:errors.append(dict(git_changed=k))
 f=json.loads((ROOT/'docs/coverage/features.json').read_text('utf-8'))['features']
 if f!=b['business_features']:errors.append(dict(business_feature_objects_changed=True))
 protected=protection();errors+=protected['errors']
 result=dict(task=TASK,utc=datetime.now(timezone.utc).isoformat(),git=s,existing_file_changes=changes,
  errors=errors,protected=protected,fixture_hashes_unchanged=True if not any('fixture_changed' in x for x in errors) else False,
  business_feature_objects_unchanged=f==b['business_features'],passed=not errors)
 dump('final-integrity.json',result)
 print(json.dumps(dict(passed=result['passed'],errors=errors,existing_changes=[x['path'] for x in changes],git_counts={k:s[k] for k in ['tracked_changed','untracked','staged']})))
 if errors:raise SystemExit(1)
if __name__=='__main__':{'baseline':baseline,'final':final}[sys.argv[1]]()
