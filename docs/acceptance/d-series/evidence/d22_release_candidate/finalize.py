"""Final read-only original-state checks and truthful blocked-build delivery."""
import ast,ctypes,hashlib,importlib.util,json,os,re
from datetime import datetime,timezone
from pathlib import Path
from audit import ROOT,OUT,SHARED,sha,dump,load,state,protection

def module(name,rel):
    spec=importlib.util.spec_from_file_location(name,ROOT/rel);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m

def main():
    b=load('baseline.json');errors=[];changed=[]
    for rel,before in b['files'].items():
        p=ROOT/rel;after=sha(p) if p.is_file() else None
        if before!=after:
            changed.append(dict(path=rel,before_sha256=before,after_sha256=after))
            if rel not in SHARED:errors.append('Existing asset drift: '+rel)
    db=[]
    for r in b['databases']:
        p=ROOT/r['path'];actual=sha(p) if p.is_file() else None;db.append(dict(path=r['path'],sha256=actual,unchanged=actual==r['sha256']))
        if actual!=r['sha256']:errors.append('Database drift: '+r['path'])
    pr=protection()
    if pr['errors']:errors.extend(pr['errors'])
    if pr['groups']!=b['protection']['groups']:errors.append('Protected groups changed')
    host=ROOT/'data/test_tmp/d1_3_d5cf0d0c-4bb4-455c-86b0-9f0fb1542bc1/owner-host.json'
    if sha(host)!=b['owner_host_sha256']:errors.append('Host envelope changed')
    source=ROOT/'src/verdantrock_leads/management/owner_runtime.py';tree=ast.parse(source.read_text('utf-8'))
    fn=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='current_windows_sid_sha256');scope=dict(os=os,ctypes=ctypes,hashlib=hashlib)
    exec(compile(ast.Module(body=[fn],type_ignores=[]),str(source),'exec'),scope)
    previous_sid=json.loads((OUT.parent/'d22_03/identity-before.json').read_text('utf-8'))['sid_fingerprint_double_sha256']
    sid_unchanged=hashlib.sha256(scope['current_windows_sid_sha256']().encode()).hexdigest()==previous_sid
    if not sid_unchanged:errors.append('Current SID fingerprint changed')
    wm=module('verified_label_reader','docs/acceptance/d-series/evidence/d22_01/inspect_windows.py');pre=load('preflight.json');labels=[]
    for r in pre['tools']:
        now=wm.descriptor(Path(r['path']));labels.append(dict(path=r['path'],unchanged=now==r['security']))
        if now!=r['security']:errors.append('Tool security state changed: '+r['path'])
        if r.get('sha256') and sha(Path(r['path']))!=r['sha256']:errors.append('Tool bytes changed: '+r['path'])
        if r['executed']:errors.append('Unexpected build tool execution flag')
    if pre['build_allowed'] or pre['tools_executed']:errors.append('Low gate was bypassed')
    inp=load('D22_RELEASE_BUILD_INPUT_MANIFEST.json');snapshot_paths=[]
    for r in inp['files']:
        original=ROOT/r['path'];snap=ROOT/r['snapshot_path'];snapshot_paths.append(snap)
        if sha(original)!=r['sha256'] or sha(snap)!=r['sha256']:errors.append('Frozen input drift: '+r['path'])
    if any(p.suffix.lower() in ['.exe','.pyd','.dll','.sqlite3','.db','.md'] for p in snapshot_paths):errors.append('Unexpected binary/database/MD in source-only snapshot')
    artifact=load('D22_RELEASE_ARTIFACT_INTEGRITY.json')
    if artifact['candidate'] is not None or artifact['actual_exe_sha256'] is not None or artifact['exe_generated']:errors.append('False candidate metadata')
    if re.search(r'\b[0-9a-fA-F]{64}\b',(OUT/'D22_RELEASE_CANDIDATE_SHA256.txt').read_text('utf-8')):errors.append('Digest substituted for missing candidate')
    if (OUT/'D22_RELEASE_BUILD_LOG_02.txt').exists():errors.append('Unexpected second-build log')
    artifact['review_only_source_snapshot_security']=wm.descriptor(ROOT/inp['snapshot_root'])
    artifact['review_snapshot_executed']=False
    dump('D22_RELEASE_ARTIFACT_INTEGRITY.json',artifact)
    original_outputs=load('original-output-baseline.json')
    for r in [original_outputs['debug_exe'],*original_outputs['frontend_dist_files']]:
        if sha(ROOT/r['path'])!=r['sha256']:errors.append('Existing build output drift: '+r['path'])
    current_dist={p.relative_to(ROOT).as_posix() for p in (ROOT/'desktop/dist').rglob('*') if p.is_file()}
    if current_dist!={r['path'] for r in original_outputs['frontend_dist_files']}:errors.append('Original frontend dist file set changed')
    if Path('D:/Thoma/VerdantRock-D22-Trusted').exists():errors.append('Trusted runtime unexpectedly created')
    g=state()
    for key in ['branch','head','staged','index_sha256']:
        if g[key]!=b['git'][key]:errors.append('Git '+key+' changed')
    f=json.loads((ROOT/'docs/coverage/features.json').read_text('utf-8'));before=load('business-features-before.json')
    if any(f[k]!=v for k,v in before.items()):errors.append('Business feature/control/API/CLI/source objects changed')
    report=ROOT/'docs/acceptance/d-series/D22_RELEASE_CANDIDATE_BUILD_REPORT.md';cat=json.loads((ROOT/'docs/acceptance/catalog.json').read_text('utf-8'))
    task=next(t for t in cat['tasks'] if t['task_id']=='D22-RELEASE-CANDIDATE')
    if sha(report)!=task['reports'][0]['archive_sha256'] or sha(report)!=f['requirements'][report.relative_to(ROOT).as_posix()]['signature']:errors.append('Report signature mismatch')
    archive=module('verified_archive','tools/doc_archive/archive.py')
    if (ROOT/'docs/acceptance/INDEX.md').read_text('utf-8')!=archive.render_index(cat,ROOT):errors.append('Original index renderer mismatch')
    derive=load('document-derivation.json')
    if derive['status']!='PASS':errors.append('Document-only derivation failed')
    if sha(ROOT/'docs/coverage/inventory.json')!=b['files']['docs/coverage/inventory.json'] or sha(ROOT/'docs/coverage/check-result.json')!=b['files']['docs/coverage/check-result.json']:errors.append('Historical inventory/check result changed')
    # Verify the two derived documents against the original pure renderer; never run inventory.
    fc=module('verified_pure_renderer','scripts/feature_coverage.py');live=json.loads((ROOT/'docs/coverage/inventory.json').read_text('utf-8'))
    live['requirements']={}
    for p in sorted(set([*ROOT.glob('*.md'),*(ROOT/'docs').rglob('*.md'),*(ROOT/'desktop').glob('*.md')])):
        rel=p.relative_to(ROOT).as_posix()
        if rel.startswith(('docs/coverage/','docs/acceptance/platform/generated/')) or rel=='AGENTS.md':continue
        live['requirements'][rel]=sha(p)
    rendered=fc.render(f,live)
    for name in ['SOURCE_MAP.json','REQUIREMENTS_INDEX.md']:
        if fc.report_path(name).read_bytes()!=rendered[name].encode('utf-8'):errors.append('Document renderer drift: '+name)
    dump('final-integrity.json',dict(status='PASS' if not errors else 'FAIL',errors=errors,utc=datetime.now(timezone.utc).isoformat(),
        existing_files_checked=len(b['files']),existing_changes=changed,databases_checked=len(db),databases=db,
        protected_group_counts={k:len(v) for k,v in pr['groups'].items()},protected_groups_unchanged=pr['groups']==b['protection']['groups'],
        owner_host_sha256=sha(host),owner_host_unchanged=sha(host)==b['owner_host_sha256'],sid_fingerprint_unchanged=sid_unchanged,
        tool_security_unchanged=labels,source_snapshot_files_verified=len(snapshot_paths),original_outputs_unchanged=True,
        git_before=b['git'],git_after=g,build='NOT RUN',build_tools_executed=0,candidate_exe=None,candidate_sha256=None,
        full_dynamic_inventory='NOT RUN',pytest='NOT RUN',document_only_checks='PASS' if not errors else 'FAIL',
        no_mic_acl_dependency_binding_database_or_runtime_changes=True,
        command='D:/Python/python.exe -I -S -B; final direct pass executes finalize.py through the audited diagnostic bootstrap'))
    excluded={'D22_RELEASE_DELIVERY_MANIFEST.json','evidence-index.json','validation.json'};files=[]
    for p in [report,*sorted(OUT.rglob('*')),*snapshot_paths]:
        if p.is_file() and p.name not in excluded:
            files.append(dict(path=p.relative_to(ROOT).as_posix(),bytes=p.stat().st_size,sha256=sha(p),change='added',purpose='source review snapshot, never executed' if p in snapshot_paths else 'blocked-build report/evidence'))
    files.extend(dict(**r,change='modified',purpose='document source/original renderer output only') for r in changed)
    aggregates=[(OUT/n).relative_to(ROOT).as_posix() for n in sorted(excluded)]
    dump('D22_RELEASE_DELIVERY_MANIFEST.json',dict(files=files,added_hashed_count=sum(r['change']=='added' for r in files),modified_count=len(changed),
        unhashed_aggregate_files=aggregates,self_hash_exclusions=sorted(excluded),moved=[],deleted=[],built_executables=[],status='BLOCKED'))
    dump('evidence-index.json',dict(task='D22-RELEASE-CANDIDATE',status='BLOCKED',report=report.relative_to(ROOT).as_posix(),files=files,
        aggregate_files=aggregates,build_command_execution='NOT RUN',no_candidate_hash_substitution=True))
    links=[]
    for p in [report,ROOT/'docs/acceptance/INDEX.md']:
        for _,_,url in archive.link_spans(p.read_text('utf-8')):
            resolved=archive.resolve_link(url,p,ROOT)
            if resolved:
                exists=resolved[0].exists();links.append(dict(source=p.relative_to(ROOT).as_posix(),url=url,exists=exists))
                if not exists:errors.append('Broken local link: '+url)
    for r in files:
        if sha(ROOT/r['path'])!=(r.get('sha256') or r['after_sha256']):errors.append('Delivery hash mismatch: '+r['path'])
    old=set(b['git']['status']);new={r[3:] for r in state()['status'] if r.startswith('?? ') and r not in old};allowed={r['path'] for r in files if r['change']=='added'}|set(aggregates)
    unexpected=sorted(new-allowed)
    if unexpected:errors.append(dict(unexpected_new_files=unexpected))
    dump('validation.json',dict(status='PASS' if not errors else 'FAIL',errors=errors,local_links_checked=len(links),links=links,
        manifest_hashes_verified=True,unexpected_new_files=unexpected,build_acceptance='BLOCKED',
        full_dynamic_inventory='NOT RUN',pytest='NOT RUN',scope='Document delivery and original-state checks only; no build/native acceptance'))
    print(json.dumps(dict(status='PASS' if not errors else 'FAIL',errors=errors,original_files=len(b['files']),databases=len(db),snapshot_files=len(snapshot_paths),modified_documents=len(changed),links=len(links),git_untracked=g['untracked'],build='NOT RUN')),flush=True)
    if errors:raise SystemExit(1)
if __name__=='__main__':main()
