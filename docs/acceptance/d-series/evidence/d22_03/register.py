"""Register four D22-03 planning documents without promoting business states."""
import difflib,hashlib,importlib.util,json
from audit import ROOT,OUT,sha,dump
b=json.loads((OUT/'baseline.json').read_text('utf-8'));cp=ROOT/'docs/acceptance/catalog.json';fp=ROOT/'docs/coverage/features.json'
assert sha(cp)==b['files']['docs/acceptance/catalog.json'] and sha(fp)==b['files']['docs/coverage/features.json']
c=json.loads(cp.read_text('utf-8'));f=json.loads(fp.read_text('utf-8'))
dump('business-features-before.json',dict(features=f['features'],controls=f['controls'],apis=f['apis'],cli=f['cli'],sources=f['sources']))
report='docs/acceptance/d-series/D22-03_ACCEPTANCE_REPORT.md'
plans=['docs/acceptance/d-series/D22-03_EXACT_REBIND_PLAN.md','docs/acceptance/d-series/D22-03_TRUSTED_RUNTIME_PLAN.md','docs/acceptance/d-series/D22-03_STARTUP_WRITE_SCOPE.md']
assert not any(t['task_id']=='D22-03' for t in c['tasks'])
c['tasks'].append(dict(task_id='D22-03',category='d-series',reports=[dict(path=report,status='CONDITIONAL - preparation delivered; exact final Release EXE and implementation approval BLOCKED',archive_sha256=sha(ROOT/report))],archive_status='Single original; planning only; no rebind, deployment, label changes or startup writes'))
for p in plans:c['documents'].append(dict(task_id='D22-03',category='d-series',type='planning / not executed',path=p))
cp.write_text(json.dumps(c,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
spec=importlib.util.spec_from_file_location('original_archive',ROOT/'tools/doc_archive/archive.py');m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
index=ROOT/'docs/acceptance/INDEX.md';generated=m.render_index(c,ROOT)
diff=list(difflib.unified_diff(index.read_text('utf-8').splitlines(),generated.splitlines(),n=1))[2:]
patch='*** Begin Patch\n*** Update File: '+index.as_posix()+'\n'+'\n'.join('@@' if r.startswith('@@') else r for r in diff)+'\n*** End Patch'
dump('index-generated-patch.json',dict(original_renderer='tools/doc_archive/archive.py:render_index',patch=patch,generated_sha256=hashlib.sha256(generated.encode()).hexdigest()))
for p in [report,*plans]:
    f['requirements'][p]=dict(signature=sha(ROOT/p),features=['GOVERNANCE-SINGLE-OWNER','WORKER-AUTHORITY','WORKER-RUNTIME','WORKSPACE-DEVELOPMENT'],note='D22-03 planning and read-only prerequisite review only; Release artifact SHA, rebind, Medium runtime and GUI NOT VERIFIED; no source, authority, business or E2E status changes')
f['requirements']['docs/acceptance/INDEX.md']['signature']=hashlib.sha256(generated.encode()).hexdigest()
fp.write_text(json.dumps(f,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
print('One D22-03 task and three planning attachments registered; final execution still BLOCKED')
