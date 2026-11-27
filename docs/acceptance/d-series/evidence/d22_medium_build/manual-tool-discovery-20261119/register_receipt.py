"""Append native screenshot evidence and refresh existing document mapping only."""
import hashlib
import importlib.util
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[6]
OUT=Path(__file__).resolve().parent
PRIOR=OUT.parent
PLAN='docs/acceptance/d-series/D22_MEDIUM_BUILD_RECOVERY_PLAN.md'

def sha(p):
    with Path(p).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()

def load(p):return json.loads(Path(p).read_text('utf-8-sig'))

def git(*args):
    env=os.environ|{'GIT_OPTIONAL_LOCKS':'0','GIT_NO_LAZY_FETCH':'1','GIT_TERMINAL_PROMPT':'0'}
    return subprocess.check_output(['git',*args],cwd=ROOT,env=env).decode('utf-8').rstrip('\r\n')

def state():
    rows=git('status','--porcelain=v1','--untracked-files=all').splitlines()
    return dict(branch=git('branch','--show-current'),head=git('rev-parse','HEAD'),staged=git('diff','--cached','--name-only'),
        index_sha256=sha(ROOT/'.git/index'),tracked=sum(not r.startswith('?? ') for r in rows),untracked=sum(r.startswith('?? ') for r in rows))

def module(name,rel):
    assert sha(ROOT/rel)==load(PRIOR.parent/'d22_release_candidate/baseline.json')['files'][rel]
    spec=importlib.util.spec_from_file_location(name,ROOT/rel);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m

def main():
    assert not (OUT/'receipt.json').exists(),'Preserve original receipt'
    before=state();original=load(PRIOR/'baseline.json');protected=[*original['original_databases'],dict(path=original['owner_host_path'],sha256=original['files'][original['owner_host_path']])]
    assert all(sha(ROOT/r['path'])==r['sha256'] for r in protected)
    images=['154601e6-ab88-4292-b405-a4d0a369b18b','fcd2445b-615e-42e1-a25e-f0140fa101f2','6a52a297-e317-44f9-9b64-92a8cebc36a0','3cb61124-cd81-4cf4-8f69-6e7db979cfe5']
    entries=[]
    for i,key in enumerate(images,1):
        src=Path('C:/Users/Thoma/AppData/Local/Temp')/('codex-clipboard-'+key+'.png');dst=OUT/('query-output-'+str(i)+'.png')
        assert not dst.exists();shutil.copyfile(src,dst);assert sha(src)==sha(dst)
        entries.append(dict(source=str(src),path=dst.relative_to(ROOT).as_posix(),bytes=dst.stat().st_size,sha256=sha(dst)))
    features=ROOT/'docs/coverage/features.json';f=load(features);before_features={k:v for k,v in f.items() if k!='requirements'}
    f['requirements'][PLAN]['signature']=sha(ROOT/PLAN)
    f['requirements'][PLAN]['note']='Native Medium tool query returned 2026-11-19; Node signature Valid, qualified Rust/MSVC/SDK not found in query; no repeat requested, no installation/build/rebind'
    features.write_text(json.dumps(f,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    fc=module('receipt_doc_renderer','scripts/feature_coverage.py');live=load(ROOT/'docs/coverage/inventory.json');req={}
    for p in sorted(set([*ROOT.glob('*.md'),*(ROOT/'docs').rglob('*.md'),*(ROOT/'desktop').glob('*.md')])):
        rel=p.relative_to(ROOT).as_posix()
        if rel.startswith(('docs/coverage/','docs/acceptance/platform/generated/')) or rel=='AGENTS.md':continue
        req[rel]=sha(p)
    assert set(req)==set(f['requirements']) and all(f['requirements'][k]['signature']==v for k,v in req.items())
    live['requirements']=req;outputs=fc.render(f,live)
    for name in ['SOURCE_MAP.json','REQUIREMENTS_INDEX.md']:
        dest=fc.report_path(name)
        if dest.read_bytes()!=outputs[name].encode('utf-8'):dest.write_text(outputs[name],encoding='utf-8',newline='')
    archive=module('receipt_archive','tools/doc_archive/archive.py')
    assert archive.render_index(load(ROOT/'docs/acceptance/catalog.json'),ROOT)==(ROOT/'docs/acceptance/INDEX.md').read_text('utf-8')
    assert before_features=={k:v for k,v in load(features).items() if k!='requirements'}
    assert all(sha(ROOT/r['path'])==r['sha256'] for r in protected)
    for rel in ['docs/coverage/inventory.json','docs/coverage/check-result.json']:
        assert sha(ROOT/rel)==original['files'][rel]
    links=[]
    for _,_,url in archive.link_spans((ROOT/PLAN).read_text('utf-8')):
        resolved=archive.resolve_link(url,ROOT/PLAN,ROOT)
        if resolved:
            assert resolved[0].exists() or resolved[0]==OUT/'receipt.json',url
            links.append(url)
    data=dict(date='2026-11-19',task='D22-BUILD-UNBLOCK',kind='APPENDED_USER_NATIVE_TOOL_QUERY',
        source_type='USER_PROVIDED_SCREENSHOTS',raw_json_available=False,not_a_full_json_transcription=True,
        captured_at_visible='2026-11-19T00:52:29.5721476+08:00',powershell='5.1.26100.9818',
        human_medium_rid8192='PASS - inherited accepted evidence, not repeated',query_completed='PASS',
        observed_tool_count=5,observed_tools=[
            dict(name='node.exe',version='24.16.0',signature='Valid',signer='OpenJS Foundation',scope='candidate reuse; full npm/tool closure not yet accepted'),
            dict(name='npm-cli.js',signature='NotSigned',scope='script; check distribution provenance, not automatic malicious finding'),
            dict(name='npm.cmd',signature='UnknownError',scope='wrapper; no automatic vulnerability conclusion'),
            dict(name='hermes/git/usr/bin/link.exe',signature='NotSigned',scope='not accepted as Microsoft MSVC linker; not executed'),
            dict(name='Windows PowerShell/powershell.exe',signature='Valid',signer='Microsoft Windows')],
        not_detected_in_requested_scope=['rustc','cargo','MSVC cl/link','Windows SDK rc','Visual Studio instances'],
        computer_wide_absence_proven=False,visual_studio_instances_visible=[],
        directories=dict(independent_build_root_exists=False,user_cargo_registry_exists=False,user_npm_cache_exists=True,original_project_cargo_and_npm_cache_label='Low'),
        toolchain_preparation='BLOCKED - qualified toolchain/package provenance and preparation approval incomplete',release_build='NOT RUN',candidate_exe=None,
        images=entries,official_sources=[
            'https://rust-lang.org/install','https://rust-lang.github.io/rustup/installation/windows-msvc.html',
            'https://v2.tauri.app/start/prerequisites/',
            'https://learn.microsoft.com/en-us/visualstudio/install/create-an-offline-installation-of-visual-studio?view=vs-2022'],
        fixed_rust_manifest_query=dict(url='https://static.rust-lang.org/dist/channel-rust-1.99.1.toml',web_tool_result='not accessible',
            system_python_result='WinError10013 before HTTP response; no payload downloaded',official_version_availability='UNKNOWN',no_escalation_or_retry=True),
        protection=dict(seven_original_databases_and_opaque_host_unchanged=True,no_identity_or_security_descriptor_operations=True,
            production_source_dependencies_unmodified_by_this_task=True,historical_reports_and_evidence_not_rewritten=True),
        checks=dict(plan_local_links=len(links),original_catalog_index_consistent=True,original_doc_renderers_only=True,full_dynamic_inventory='NOT RUN',pytest='NOT RUN'),
        git_before=before,git_after=None,changed_documents=[PLAN,'docs/coverage/features.json','docs/coverage/SOURCE_MAP.json'],
        note='Supplement only. No new acceptance task; old formal report and old verification retained. No new download/install/execution authorization inferred from screenshots.')
    receipt=OUT/'receipt.json';receipt.write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    after=state();assert all(before[k]==after[k] for k in ['branch','head','staged','index_sha256','tracked'])
    data['git_after']=after
    data['delivery_files']=[dict(path=p.relative_to(ROOT).as_posix(),sha256=sha(p),bytes=p.stat().st_size) for p in [ROOT/PLAN,features,ROOT/'docs/coverage/SOURCE_MAP.json',*sorted(p for p in OUT.iterdir() if p.is_file() and p!=receipt)]]
    receipt.write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    for _,_,url in archive.link_spans((ROOT/PLAN).read_text('utf-8')):
        resolved=archive.resolve_link(url,ROOT/PLAN,ROOT)
        if resolved:assert resolved[0].exists(),url
    print(json.dumps(dict(status='PASS',scope='native screenshot receipt and document checks only',screenshots=4,plan_links=len(links),git=after,build='NOT RUN'),ensure_ascii=True))

if __name__=='__main__':
    assert sys.flags.isolated and sys.flags.no_site
    main()
