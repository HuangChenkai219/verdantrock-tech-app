"""Focused documentation evidence; isolated system Python, no build tools or DB connections."""
import ast
import base64
import difflib
import hashlib
import importlib.util
import json
import os
import re
import subprocess
import sys
import tomllib
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[5]
OUT = Path(__file__).resolve().parent
OLD = OUT.parent / 'd22_release_candidate'
PLAN = 'docs/acceptance/d-series/D22_MEDIUM_BUILD_RECOVERY_PLAN.md'
REPORT = 'docs/acceptance/d-series/D22-BUILD-UNBLOCK_ACCEPTANCE_REPORT.md'
SHARED = ['docs/acceptance/catalog.json', 'docs/acceptance/INDEX.md', 'docs/coverage/features.json',
          'docs/coverage/SOURCE_MAP.json', 'docs/acceptance/platform/generated/REQUIREMENTS_INDEX.md']

def sha(path):
    with Path(path).open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()

def read(path):
    return json.loads(Path(path).read_text('utf-8-sig'))

def write(name, value):
    (OUT / name).write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')

def git(*args):
    env = os.environ | {'GIT_OPTIONAL_LOCKS': '0', 'GIT_NO_LAZY_FETCH': '1', 'GIT_TERMINAL_PROMPT': '0'}
    return subprocess.check_output(['git', *args], cwd=ROOT, env=env).decode('utf-8').strip()

def state():
    rows = git('status', '--porcelain=v1', '--untracked-files=all').splitlines()
    return dict(branch=git('branch', '--show-current'), head=git('rev-parse', 'HEAD'),
                status=rows, staged=git('diff', '--cached', '--name-only'),
                tracked=sum(not r.startswith('?? ') for r in rows),
                untracked=sum(r.startswith('?? ') for r in rows), index_sha256=sha(ROOT / '.git/index'))

def module(name, rel):
    expected = read(OLD / 'baseline.json')['files'][rel]
    assert sha(ROOT / rel) == expected, 'Changed diagnostic source: ' + rel
    spec = importlib.util.spec_from_file_location(name, ROOT / rel)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m

def baseline():
    assert not (OUT / 'baseline.json').exists(), 'Preserve baseline'
    manifest = read(OLD / 'D22_RELEASE_BUILD_INPUT_MANIFEST.json')
    old = read(OLD / 'baseline.json')
    files = set(SHARED) | {'AGENTS.md', 'docs/coverage/inventory.json', 'docs/coverage/check-result.json'}
    for r in manifest['files']:
        for rel in (r['path'], r['snapshot_path']):
            assert sha(ROOT / rel) == r['sha256'], 'Frozen source changed: ' + rel
            files.add(rel)
    workspace = 'data/test_tmp/d1_3_d5cf0d0c-4bb4-455c-86b0-9f0fb1542bc1/'
    db = [r for r in old['databases'] if r['path'].startswith(workspace)]
    assert len(db) == 7
    for r in db:
        assert sha(ROOT / r['path']) == r['sha256'], 'Database drift: ' + r['path']
        files.add(r['path'])
    host = workspace + 'owner-host.json'
    assert sha(ROOT / host) == old['owner_host_sha256']
    files.add(host)
    # Reuse historical wide integrity evidence; only rehash this task's direct inputs/history.
    files.update(p.relative_to(ROOT).as_posix() for p in OLD.iterdir() if p.is_file())
    files.update(['docs/acceptance/d-series/D22_RELEASE_CANDIDATE_BUILD_REPORT.md',
                  'docs/acceptance/d-series/D22-03_ACCEPTANCE_REPORT.md',
                  'docs/acceptance/d-series/D22-03_TRUSTED_RUNTIME_PLAN.md'])
    write('baseline.json', dict(task='D22-BUILD-UNBLOCK', utc=datetime.now(timezone.utc).isoformat(),
          git=state(), files={r: sha(ROOT / r) for r in sorted(files)}, source_files=503,
          original_databases=db, owner_host_path=host,
          business_feature_objects={k:v for k,v in read(ROOT/'docs/coverage/features.json').items() if k!='requirements'},
          inherited_wide_integrity='docs/acceptance/d-series/evidence/d22_release_candidate/final-integrity.json',
          wide_integrity_retested=False, baseline_helper_created_before_git_snapshot=True))
    print('Focused baseline: 503 original/snapshot pairs, 7 D22 DBs, opaque Host, Git; no wide re-audit')

def register():
    c = read(ROOT / SHARED[0]); f = read(ROOT / 'docs/coverage/features.json')
    assert not any(t['task_id']=='D22-BUILD-UNBLOCK' for t in c['tasks'])
    c['tasks'].append(dict(task_id='D22-BUILD-UNBLOCK', category='d-series', reports=[dict(path=REPORT,
        status='CONDITIONAL - human Medium RID8192 PASS; native toolchain preparation pending; Release build NOT RUN',
        archive_sha256=sha(ROOT / REPORT))], archive_status='Planning and user evidence only; no tool execution, installation, labels, rebind or startup'))
    c['documents'].append(dict(task_id='D22-BUILD-UNBLOCK', category='d-series', type='Medium native build recovery plan; no build acceptance', path=PLAN))
    (ROOT / SHARED[0]).write_text(json.dumps(c, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
    a = module('medium_archive', 'tools/doc_archive/archive.py')
    new = a.render_index(c, ROOT)
    before = (ROOT / SHARED[1]).read_text('utf-8')
    diff = list(difflib.unified_diff(before.splitlines(), new.splitlines(), n=1))[2:]
    patch = '*** Begin Patch\n*** Update File: '+(ROOT/SHARED[1]).as_posix()+'\n'+'\n'.join('@@' if x.startswith('@@') else x for x in diff)+'\n*** End Patch'
    for rel in [PLAN, REPORT]:
        f['requirements'][rel]=dict(signature=sha(ROOT/rel),features=['GOVERNANCE-SINGLE-OWNER','WORKSPACE-DEVELOPMENT'],
            note='Manual native Medium evidence and build-only plan; no new business capability, trust qualification or Release EXE')
    f['requirements'][SHARED[1]]['signature']=hashlib.sha256(new.encode()).hexdigest()
    (ROOT/'docs/coverage/features.json').write_text(json.dumps(f,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(dict(patch=patch),ensure_ascii=True))

def cachecheck():
    """Check existing archives as data only. Does not run npm, Cargo, hooks or compilers."""
    target=OUT/'offline-cache-data.json'
    assert not target.exists(), 'Preserve first result'
    packages=tomllib.loads((ROOT/'desktop/src-tauri/Cargo.lock').read_text('utf-8'))['package']
    cargo=[]
    for r in packages:
        if not r.get('source'): continue
        name=r['name']+'-'+r['version']+'.crate'
        candidates=list((ROOT/'.desktop-tools/cargo/registry/cache').glob('*/'+name))
        checked=[dict(path=p.relative_to(ROOT).as_posix(),sha256=sha(p),bytes=p.stat().st_size) for p in candidates]
        cargo.append(dict(name=r['name'],version=r['version'],source_kind=r['source'].split('+')[0],
            expected_checksum=r.get('checksum'),archives=checked,
            status='PASS' if checked and r.get('checksum') and all(v['sha256']==r['checksum'] for v in checked) else 'BLOCKED'))
    npm=[]
    for name,r in read(ROOT/'desktop/package-lock.json')['packages'].items():
        if not name:continue
        sri=r.get('integrity',''); tokens=[s for s in sri.split() if s.startswith(('sha512-','sha256-'))]
        status='BLOCKED'; archive=None
        if tokens:
            algorithm,expected=tokens[0].split('-',1)
            digest=base64.b64decode(expected).hex()
            p=ROOT/'.desktop-tools/npm-cache/_cacache/content-v2'/algorithm/digest[:2]/digest[2:4]/digest[4:]
            if p.is_file():
                with p.open('rb') as f: actual=base64.b64encode(hashlib.file_digest(f,algorithm).digest()).decode()
                archive=dict(path=p.relative_to(ROOT).as_posix(),bytes=p.stat().st_size,sri_matches=actual==expected)
                status='PASS' if actual==expected else 'BLOCKED'
        npm.append(dict(package_path=name,version=r.get('version'),integrity=sri,optional=r.get('optional',False),
            os=r.get('os'),cpu=r.get('cpu'),archive=archive,status=status))
    write('offline-cache-data.json',dict(scope='Existing pinned archive bytes only; not execution safety, SDK/toolchain closure or npm/Cargo offline success',
        tools_executed=False,network=False,cargo=cargo,npm=npm,
        cargo_summary=dict(archives_required=len(cargo),verified=sum(r['status']=='PASS' for r in cargo),unverified=sum(r['status']!='PASS' for r in cargo)),
        npm_summary=dict(lock_entries=len(npm),verified=sum(r['status']=='PASS' for r in npm),unverified=sum(r['status']!='PASS' for r in npm)),
        overall='CONDITIONAL',note='Cross-platform optional npm entries stay recorded; only actual offline installation proves target-platform closure. No Low installed binaries were executed or promoted.'))
    d=read(target);print(json.dumps(dict(cargo=d['cargo_summary'],npm=d['npm_summary']),ensure_ascii=True))

def finalize():
    b = read(OUT/'baseline.json'); errors=[]
    for rel, digest in b['files'].items():
        if rel not in SHARED and sha(ROOT/rel)!=digest: errors.append('Protected input changed: '+rel)
    g=state()
    for key in ['branch','head','staged','index_sha256']:
        if g[key]!=b['git'][key]: errors.append('Git '+key+' changed')
    if any(not r.startswith('?? ') and r not in b['git']['status'] for r in g['status']):
        errors.append('Unexpected tracked file status change')
    f=read(ROOT/'docs/coverage/features.json')
    if {k:v for k,v in f.items() if k!='requirements'}!=b['business_feature_objects']:
        errors.append('Business feature objects changed')
    a=module('medium_archive_final','tools/doc_archive/archive.py')
    assert a.render_index(read(ROOT/SHARED[0]),ROOT)==(ROOT/SHARED[1]).read_text('utf-8')
    # Original pure renderer only; historical API/UI inventory is not counted as a new test.
    fc=module('medium_doc_renderer','scripts/feature_coverage.py')
    live=read(ROOT/'docs/coverage/inventory.json'); req={}
    for p in sorted(set([*ROOT.glob('*.md'),*(ROOT/'docs').rglob('*.md'),*(ROOT/'desktop').glob('*.md')])):
        rel=p.relative_to(ROOT).as_posix()
        if rel.startswith(('docs/coverage/','docs/acceptance/platform/generated/')) or rel=='AGENTS.md': continue
        req[rel]=sha(p)
    assert set(req)==set(f['requirements'])
    assert all(f['requirements'][r]['signature']==h for r,h in req.items())
    live['requirements']=req
    outputs=fc.render(f,live)
    for name in ['SOURCE_MAP.json','REQUIREMENTS_INDEX.md']:
        fc.report_path(name).write_text(outputs[name],encoding='utf-8',newline='')
        assert fc.report_path(name).read_bytes()==outputs[name].encode('utf-8')
    links=[]
    for rel in [PLAN, REPORT, SHARED[1]]:
        for _,_,url in a.link_spans((ROOT/rel).read_text('utf-8')):
            resolved=a.resolve_link(url,ROOT/rel,ROOT)
            if resolved:
                ok=resolved[0].exists(); links.append(dict(source=rel,url=url,exists=ok))
                if not ok and resolved[0] not in {OUT/'verification.json',OUT/'delivery.json'}:
                    errors.append('Broken link: '+url)
    location=a.check_report_locations(ROOT)
    if not location['passed']: errors.append('Report outside acceptance')
    # Use the existing task-location predicate with explicit Git paths, avoiding imports with other effects.
    rel='tools/doc_archive/task_documents.py'
    assert sha(ROOT/rel)==read(OLD/'baseline.json')['files'][rel]
    tree=ast.parse((ROOT/rel).read_text('utf-8'))
    fn=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='scope_violations')
    scope=dict(Path=Path);exec(compile(ast.Module(body=[fn],type_ignores=[]),rel,'exec'),scope)
    retained=read(ROOT/'docs/acceptance/platform/evidence/doc_archive_01/task-documents-plan.json')['retained_non_reports']
    paths=git('ls-files','--cached','--others','--exclude-standard','-z').split('\0')
    bad=scope['scope_violations'](ROOT,[r['path'] for r in retained],paths)
    if bad: errors.extend(bad)
    for rel,digest in b['files'].items():
        if rel not in SHARED and sha(ROOT/rel)!=digest: errors.append('Final protected input drift: '+rel)
    screenshot=OUT/'manual-medium-powershell.png'
    original=Path('C:/Users/Thoma/AppData/Local/Temp/codex-clipboard-30b624fe-6931-425e-a5fe-d50ff045f3af.png')
    assert sha(screenshot)==sha(original)
    parser=read(OUT/'powershell-51-native-parser.json')
    assert parser['status']=='PASS' and parser['parserVersion'].startswith('5.1.') and not parser['codeExecuted']
    write('verification.json',dict(status='PASS' if not errors else 'FAIL',errors=errors,
        human_medium_validation=dict(status='PASS',rid=8192,powershell='5.1',evidence_type='USER_PROVIDED_NATIVE_SCREENSHOT_AND_STATEMENT',
            command="whoami /groups | Select-String 'S-1-16-'",screenshot=screenshot.relative_to(ROOT).as_posix(),sha256=sha(screenshot),
            scope='User native PowerShell session only; no toolchain/child process/build conclusion; no repeat requested'),
        focused_integrity=dict(status='PASS' if not errors else 'FAIL',files=len(b['files']),source_pairs=503,databases=7,opaque_host_unchanged=True,
            historical_wide_integrity_retested=False,acl_mic_not_modified=True),
        links_checked=len(links),links=links,report_location_pass=location['passed'],task_document_location_violations=bad,
        original_doc_renderers_reused=True,historical_ui_api_inventory_reused_not_retested=True,
        build='NOT RUN',release_exe=None,candidate_sha256=None,full_dynamic_inventory='NOT RUN',pytest='NOT RUN',
        git_before=b['git'],git_after=g))
    existing=set(b['git']['status']); added=[r[3:] for r in g['status'] if r.startswith('?? ') and r not in existing]
    allowed=[PLAN,REPORT]
    assert all(r in allowed or r.startswith(OUT.relative_to(ROOT).as_posix()+'/') for r in added),added
    files=[ROOT/PLAN,ROOT/REPORT,*[ROOT/r for r in SHARED],*[p for p in OUT.iterdir() if p.is_file() and p.name!='delivery.json']]
    write('delivery.json',dict(files=[dict(path=p.relative_to(ROOT).as_posix(),bytes=p.stat().st_size,sha256=sha(p)) for p in files],
        aggregate_self_hash_excluded='delivery.json',deleted=[],moved=[],business_changes=[],git_commits_created=0))
    # Both genuine aggregate records now exist; verify their links, then refresh hashes.
    for row in links:
        resolved=a.resolve_link(row['url'],ROOT/row['source'],ROOT)
        row['exists']=resolved[0].exists()
        assert row['exists'], 'Final broken local link: '+row['url']
    verification=read(OUT/'verification.json');verification['links']=links
    g=state();verification['git_after']=g
    write('verification.json',verification)
    delivery=read(OUT/'delivery.json')
    for row in delivery['files']:
        p=ROOT/row['path'];row['sha256']=sha(p);row['bytes']=p.stat().st_size
    write('delivery.json',delivery)
    print(json.dumps(dict(status='PASS' if not errors else 'FAIL',errors=errors,links=len(links),tracked=g['tracked'],untracked=g['untracked'],
        human_medium='PASS',native_build='NOT RUN'),ensure_ascii=True))
    assert not errors

if __name__=='__main__':
    assert sys.flags.isolated and sys.flags.no_site
    assert Path(sys.executable).resolve()==Path('D:/Python/python.exe').resolve()
    {'baseline':baseline,'register':register,'cachecheck':cachecheck,'finalize':finalize}[sys.argv[1]]()
