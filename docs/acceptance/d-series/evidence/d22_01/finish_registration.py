"""Finish approved document registration after direct generator write failure."""
import importlib.util,json
from audit import ROOT,OUT,sha,dump
path=ROOT/'tools/doc_archive/archive.py';spec=importlib.util.spec_from_file_location('original_archive',path);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
c=json.loads((ROOT/'docs/acceptance/catalog.json').read_text('utf-8'))
generated=m.render_index(c,ROOT)
assert (ROOT/'docs/acceptance/INDEX.md').read_text('utf-8')==generated
fp=ROOT/'docs/coverage/features.json';b=json.loads((OUT/'baseline.json').read_text('utf-8'))
assert sha(fp)==b['files']['docs/coverage/features.json']
f=json.loads(fp.read_text('utf-8'));report='docs/acceptance/d-series/D22-01_ACCEPTANCE_REPORT.md'
f['requirements'][report]=dict(signature=sha(ROOT/report),features=['GOVERNANCE-SINGLE-OWNER','WORKER-AUTHORITY','WORKER-RUNTIME','WORKSPACE-DEVELOPMENT'],note='D22-01 readonly investigation and binding/runtime proposal; actual Low rejection PASS; runtime/native GUI BLOCKED; no business, authorization or E2E status promotion')
f['requirements']['docs/acceptance/INDEX.md']['signature']=sha(ROOT/'docs/acceptance/INDEX.md')
fp.write_text(json.dumps(f,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
dump('index-generation-verification.json',dict(original_generator='tools/doc_archive/archive.py:render_index',
    actual_index_matches_original_generator=True,index_sha256=sha(ROOT/'docs/acceptance/INDEX.md'),
    first_attempt='register-01.txt',direct_write_failure='OSError 22; generator unchanged',
    completion='Exact original generated row applied using file editor; full text equality verified; not a hand-maintained alternative index'))
print('Original renderer full-text equality PASS; requirements-only mapping registered')
