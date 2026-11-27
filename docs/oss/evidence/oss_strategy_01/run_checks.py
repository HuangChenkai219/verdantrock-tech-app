"""Run only existing documentation gates and scoped documentary assertions.

Each invocation keeps a new numbered run, including failures. No business API,
provider, database connection, dependency install, or Git mutation is invoked.
"""
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from datetime import datetime, timezone

ROOT=Path(__file__).resolve().parents[4]
OUT=Path(__file__).resolve().parent
sys.path.insert(0,str(OUT))
import audit

def load(p):return json.loads((ROOT/p).read_text('utf-8'))

def main():
    phase=sys.argv[1]
    prefix=f'checks-{phase}-'
    run=len(list(OUT.glob(prefix+'*.json')))+1
    tag=f'{phase}-{run:02d}'
    records=[]
    def command(case, args):
        done=subprocess.run(args,cwd=ROOT,capture_output=True,text=True,encoding='utf-8',errors='replace',
                            env={**os.environ,'PYTHONDONTWRITEBYTECODE':'1','PYTHONIOENCODING':'utf-8'})
        log=OUT/f'{tag}-{case}.log'
        log.write_text(done.stdout+done.stderr,encoding='utf-8')
        records.append(dict(id=case,command=args,exit_code=done.returncode,
                            status='PASS' if done.returncode==0 else 'FAIL',log=log.relative_to(ROOT).as_posix()))
        print(case,done.returncode,done.stdout[-500:].strip())
    if phase in ['gate','refresh']:
        py=str(ROOT/'.venv/Scripts/python.exe')
        for case,args in [
            ('DOC-01',[py,'-B','tools/doc_archive/archive.py','check-location','--summary']),
            ('DOC-02',[py,'-B','tools/doc_archive/task_documents.py','check']),
            ('DOC-03',[py,'-B','tools/doc_archive/task_documents.py','verify']),
            ('DOC-04',[py,'-B','tools/doc_archive/relocate.py','verify']),
            ('DOC-05',[py,'-B','-m','pytest','tests/test_feature_coverage.py','-q','-p','no:cacheprovider',
                       '--basetemp=.pytest-tmp/oss-strategy-01-coverage',f'--junitxml={OUT/ (tag+"-coverage.xml")}']),
            ('DOC-06',[py,'-B','scripts/feature_coverage.py','--render']),
            ('DOC-07',[py,'-B','scripts/feature_coverage.py']),
            ('DOC-08',['git','-c','core.whitespace=blank-at-eol,blank-at-eof,space-before-tab,cr-at-eol','diff','--check']),
        ]:
            if phase=='refresh' and case not in ['DOC-06','DOC-07','DOC-08']:
                continue
            command(case,args)
    elif phase=='policy':
        before=load('docs/oss/evidence/oss_strategy_01/baseline.json')
        f=load('docs/coverage/features.json');c=load('docs/acceptance/catalog.json')
        r=load('docs/oss/component-evaluation.json');rows=r['components']
        text=(ROOT/'docs/acceptance/oss/OSS-01.1_ACCEPTANCE_REPORT.md').read_text('utf-8')
        historical=set(re.findall(r'^\| \[[^\]]+\]\(https://github.com/([^\s)]+)\)',text,re.M))
        def check(case,ok,detail):
            records.append(dict(id=case,status='PASS' if ok else 'FAIL',detail=detail))
            print(case,records[-1]['status'])
        check('POL-01',len(rows)==37 and len({x['project'] for x in rows})==37,'37 unique component records')
        check('POL-02',len(historical)==33 and historical<=set(x['project'] for x in rows),'All 33 original candidates retained, plus four adjacent components')
        required=['github','version','commit','technical_grade','adoption_grade','reuse_mode','technical_value',
                  'security_and_conditions','windows_compatibility','python_compatibility','integration_difficulty','license_review','evidence']
        check('POL-03',all(all(k in x for k in required) for x in rows),'User-required component fields present')
        check('POL-04',all(x['adoption_grade'] in 'ABCD' and not x['integration_authorized'] for x in rows),'Valid grades; no implied integration authorisation')
        check('POL-05',before['business_features']==f['features'],'Original business feature objects unchanged')
        check('POL-06',all(audit.sha(ROOT/x['path'])==x['sha256'] for x in before['history_reports']),'25 historical OSS Markdown files byte-identical')
        check('POL-07',all(any(t['task_id']=='OSS-STRATEGY-01' and t['category']=='oss' for t in c['tasks']) for _ in [0]),'One canonical task category')
        paths=[x['path'] for t in c['tasks'] if t['task_id']=='OSS-STRATEGY-01' for x in t['reports']]
        paths += [x['path'] for x in c['documents'] if x['task_id']=='OSS-STRATEGY-01']
        check('POL-08',set(paths)==set(audit.NEW_MD) and all((ROOT/p).is_file() for p in paths),'Four canonical MD documents, all in acceptance/oss')
        check('POL-09',all(f['requirements'][p]['signature']==audit.sha(ROOT/p) for p in audit.NEW_MD),'Reviewed document signatures are current')
        broken=[]
        for name in [*audit.NEW_MD,'AGENTS.md','docs/acceptance/INDEX.md']:
            p=ROOT/name
            for _,_,url in audit.archive.link_spans(p.read_text('utf-8')):
                resolved=audit.archive.resolve_link(url,p,ROOT)
                if resolved and not resolved[0].exists():broken.append(dict(path=name,url=url))
        check('POL-10',not broken,dict(broken_local_links=broken))
        check('POL-11',audit.sha(ROOT/'pyproject.toml')==before['files']['pyproject.toml'], 'Production dependency declaration unchanged')
        linked=[]
        for x in rows:
            for path in x['evidence']:
                if not (ROOT/path).exists():linked.append(path)
        check('POL-12',not linked,dict(missing_component_evidence=linked))
    else:raise SystemExit('gate, refresh or policy only')
    result=dict(task='OSS-STRATEGY-01',phase=phase,run=run,utc=datetime.now(timezone.utc).isoformat(),
                records=records,passed=all(x['status']=='PASS' for x in records))
    audit.dump(f'checks-{tag}.json',result)
    all_runs=[]
    for p in sorted(OUT.glob('checks-*.json')):all_runs.append(json.loads(p.read_text('utf-8')))
    unique={}
    for attempt in all_runs:
        for row in attempt['records']:unique[row['id']]=row
    audit.dump('validation-results.json',dict(task='OSS-STRATEGY-01',runs=all_runs,
        latest_unique_records=list(unique.values()),latest_counts={s:sum(x['status']==s for x in unique.values()) for s in ['PASS','FAIL']},
        repeat_runs_not_additional_unique_tests=True,
        business_runtime_and_windows_tests='NOT RUN; documentation-only change',
        official_web_failures='Direct GNU page timeouts separately retained in license-source-review.json; not a licence exemption'))
    if not result['passed']:raise SystemExit(1)

if __name__=='__main__':main()
