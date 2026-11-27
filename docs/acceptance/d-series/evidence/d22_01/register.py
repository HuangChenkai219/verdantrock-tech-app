"""Register this blocked task only, preserving business feature objects."""
import json,subprocess,sys
from audit import ROOT,OUT,dump,sha
report='docs/acceptance/d-series/D22-01_ACCEPTANCE_REPORT.md'
cat=ROOT/'docs/acceptance/catalog.json';fp=ROOT/'docs/coverage/features.json'
b=json.loads((OUT/'baseline.json').read_text('utf-8'))
assert sha(cat)==b['files'][cat.relative_to(ROOT).as_posix()]
assert sha(fp)==b['files'][fp.relative_to(ROOT).as_posix()]
c=json.loads(cat.read_text('utf-8'));f=json.loads(fp.read_text('utf-8'))
dump('business-features-before.json',dict(features=f['features'],controls=f['controls'],apis=f['apis'],cli=f['cli'],sources=f['sources']))
assert not any(t['task_id']=='D22-01' for t in c['tasks'])
c['tasks'].append(dict(task_id='D22-01',category='d-series',reports=[dict(path=report,status='BLOCKED - native EXE pin mismatch; trusted runtime and GUI startup not deployed',archive_sha256=sha(ROOT/report))],archive_status='Single original; binding/runtime proposal only; no rebinding, original database writes or production authorization'))
cat.write_text(json.dumps(c,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
subprocess.run([sys.executable,'-B','tools/doc_archive/archive.py','index'],cwd=ROOT,check=True)
f['requirements'][report]=dict(signature=sha(ROOT/report),features=['GOVERNANCE-SINGLE-OWNER','WORKER-AUTHORITY','WORKER-RUNTIME','WORKSPACE-DEVELOPMENT'],note='D22-01 readonly investigation and binding/runtime proposal; actual Low rejection PASS; runtime/native GUI BLOCKED; no business, authorization or E2E status promotion')
f['requirements']['docs/acceptance/INDEX.md']['signature']=sha(ROOT/'docs/acceptance/INDEX.md')
fp.write_text(json.dumps(f,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
print('Registered D22-01 BLOCKED; existing business/control/API/CLI/source objects unchanged')
