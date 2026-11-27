"""Existing documentary registration/gates and final delivery hashes.

Never executes historical relocation verification commands that write history.
No feature state, business code, source configuration or database is changed.
"""
from pathlib import Path
import hashlib
import json
import os
import subprocess
import sys
import xml.etree.ElementTree as ET

ROOT=Path(__file__).resolve().parents[2]
HERE=Path(__file__).resolve().parent
OUT=ROOT/'docs/oss/evidence/oss_01_2_r3/r3_04_02'
TASK='OSS-01.2-R3-04-02'
REPORT=f'docs/acceptance/oss/{TASK}_ACCEPTANCE_REPORT.md'
SHARED=['docs/acceptance/catalog.json','docs/acceptance/INDEX.md',
 'docs/acceptance/platform/generated/REQUIREMENTS_INDEX.md','docs/coverage/features.json',
 'docs/coverage/inventory.json','docs/coverage/SOURCE_MAP.json','docs/coverage/check-result.json']
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def write(p,obj,crlf=False):
 s=json.dumps(obj,ensure_ascii=False,indent=2)+'\n'
 if crlf:s=s.replace('\n','\r\n')
 p.write_bytes(s.encode('utf-8'))
def register():
 c=json.loads((ROOT/'docs/acceptance/catalog.json').read_text('utf-8'))
 row=dict(task_id=TASK,category='oss',reports=[dict(path=REPORT,
    status='CONDITIONAL：最小离线原型完成，32个唯一检查通过；Reader直接替代不成立，生产未接管',
    archive_sha256=sha(ROOT/REPORT))],archive_status='唯一正文；保留首错和测量纠正；未启动03/04')
 found=next((i for i,x in enumerate(c['tasks']) if x['task_id']==TASK),None)
 if found is None:c['tasks'].append(row)
 else:c['tasks'][found]=row
 write(ROOT/'docs/acceptance/catalog.json',c,True)
 result=subprocess.run([str(ROOT/'.venv/Scripts/python.exe'),'-B','tools/doc_archive/archive.py','index'],cwd=ROOT,capture_output=True,text=True)
 if result.returncode:raise RuntimeError(result.stderr)
 f=json.loads((ROOT/'docs/coverage/features.json').read_text('utf-8'))
 f['user_requirements']['user:'+TASK]='独立最小离线源码复用：固定Overture2.1.1提交/许可/原SHA，实际A/B/C对照、异常和资源实测；保留原准入/预算/围栏，不装新依赖、不改生产或历史，不提交Git、不启动03/04。'
 f['requirements'][REPORT]=dict(signature=sha(ROOT/REPORT),features=['SOURCE-OVERTURE','WORKSPACE-DEVELOPMENT'],
  note='离线原型与复用价值验收；原型PASS不等于Reader直接替换/全Places/Windows原生/生产安全或真实授权。')
 f['requirements']['docs/acceptance/INDEX.md']['signature']=sha(ROOT/'docs/acceptance/INDEX.md')
 write(ROOT/'docs/coverage/features.json',f,True)
 print('Registered reviewed report and INDEX signatures; business feature objects untouched')

def check():
 py=str(ROOT/'.venv/Scripts/python.exe')
 number=len(list(OUT.glob('document-checks-*.json')))+1
 rows=[]
 def call(i,args):
  done=subprocess.run(args,cwd=ROOT,capture_output=True,text=True,encoding='utf-8',errors='replace',
     env={**os.environ,'PYTHONDONTWRITEBYTECODE':'1','PYTHONIOENCODING':'utf-8'})
  log=OUT/f'document-{number:02}-{i}.log'
  log.write_text(done.stdout+done.stderr,encoding='utf-8')
  rows.append(dict(id=i,command=args,exit_code=done.returncode,status='PASS' if done.returncode==0 else 'FAIL',log=log.relative_to(ROOT).as_posix()))
  print(i,done.returncode,flush=True)
 fallback='--python-fallback' in sys.argv or '--refresh-only' in sys.argv
 refresh_only='--refresh-only' in sys.argv
 if not fallback:
  # Use the actual project PowerShell entry. Do not lower execution policy.
  call('DOC-GATE-RENDER',['powershell','-NoProfile','-File','scripts/check-feature-coverage.ps1','-Render'])
  call('DOC-GATE-CHECK',['powershell','-NoProfile','-File','scripts/check-feature-coverage.ps1'])
 else:
  # AGENTS explicitly permits the corresponding Python entry points when
  # PowerShell execution policy blocks the script. Keep the original failure.
  if not refresh_only:
   call('DOC-LOCATION',[py,'-B','tools/doc_archive/archive.py','check-location','--summary'])
   call('DOC-TASK-DOCUMENTS',[py,'-B','tools/doc_archive/task_documents.py','check'])
   call('DOC-COVERAGE-TESTS',[py,'-B','-m','pytest','tests/test_feature_coverage.py','-q','-p','no:cacheprovider',
       '--basetemp=.pytest-tmp/oss-r30402-coverage',f'--junitxml={OUT/"coverage-tests.xml"}'])
  call('DOC-RENDER',[py,'-B','scripts/feature_coverage.py','--render'])
  call('DOC-CHECK',[py,'-B','scripts/feature_coverage.py'])
 call('DOC-WHITESPACE',['git','-c','core.whitespace=blank-at-eol,blank-at-eof,space-before-tab,cr-at-eol','diff','--check'])
 result=dict(task=TASK,run=number,records=rows,passed=all(x['status']=='PASS' for x in rows),
    original_PowerShell_entry_status='BLOCKED by system execution policy; preserved in document-checks-01.json' if fallback else 'See actual exit codes',
    note='Existing 19-node coverage-gate suite is separate; repeated runs do not add unique tests or increase the 32 prototype IDs')
 write(OUT/f'document-checks-{number:02}.json',result);write(OUT/'document-checks.json',result)
 if not result['passed']:raise SystemExit(1)

def manifest():
 paths=[*HERE.rglob('*'),*OUT.rglob('*'),ROOT/REPORT,*[ROOT/p for p in SHARED]]
 files=[]
 for p in sorted(set(paths)):
  if not p.is_file() or '__pycache__' in p.parts or p.name in ['delivery-manifest.json','evidence-index.json']:continue
  files.append(dict(path=p.relative_to(ROOT).as_posix(),sha256=sha(p),bytes=p.stat().st_size,
      purpose='Existing active catalog/generator update' if p.relative_to(ROOT).as_posix() in SHARED else 'Current-task source reference, prototype, acceptance or evidence'))
 write(OUT/'delivery-manifest.json',dict(task=TASK,self_and_index_excluded=True,files=files,
    production_files_modified=[],historical_files_deleted=[],scratch_data='See runs/first-01/dataset-manifest.json; ignored local data not included as production artefacts'))
 write(OUT/'evidence-index.json',dict(task=TASK,files=files,manifest='delivery-manifest.json',
    limits='Copied source provenance and offline evidence only; no production installation, real rights, full native closure or business acceptance'))
 print('Delivery manifest entries:',len(files))

def links():
 sys.path.insert(0,str(ROOT/'tools/doc_archive'))
 import archive
 errors=[]
 for name in [REPORT,'docs/acceptance/INDEX.md']:
  p=ROOT/name
  for _,_,url in archive.link_spans(p.read_text('utf-8')):
   resolved=archive.resolve_link(url,p,ROOT)
   if resolved and not resolved[0].exists():errors.append(dict(path=name,url=url))
 m=json.loads((OUT/'delivery-manifest.json').read_text('utf-8'))
 for row in m['files']:
  p=ROOT/row['path']
  if not p.is_file() or sha(p)!=row['sha256']:errors.append(dict(manifest_mismatch=row['path']))
 print(json.dumps(dict(broken_links_or_manifest_entries=errors,entries=len(m['files']))))
 if errors:raise SystemExit(1)

if __name__=='__main__':{'register':register,'check':check,'manifest':manifest,'links':links}[sys.argv[1]]()
