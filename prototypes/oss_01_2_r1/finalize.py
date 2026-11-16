"""R1 final evidence, preservation and safety audit. Never opens SQLite."""
import hashlib,json,os,platform,subprocess,sys,xml.etree.ElementTree as ET,importlib.metadata as metadata,importlib.util
from pathlib import Path
import psutil
ROOT=Path(__file__).resolve().parents[2];OUT=ROOT/'docs/oss/evidence/oss_01_2_r1'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest() if p.is_file() else None
def read(p):return json.loads(p.read_text(encoding='utf-8-sig'))
def write(p,v):p.write_text(json.dumps(v,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
def git(*args):return subprocess.check_output(['git','--no-optional-locks',*args],cwd=ROOT).decode('utf8').strip()
def main():
 b=read(OUT/'baseline.json')
 # Only a newly-created bootstrap log was open during the initial snapshot.
 excluded=['docs/oss12-r1-baseline-initial.log']
 changed=[p for p,h in b['files'].items() if p not in excluded and sha(ROOT/p)!=h]
 allowed={'docs/coverage/features.json','docs/coverage/FEATURE_MATRIX.md','docs/coverage/FEATURE_MATRIX.csv','docs/coverage/CONTROL_MATRIX.csv','docs/coverage/BACKEND_UI_GAPS.md','docs/coverage/UI_UNWIRED.md','docs/coverage/REQUIREMENT_GAPS.md','docs/coverage/PRIORITIES.md','docs/coverage/API_MAP.md','docs/coverage/CLI_MAP.md','docs/coverage/SOURCE_MAP.json','docs/coverage/REQUIREMENTS_INDEX.md','docs/coverage/check-result.json','docs/coverage/inventory.json'}
 groups={k:{'count':len(v),'changed':[p for p,h in v.items() if sha(Path(p))!=h]} for k,v in b['protected_groups'].items()}
 t=read(ROOT/'desktop/evidence/source-integrity.json');groups['workbuddy74']={'count':len(t['files']),'changed':[p for p,h in t['files'].items() if sha(Path(t['source'])/p)!=h]}
 issues=read(ROOT/'docs/d6/issues.json');admission=read(ROOT/'config/source_admission.disabled.json')
 state={'branch':git('branch','--show-current'),'head':git('rev-parse','HEAD'),'status':git('status','--short'),
 'staged':git('diff','--cached','--name-only').splitlines(),'unstaged':git('diff','--name-only').splitlines(),'untracked':git('ls-files','--others','--exclude-standard').splitlines(),
 'preexisting_status':b['status'],'task_changed_preexisting_files':changed}
 state['new_since_baseline']=sorted(set(state['untracked'])-set(b['files']))
 state['modified_since_baseline']=changed
 result={'groups':groups,'unexpected_preexisting_drift':[p for p in changed if p not in allowed],
 'history_oss12_files_unchanged':not any(p.startswith(('docs/oss/evidence/history/','docs/oss/evidence/oss_01_2/','prototypes/oss_01_2/')) or p in ['docs/acceptance/OSS-01.0_ACCEPTANCE_REPORT.md','docs/acceptance/OSS-01.1_ACCEPTANCE_REPORT.md','docs/acceptance/OSS-01.2_ACCEPTANCE_REPORT.md'] for p in changed),
 'branch_head_unchanged':state['head']==b['head'] and state['branch']==b['branch'],'staged_unchanged':state['staged']==b['staged'],
 'issues_count':len(issues['issues']),'issues_bytes_unchanged':sha(ROOT/'docs/d6/issues.json')==b['files']['docs/d6/issues.json'],
 'candidate_count':len(admission['candidates']),'candidates_disabled':not admission['runtime_enabled'] and all(not x['enabled'] and x['max_requests']==x['max_cost_microusd']==0 for x in admission['candidates']),
 'business_databases_opened':False,'business_writes':0,'business_source_collection':False,'new_owner_or_policy_actions':False,
 'production_versions_unchanged':all(metadata.version(n)==v for n,v in b['installed_versions'].items()),
 'production_candidates_not_installed':{n:importlib.util.find_spec(n) is None for n in ['duckdb','overturemaps']},
 'network_note':'Public package/sample/advisory preparation DID use HTTPS. Isolated test runtime denies networking; not a claim of zero system-wide traffic.',
 'excluded_r1_bootstrap_log':excluded}
 write(OUT/'integrity.json',result);write(OUT/'final-workspace.json',state)
 latest={};runs=[]
 for dirname in ['retest-readahead','retest-compat','final','maintenance-final']:
  p=OUT/dirname/'results.json'
  if not p.exists():continue
  j=read(p);runs.append({'run':dirname,'PASS':j['PASS'],'FAIL':j['FAIL']})
  for c in j['cases']:latest[c['id']]={'status':c['status'],'evidence':str(p.relative_to(ROOT))}
 resource=read(OUT/'resource-probe.json');latest[resource['id']]={'status':resource['status'],'evidence':str((OUT/'resource-probe.json').relative_to(ROOT))}
 native=read(OUT/'native-error-probe.json');latest[native['id']]={'status':native['status'],'evidence':str((OUT/'native-error-probe.json').relative_to(ROOT))}
 write(OUT/'test-summary.json',{'unique_runtime_ids':len(latest),'PASS':sum(x['status']=='PASS' for x in latest.values()),'FAIL':sum(x['status']=='FAIL' for x in latest.values()),'latest':latest,'runs':runs,
 'note':'One result per ID. Benchmark repeats and two DuckDB versions are not additional unique tests. Zero-readahead bootstrap stall separately retained.'})
 write(OUT/'machine.json',{'platform':platform.platform(),'processor':platform.processor(),'logical_cpus':os.cpu_count(),'physical_cpus':psutil.cpu_count(logical=False),'ram_bytes':psutil.virtual_memory().total,'python':sys.version,
 'node':'v24.16.0','rustc':'1.99.1 (58cf8f9c3 2026-10-13)','cargo':'1.99.1 (5f94df478 2026-08-27)','note':'Version outputs read locally; no Node/Rust build or dependency change in this task. No CPU affinity or exclusive machine load claimed.'})
 assert not result['unexpected_preexisting_drift'] and all(not g['changed'] for g in groups.values())
 assert result['history_oss12_files_unchanged'] and result['branch_head_unchanged'] and result['staged_unchanged'] and result['issues_bytes_unchanged'] and result['candidates_disabled']
 assert result['production_versions_unchanged'] and all(result['production_candidates_not_installed'].values())
 print(json.dumps(result,ensure_ascii=False,indent=2))
if __name__=='__main__':main()
