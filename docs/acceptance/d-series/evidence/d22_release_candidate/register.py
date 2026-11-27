"""Register blocked release task and render only documentary derivatives.

Never calls live inventory, pytest, Node, Tauri, Cargo or original .venv.
"""
import difflib,hashlib,importlib.util,json
from pathlib import Path
from audit import ROOT,OUT,sha,dump,load

def module(name,relative):
    spec=importlib.util.spec_from_file_location(name,ROOT/relative);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m

def main():
    b=load('baseline.json');cp=ROOT/'docs/acceptance/catalog.json';fp=ROOT/'docs/coverage/features.json'
    assert sha(cp)==b['files']['docs/acceptance/catalog.json'] and sha(fp)==b['files']['docs/coverage/features.json']
    c=json.loads(cp.read_text('utf-8'));f=json.loads(fp.read_text('utf-8'))
    dump('business-features-before.json',dict(features=f['features'],controls=f['controls'],apis=f['apis'],cli=f['cli'],sources=f['sources']))
    report='docs/acceptance/d-series/D22_RELEASE_CANDIDATE_BUILD_REPORT.md';task='D22-RELEASE-CANDIDATE'
    assert not any(t['task_id']==task for t in c['tasks'])
    c['tasks'].append(dict(task_id=task,category='d-series',reports=[dict(path=report,status='BLOCKED - Low toolchain preflight; build NOT RUN; no Release EXE or actual SHA256',archive_sha256=sha(ROOT/report))],archive_status='Single user-named report; no build, MIC change, deployment or rebind'))
    cp.write_text(json.dumps(c,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    archive=module('verified_archive_renderer','tools/doc_archive/archive.py');index=ROOT/'docs/acceptance/INDEX.md';new=archive.render_index(c,ROOT)
    diff=list(difflib.unified_diff(index.read_text('utf-8').splitlines(),new.splitlines(),n=1))[2:]
    patch='*** Begin Patch\n*** Update File: '+index.as_posix()+'\n'+'\n'.join('@@' if r.startswith('@@') else r for r in diff)+'\n*** End Patch'
    dump('index-generated-patch.json',dict(renderer='tools/doc_archive/archive.py:render_index',patch=patch,generated_sha256=hashlib.sha256(new.encode()).hexdigest()))
    f['requirements'][report]=dict(signature=sha(ROOT/report),features=['GOVERNANCE-SINGLE-OWNER','WORKSPACE-DEVELOPMENT'],note='Blocked Release candidate preparation only; no build tool execution, Release binary, new trust qualification, deployment or rebind')
    f['requirements']['docs/acceptance/INDEX.md']['signature']=hashlib.sha256(new.encode()).hexdigest()
    fp.write_text(json.dumps(f,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print('Registered one blocked release task; no feature status changes; original-renderer index patch ready')

def derive():
    archive=module('verified_archive_check','tools/doc_archive/archive.py');c=json.loads((ROOT/'docs/acceptance/catalog.json').read_text('utf-8'))
    assert (ROOT/'docs/acceptance/INDEX.md').read_text('utf-8')==archive.render_index(c,ROOT)
    # The imported module itself is standard-library only; do not invoke inventory/main.
    fc=module('verified_document_renderer','scripts/feature_coverage.py')
    live=json.loads((ROOT/'docs/coverage/inventory.json').read_text('utf-8'));source_mismatches=[]
    for rel,digest in live['sources'].items():
        source=fc.TEMPLATE/rel[len('template/'):] if rel.startswith('template/') else ROOT/rel
        if sha(source)!=digest:source_mismatches.append(rel)
    assert not source_mismatches,'Do not reuse changed source snapshot'
    requirements={}
    for p in sorted(set([*ROOT.glob('*.md'),*(ROOT/'docs').rglob('*.md'),*(ROOT/'desktop').glob('*.md')])):
        rel=p.relative_to(ROOT).as_posix()
        if rel.startswith(('docs/coverage/','docs/acceptance/platform/generated/')) or rel=='AGENTS.md':continue
        requirements[rel]=sha(p)
    f=json.loads((ROOT/'docs/coverage/features.json').read_text('utf-8'))
    assert set(requirements)==set(f['requirements'])
    assert all(f['requirements'][k]['signature']==v for k,v in requirements.items())
    live['requirements']=requirements
    outputs=fc.render(f,live)
    changed=[]
    for name in ['SOURCE_MAP.json','REQUIREMENTS_INDEX.md']:
        p=fc.report_path(name);p.write_text(outputs[name],encoding='utf-8',newline='');changed.append(p.relative_to(ROOT).as_posix())
    location=archive.check_report_locations(ROOT)
    dump('document-derivation.json',dict(status='PASS' if location['passed'] else 'BLOCKED',
        original_renderer='scripts/feature_coverage.py:render',outputs=changed,
        scope='Deterministic document derivatives only; freshly verified source fingerprints and requirements, reused historical UI/API inventory; no full live inventory/pytest performed',
        source_fingerprints_verified=len(live['sources']),requirements_verified=len(requirements),location_check=location,
        full_dynamic_inventory='NOT RUN',pytest='NOT RUN',historical_inventory_and_check_result_unchanged=True))
    assert location['passed']
    print('Fresh documentary index/source-hash/location checks PASS; dynamic inventory and pytest NOT RUN')
if __name__=='__main__':
    if __import__('sys').argv[1:] == ['derive']:derive()
    else:main()
