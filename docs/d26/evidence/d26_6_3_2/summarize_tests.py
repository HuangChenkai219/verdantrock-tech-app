"""Summarize actual XML, keeping failures and deduplicating retests."""
from pathlib import Path
import json,xml.etree.ElementTree as ET,sqlite3
out=Path(__file__).parent
latest={};runs=[]
for p in sorted(out.glob('*.xml'),key=lambda p:p.stat().st_mtime_ns):
    cases=[]
    for c in ET.parse(p).iter('testcase'):
        status='FAIL' if c.find('failure') is not None or c.find('error') is not None else 'SKIPPED' if c.find('skipped') is not None else 'PASS'
        key=c.get('classname','')+'::'+c.get('name','')
        cases.append(dict(id=key,status=status))
        if p.name not in {'red.xml','coverage.xml'}:latest[key]=dict(status=status,evidence=p.name)
    runs.append(dict(evidence=p.name,cases=cases,passed=sum(c['status']=='PASS' for c in cases),failed=sum(c['status']=='FAIL' for c in cases)))
result=dict(runs=runs,latest=latest,unique_cases=len(latest),final_pass=sum(c['status']=='PASS' for c in latest.values()),final_fail=sum(c['status']=='FAIL' for c in latest.values()),
    interrupted_logs=['final.log','accepted.log'],note='Interrupted attempts have no completed XML and are not counted as passed. Repeated cases count once; red collection error is preserved separately.')
(out/'test-summary.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
print(json.dumps({k:v for k,v in result.items() if k not in {'runs','latest'}},indent=2))
# Read only the new isolated test databases; no original database is opened.
root=out.resolve().parents[3];records=[]
for folder in ['d26632-owner-final','d26632-repair-retest','d26632-legacy-final','d26632-expired-retest']:
    for p in (root/'.pytest-tmp'/folder).rglob('worker.sqlite3'):
        with sqlite3.connect(p.resolve().as_uri()+'?mode=ro',uri=True) as con:
            con.row_factory=sqlite3.Row;con.execute('PRAGMA query_only=ON')
            names={r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            snapshot=dict(path=str(p),quick_check=con.execute('PRAGMA quick_check').fetchone()[0])
            for table in ['worker_runs','worker_steps','provider_usage','worker_commands','worker_events']:
                if table not in names:continue
                rows=[dict(r) for r in con.execute('SELECT * FROM '+table)]
                # Exclude lease tokens; all remaining evidence belongs to synthetic fixtures.
                for row in rows:
                    row.pop('lease_token',None)
                snapshot[table]=rows
            records.append(snapshot)
(out/'synthetic-state.json').write_text(json.dumps(records,indent=2)+'\n',encoding='utf-8')
