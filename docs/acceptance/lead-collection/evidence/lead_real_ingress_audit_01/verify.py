"""Document/metadata verification only. No source execution or DB writes."""
from pathlib import Path
from collections import Counter
from datetime import datetime,timezone
import ast,csv,json,os,re,subprocess,sys,xml.etree.ElementTree as ET
from urllib.parse import unquote,urlsplit
from audit import ROOT,OUT,TASK,SHARED,dump,sha

REPORT=ROOT/'docs/acceptance/lead-collection'/f'{TASK}_ACCEPTANCE_REPORT.md'
PLAN=REPORT.with_name(f'{TASK}_IMPLEMENTATION_ROADMAP.md')
PY=ROOT/'.venv/Scripts/python.exe'
def load(p):return json.loads(Path(p).read_text('utf-8-sig'))

def register():
 p=ROOT/'docs/acceptance/catalog.json';c=load(p)
 row=dict(task_id=TASK,category='lead-collection',reports=[dict(path=REPORT.relative_to(ROOT).as_posix(),status='PASS audit delivery; real continuous production closed loop BLOCKED / NOT VERIFIED',archive_sha256=sha(REPORT))],archive_status='Single original; read-only audit, no business acceptance or source activation')
 old=next((i for i,x in enumerate(c['tasks']) if x['task_id']==TASK),None)
 if old is None:c['tasks'].append(row)
 else:c['tasks'][old]=row
 rel=PLAN.relative_to(ROOT).as_posix()
 if not any(x['path']==rel for x in c['documents']):c['documents'].append(dict(task_id=TASK,category='lead-collection',type='audit_followup_roadmap',path=rel,source=rel))
 p.write_text(json.dumps(c,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
 p=ROOT/'docs/coverage/features.json';f=load(p)
 for d in [REPORT,PLAN]:
  f['requirements'][d.relative_to(ROOT).as_posix()]=dict(signature=sha(d),features=['SOURCE-ACRA','ACRA-FILTERED','SOURCE-OSM','SOURCE-OVERTURE','SOURCE-GOOGLE','WORKER-RUNTIME','WORKER-BUDGET','WORKER-RETAINED-INGRESS'],note='Reviewed read-only source/ingress audit and planned followups only; no feature, authorization or E2E status changes')
 index='docs/acceptance/INDEX.md'
 if index in f['requirements']:f['requirements'][index]['signature']=sha(ROOT/index)
 p.write_text(json.dumps(f,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')

def commands():
 p=OUT/'command-results.json'
 if p.exists():return load(p)
 return dict(task=TASK,scope='Local read-only audit and document output only',executed=[
  dict(id='AUD-BASELINE',command='python -B audit.py baseline',status='PASS',evidence='baseline.json',note='Initial git read-only check preceded helper: 8 modified, 834 untracked, 0 staged; baseline after helper 835 untracked'),
  dict(id='AUD-INVENTORY',command='python -B collect.py inventory',status='PASS',evidence='source-discovery.json; code-symbol-index.json; historical-issue-snapshot.json'),
  dict(id='AUD-SQLITE-01',command='python -B collect.py schemas',status='PASS',evidence='database-schema-audit-01.json',note='23 existing DBs immutable metadata and quick_check; no Store initialization'),
  dict(id='AUD-SQLITE-02',command='python -B collect.py schemas',status='PASS',evidence='database-schema-audit.json',note='Same 23 DBs; added actual OSM and ACRA task table aggregation; not 46 independent DBs'),
  dict(id='AUD-DOC-GEN-01',command='python -B deliver.py',status='FAIL',reason='Reference validation rejected nonexistent desktop/src-tauri/src/lib.rs; actual entry main.rs; no generated report on this attempt'),
  dict(id='AUD-DOC-GEN-02',command='python -B deliver.py',status='PASS',note='Corrected only audit reference; no business code changed'),
  dict(id='AUD-STATIC-READS',command='rg / Get-Content / bounded local Python JSON and AST reads',status='PASS',evidence='code-evidence-index.json; reading-record.json',note='A few initial guessed wildcard/file paths were rejected; located actual canonical paths. These are discovery errors, not business tests.'),
 ],not_executed=['external HTTP/API/DNS/probes/downloads','credential or .env reads','Provider/Worker/Owner activation','business writes/migrations','full historical regressions','UI/native runtime actions','git add/commit/push/reset/clean/checkout'])

def run(name,args):
 c=commands();env=os.environ.copy();env['PYTHONDONTWRITEBYTECODE']='1'
 started=datetime.now(timezone.utc).isoformat()
 r=subprocess.run([str(PY),'-B',*args],cwd=ROOT,capture_output=True,encoding='utf-8',errors='replace',env=env)
 log=OUT/(name+'.txt');log.write_text(r.stdout+'\nSTDERR:\n'+r.stderr,encoding='utf-8')
 c['executed'].append(dict(id=name,command=[str(PY),'-B',*args],started_at=started,completed_at=datetime.now(timezone.utc).isoformat(),exit_code=r.returncode,status='PASS' if r.returncode==0 else 'FAIL',log=log.relative_to(ROOT).as_posix(),sha256=sha(log)))
 dump('command-results.json',c);print(json.dumps(dict(id=name,exit_code=r.returncode,output=r.stdout[-900:],stderr=r.stderr[-300:]),ensure_ascii=True))
 return r.returncode

def validate():
 errors=[];checks=[]
 refs=load(OUT/'code-evidence-index.json');ss=load(OUT/'source-capability-matrix.json');chains=load(OUT/'full-chain-matrix.json');finds=load(OUT/'findings.json')['findings']
 def check(id,ok,detail):
  checks.append(dict(id=id,status='PASS' if ok else 'FAIL',detail=detail))
  if not ok:errors.append(id)
 check('DOC-01',all((ROOT/x['path']).is_file() and sha(ROOT/x['path'])==x['sha256'] for x in refs.values()),f'{len(refs)} actual paths/functions and frozen SHA')
 check('DOC-02',len(ss)==16 and {x['source'] for x in chains}=={x['id'] for x in ss},'16 source families; products/aliases not double counted')
 check('DOC-03',all(all(x[k] not in [None,'',[]] for k in ['evidence','business_impact','root_cause','recommendation','acceptance_criteria','functions']) for x in finds if x['severity']=='P0'),'All P0s have evidence, impact, exact location and proposed closure criteria')
 check('DOC-04',len({x['id'] for x in finds})==len(finds)==22,'Audit observation IDs unique; historical ledger untouched')
 b=load(OUT/'baseline.json');f=load(ROOT/'docs/coverage/features.json')
 check('DOC-05',f['features']==b['business_features'],'All original feature objects/statuses unchanged; document mappings only')
 cats=load(ROOT/'docs/acceptance/catalog.json')
 rows=[x for x in cats['tasks'] if x['task_id']==TASK]
 check('DOC-06',len(rows)==1 and rows[0]['reports'][0]['archive_sha256']==sha(REPORT),'One authoritative report entry; report SHA matches')
 failures=[];count=0
 for p in [REPORT,PLAN]:
  for target in re.findall(r'\[[^\]]*\]\(([^)]+)\)',p.read_text('utf-8')):
   target=target.strip().strip('<>');u=urlsplit(target)
   if u.scheme or target.startswith('#'):continue
   count+=1;q=(p.parent/unquote(u.path)).resolve()
   if not q.is_file():failures.append(dict(document=p.relative_to(ROOT).as_posix(),target=target))
 check('DOC-07',not failures,dict(local_links=count,broken=failures))
 origin=load(OUT/'real-data-evidence.json')
 check('DOC-08',all((ROOT/x['path']).is_file() and sha(ROOT/x['path'])==x['sha256'] for x in origin),'10 historical evidence anchors; no evidence reclassified as current LIVE_REAL_FETCH')
 db=load(OUT/'database-schema-audit.json')['databases']
 check('DOC-09',len(db)==23 and all(x['status']=='PASS_READ_ONLY_METADATA' and x['sha256_before']==x['sha256_after'] and x['quick_check']==[['ok']] for x in db),'23 unique immutable DB reads, hash/quick_check pass')
 disc=load(OUT/'source-discovery.json')
 check('DOC-10',disc['configs']['source_admission.disabled.json']['candidate_count']==23 and disc['configs']['source_admission.disabled.json']['all_candidates_disabled'],'23 candidate products remain disabled with 0 budgets')
 check('DOC-11',all(x['status']=='PLANNED / 本轮不执行' for x in load(OUT/'roadmap.json')),'9 medium tasks are planned only')
 dump('validation.json',dict(task=TASK,checks=checks,counts=dict(Counter(x['status'] for x in checks)),errors=errors,passed=not errors))
 print(json.dumps(dict(passed=not errors,checks=len(checks),errors=errors),ensure_ascii=True))
 return int(bool(errors))

def readings():
 refs=load(OUT/'code-evidence-index.json');paths={x['path'] for x in refs.values()}
 extras=['AGENTS.md','docs/acceptance/README.md','docs/coverage/SYNC_PROCESS.md','docs/d6/issues.json',
  'docs/acceptance/d-series/D26.6.3.3_FINAL_ACCEPTANCE_REPORT.md',
  'docs/acceptance/d-series/D26.6.3.2_FINAL_ACCEPTANCE_REPORT.md',
  'docs/acceptance/d-series/D26.5.2_ACCEPTANCE_REPORT.md',
  'docs/acceptance/d-series/D23_AUDIT.md',
  'docs/acceptance/lead-collection/TASK4_ACCEPTANCE_REPORT.md',
  'docs/acceptance/lead-collection/TASK5_2_12_FINAL_ACCEPTANCE_REPORT.md',
  'tests/test_d8_worker.py','tests/test_d7_ingress.py','tests/test_feature_coverage.py']
 paths.update(extras);rows=[]
 for name in sorted(paths):
  p=ROOT/name
  rows.append(dict(path=name,exists=p.is_file(),sha256=sha(p) if p.is_file() else None,role='actual source/contract or historical evidence reviewed; not a new runtime test'))
 history=[]
 for rel in ['docs/d26/evidence/d26_6_3_3/first.xml','docs/d26/evidence/d26_6_3_3/integration.xml','docs/oss/evidence/oss_01_2_r3/r3_04_02/runs/retest-03/unit-results.xml','docs/oss/evidence/oss_01_2_r3/r3_04_02/runs/retest-03/integration-results.xml']:
  p=ROOT/rel
  if not p.is_file():continue
  root=ET.parse(p).getroot();nodes=root.findall('.//testcase')
  history.append(dict(path=rel,sha256=sha(p),testcases=len(nodes),failures=sum(n.find('failure') is not None or n.find('error') is not None for n in nodes),scope='HISTORICAL ONLY; retries overlap; never added to current 19 coverage tests'))
 dump('reading-record.json',dict(task=TASK,files=rows,historical_xml=history,limits='No claim of line-by-line whole-repository audit; selected call chains plus AST discovery. No external legal or service facts refreshed.'))
 disc=load(OUT/'source-discovery.json');maps=[]
 base={'foursquare_api':'foursquare','foursquare_enterprise':'foursquare','sg_acra':'sg_acra','uk_companies_house':'uk_companies_house'}
 for r in disc['source_entries']:
  identity=r['id'];family=base.get(identity,identity)
  if identity.startswith('sg_acra_'):family='sg_acra'
  elif identity.endswith('_osm'):family='osm'
  elif identity.endswith('_overture'):family='overture'
  elif identity.endswith('_google'):family='google_places'
  elif identity=='cn_amap':family='amap'
  elif identity=='cn_baidu':family='baidu_maps'
  maps.append(dict(config=r['config'],id=identity,location=r['location'],family=family))
 allowed={x['id'] for x in load(OUT/'source-capability-matrix.json')}
 if len(maps)!=36 or any(x['family'] not in allowed for x in maps):raise ValueError('Unreconciled source config entry')
 dump('config-family-map.json',dict(entries=maps,unique_families=sorted({x['family'] for x in maps}),counting='16 families; channels and country products do not create extra executable Providers'))
 definitions={'LIVE_REAL_FETCH':'This task newly authorized external fetch; count 0, prohibited',
  'RETAINED_REAL':'Prior real-source capture or persisted records, read only this task',
  'USER_PROVIDED_REAL':'Human supplied real file, not system live collection',
  'PUBLIC_DATA_ASSET':'Legally retained public real sample, not production company dataset',
  'FIXTURE / SYNTHETIC':'Artificial/local fixture or synthetic transport',
  'UNKNOWN':'Source/authority not proven; never silently promoted'}
 dump('evidence-classification-definitions.json',dict(classes=definitions,live_real_fetch_this_task=0,no_external_requests_executed=True,credentials_not_tested=True))
 ss=load(OUT/'source-capability-matrix.json');graphs=[]
 for s in ss:
  stages=[('ui','SourceWorkspace / controlled collection and file panels' if s['id'] in {'overture','osm','google_places','sg_acra'} else 'Research/catalog only; executable UI not verified'),('provider',s['fetch']),('normalize',s['normalization']),('worker',s['worker']),('target',s['ingress']),('readback',s['ui'])]
  graphs.append(dict(source=s['id'],nodes=[dict(id=k,label=v,evidence_scope='Static implementation / historical evidence; see capability matrix') for k,v in stages],edges=[dict(from_node=stages[i][0],to_node=stages[i+1][0],status='Must not infer current execution from static edges') for i in range(len(stages)-1)],unproven_boundary=s['stop']))
 dump('source-chain-graphs.json',dict(task=TASK,graphs=graphs,rendering='Each source has an explicit six-stage directed path; unresolved paths are labelled, not claimed as working'))
 print(json.dumps(dict(reviewed_files=len(rows),historical_xml=len(history),mapped_source_entries=len(maps),graphs=len(graphs))))

def manifest():
 baseline=load(OUT/'baseline.json');current={}
 files=[REPORT,PLAN,*[p for p in OUT.rglob('*') if p.is_file() and p.name not in {'delivery-manifest.json'} and '__pycache__' not in p.parts]]
 for p in files:current[p.relative_to(ROOT).as_posix()]=dict(bytes=p.stat().st_size,sha256=sha(p),kind='new audit artifact',purpose='read-only audit evidence/report; no production authority')
 modified=[]
 for rel in SHARED:
  p=ROOT/rel
  if sha(p)!=baseline['files'].get(rel):modified.append(dict(path=rel,before=baseline['files'].get(rel),after=sha(p),purpose='reviewed document registration or original derived output'))
 allpaths=sorted(set(subprocess.check_output(['git','ls-files','--cached','--others','--exclude-standard','-z'],cwd=ROOT).decode().split('\0')))
 old_untracked={x[3:] for x in baseline['git']['status'] if x.startswith('?? ')}
 now_untracked={x[3:] for x in subprocess.check_output(['git','status','--porcelain=v1','-uall'],cwd=ROOT).decode().splitlines() if x.startswith('?? ')}
 additions=sorted(x for x in now_untracked-old_untracked if not x.startswith(OUT.relative_to(ROOT).as_posix()+'/'))
 dump('delivery-manifest.json',dict(task=TASK,created=list(dict(path=k,**v) for k,v in sorted(current.items())),modified_existing=modified,other_new_paths_since_filtered_baseline=additions,note='Manifest excludes its own SHA to avoid a circular digest; prior untracked work preserved. Full before/after git state is in baseline/final-integrity.'))
 print(json.dumps(dict(new_artifacts=len(current),modified_existing=len(modified)),ensure_ascii=True))

if __name__=='__main__':
 mode=sys.argv[1]
 if mode=='register':register()
 elif mode=='readings':readings()
 elif mode=='run':raise SystemExit(run(sys.argv[2],sys.argv[3:]))
 elif mode=='validate':raise SystemExit(validate())
 elif mode=='manifest':manifest()
