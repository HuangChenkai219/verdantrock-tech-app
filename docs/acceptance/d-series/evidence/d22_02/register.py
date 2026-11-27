"""Register one documentary recovery task; derive INDEX using the original renderer."""
import difflib,importlib.util,json
from audit import ROOT,OUT,SHARED,dump,sha
b=json.loads((OUT/'baseline.json').read_text('utf-8'));fp=ROOT/'docs/coverage/features.json';cp=ROOT/'docs/acceptance/catalog.json'
assert sha(fp)==b['files']['docs/coverage/features.json'] and sha(cp)==b['files']['docs/acceptance/catalog.json']
f=json.loads(fp.read_text('utf-8'));c=json.loads(cp.read_text('utf-8'));report='docs/acceptance/d-series/D22-02_EXE_RECOVERY_ACCEPTANCE_REPORT.md'
dump('business-features-before.json',dict(features=f['features'],controls=f['controls'],apis=f['apis'],cli=f['cli'],sources=f['sources']))
assert not any(t['task_id']=='D22-02' for t in c['tasks'])
c['tasks'].append(dict(task_id='D22-02',category='d-series',reports=[dict(path=report,status='BLOCKED - no exact original EXE hash match; inaccessible directories and archive limitations retained',archive_sha256=sha(ROOT/report))],archive_status='Single original; read-only recovery search; no deployment, rebinding or launch'))
cp.write_text(json.dumps(c,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
spec=importlib.util.spec_from_file_location('original_archive',ROOT/'tools/doc_archive/archive.py');m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
index=ROOT/'docs/acceptance/INDEX.md';expected=m.render_index(c,ROOT)
diff=list(difflib.unified_diff(index.read_text('utf-8').splitlines(),expected.splitlines(),n=1))[2:]
patch='*** Begin Patch\n*** Update File: '+index.as_posix()+'\n'+'\n'.join('@@' if r.startswith('@@') else r for r in diff)+'\n*** End Patch'
dump('index-generated-patch.json',dict(original_renderer='tools/doc_archive/archive.py:render_index',patch=patch,generated_sha256=__import__('hashlib').sha256(expected.encode()).hexdigest(),
    direct_write_note='D22-01 established direct generator write OSError 22. Use original renderer result and file editor, then verify full equality; no generator/security changes.'))
f['requirements'][report]=dict(signature=sha(ROOT/report),features=['GOVERNANCE-SINGLE-OWNER','WORKSPACE-DEVELOPMENT'],note='D22-02 read-only original EXE hash recovery; no matching binary; runtime/native/Owner status remains BLOCKED; no source or authorization changes')
f['requirements']['docs/acceptance/INDEX.md']['signature']=__import__('hashlib').sha256(expected.encode()).hexdigest()
fp.write_text(json.dumps(f,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
print('Registered D22-02 BLOCKED; original renderer patch recorded; business feature objects unchanged')
