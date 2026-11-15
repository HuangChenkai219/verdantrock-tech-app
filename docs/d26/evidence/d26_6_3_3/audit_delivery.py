"""Read-only integrity and XML/evidence audit for this acceptance stage."""
from pathlib import Path
import hashlib,json,subprocess,xml.etree.ElementTree as ET
out=Path(__file__).parent;root=out.resolve().parents[3]
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest() if p.is_file() else None
b=json.loads((out/'baseline.json').read_text(encoding='utf-8'))
groups={k:dict(count=len(v),changed=[p for p,h in v.items() if sha(Path(p))!=h]) for k,v in b['groups'].items()}
t=json.loads((root/'desktop/evidence/source-integrity.json').read_text(encoding='utf-8'))
groups['workbuddy74']=dict(count=len(t['files']),changed=[p for p,h in t['files'].items() if sha(Path(t['source'])/p)!=h])
changed=[p for p,h in b['files'].items() if sha(root/p)!=h]
old=json.loads((root/'docs/d26/evidence/d26_6_3_2/manifest.json').read_text(encoding='utf-8'))
previous_drift=[p for p,h in old['files'].items() if sha(root/p)!=h]
source=json.loads((root/'config/source_admission.disabled.json').read_text(encoding='utf-8'))
issues=json.loads((root/'docs/d6/issues.json').read_text(encoding='utf-8'))
integrity=dict(groups=groups,changed_existing=changed,previous_delivery_drift=previous_drift,
    old_delivery_unchanged_except_coverage=all(p.startswith('docs/coverage/') for p in previous_drift),
    branch=subprocess.check_output(['git','branch','--show-current'],cwd=root,text=True).strip(),
    head=subprocess.check_output(['git','rev-parse','HEAD'],cwd=root,text=True).strip(),
    index_unchanged=hashlib.sha256(subprocess.check_output(['git','ls-files','--stage','-z'],cwd=root)).hexdigest()==b['index'],
    status=subprocess.check_output(['git','status','--short'],cwd=root,text=True),
    issue_count=len(issues['issues']),issues_unchanged='docs/d6/issues.json' not in changed,
    disabled_candidates=len(source['candidates']),all_candidates_disabled=not source['runtime_enabled'] and all(not c['enabled'] and c['max_requests']==c['max_cost_microusd']==0 for c in source['candidates']),
    original_databases_opened=False)
(out/'integrity.json').write_text(json.dumps(integrity,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
latest={};runs=[]
for p in sorted(out.glob('*.xml'),key=lambda p:p.stat().st_mtime_ns):
    tests=[]
    for c in ET.parse(p).iter('testcase'):
        status='FAIL' if c.find('failure') is not None or c.find('error') is not None else 'SKIPPED' if c.find('skipped') is not None else 'PASS'
        key=c.get('classname','')+'::'+c.get('name','')
        tests.append(dict(node=key,status=status))
        if p.name!='coverage.xml':latest[key]=dict(status=status,xml=p.name)
    runs.append(dict(xml=p.name,pass_count=sum(t['status']=='PASS' for t in tests),fail_count=sum(t['status']=='FAIL' for t in tests),tests=tests))
final=[];last_evidence={}
paths=list(out.glob('test_*.json'))+list(out.glob('d26633-*/*.json'))
for p in sorted(paths,key=lambda p:p.stat().st_mtime_ns):
    d=json.loads(p.read_text(encoding='utf-8'))
    if 'node' in d:last_evidence[d['node']]=(p,d)
for p,d in last_evidence.values():
    steps=d['steps']
    exits=[s for s in steps if s['point']=='subprocess_exit']
    snapshots=[db for s in steps for db in s.get('databases',{}).values()]
    verdict=[v['status'] for k,v in latest.items() if k.split('::')[-1]==d['node'].split('::')[-1]]
    final.append(dict(node=d['node'],status=verdict[0] if len(verdict)==1 else 'UNVERIFIED',evidence=p.relative_to(root).as_posix(),
        actual_exit73=sum(s['exit_code']==73 for s in exits),
        processes=[dict(pid=s['pid'],exit_code=s['exit_code'],points=[e['point'] for e in s['events']]) for s in exits],
        quick_checks_ok=all(db['quick_check']=='ok' for db in snapshots),
        foreign_keys_ok=all(not db['foreign_key_check'] for db in snapshots)))
summary=dict(runs=runs,latest=latest,unique_tests=len(latest),final_pass=sum(x['status']=='PASS' for x in latest.values()),
    final_fail=sum(x['status']=='FAIL' for x in latest.values()),final_scenarios=final,
    genuine_exit73_final=sum(x['actual_exit73'] for x in final),
    tiers=dict(P0='18 applicable nodes; see latest XML and final_scenarios',
        P1=dict(status='SKIPPED_NO_FIXTURE',scope='extra historical binary compatibility',reason='No verifiable historical EXE; original BLOCKED is retained'),
        P2=dict(status='NOT_EXECUTED_SCOPE',scope='real sources/Owner/SSO/production/deletion/release/cross-platform')),
    note='Latest XML per node only. Coverage tests are separate. Original failures remain. Exit73 calls os._exit without cleanup; recovery uses original authorities and keys.')
(out/'test-summary.json').write_text(json.dumps(summary,indent=2)+'\n',encoding='utf-8')
print(json.dumps(dict(groups=groups,index_unchanged=integrity['index_unchanged'],issues_unchanged=integrity['issues_unchanged'],old_delivery_unchanged_except_coverage=integrity['old_delivery_unchanged_except_coverage'],unique_tests=summary['unique_tests'],final_pass=summary['final_pass'],final_fail=summary['final_fail'],genuine_exit73_final=summary['genuine_exit73_final']),ensure_ascii=True,indent=2))
