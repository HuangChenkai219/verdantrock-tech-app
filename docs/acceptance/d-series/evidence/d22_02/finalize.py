"""Verify protected originals and final recovery evidence, without starting anything."""
import ast,ctypes,hashlib,importlib.util,json,os,xml.etree.ElementTree as ET
from datetime import datetime,timezone
from pathlib import Path
from audit import ROOT,OUT,TARGET,SHARED,dump,sha,state,protection,git as git_read

def main():
    b=json.loads((OUT/'baseline.json').read_text('utf-8'));errors=[];changed=[]
    for rel,before in b['files'].items():
        p=ROOT/rel;after=sha(p) if p.is_file() else None
        if before!=after:
            changed.append(dict(path=rel,before_sha256=before,after_sha256=after))
            if rel not in SHARED:errors.append('Existing file drift: '+rel)
    db=[]
    for row in b['databases']:
        p=ROOT/row['path'];after=sha(p) if p.is_file() else None
        db.append(dict(path=row['path'],sha256=after,unchanged=after==row['sha256']))
        if after!=row['sha256']:errors.append('Database drift: '+row['path'])
    pr=protection()
    if pr['errors']:errors.extend(pr['errors'])
    if pr['groups']!=b['protection']['groups']:errors.append('Historical protection group changed')
    host=ROOT/'data/test_tmp/d1_3_d5cf0d0c-4bb4-455c-86b0-9f0fb1542bc1/owner-host.json'
    if sha(host)!=b['owner_host_sha256']:errors.append('Original host envelope changed')
    identity=json.loads((OUT/'identity-protection-before.json').read_text('utf-8'))
    p=ROOT/'src/verdantrock_leads/management/owner_runtime.py';tree=ast.parse(p.read_text('utf-8'))
    fn=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='current_windows_sid_sha256')
    scope=dict(os=os,ctypes=ctypes,hashlib=hashlib);exec(compile(ast.Module(body=[fn],type_ignores=[]),str(p),'exec'),scope)
    sid_same=hashlib.sha256(scope['current_windows_sid_sha256']().encode('ascii')).hexdigest()==identity['sid_fingerprint_double_sha256']
    if not sid_same:errors.append('Current-user identity fingerprint changed')
    g=state()
    for key in ['branch','head','staged','index_sha256']:
        if g[key]!=b['git'][key]:errors.append('Git '+key+' changed')
    refs_unchanged=git_read('for-each-ref','--format=%(refname) %(objectname)')==(OUT/'git-refs.txt').read_text('utf-8')
    if not refs_unchanged:errors.append('Local Git refs changed during search')
    # Freeze all readable physical candidates' bytes/mtime metadata after search.
    candidate_drift=[]
    candidates=json.loads((OUT/'filesystem-candidates-02.json').read_text('utf-8'))
    for r in candidates:
        try:
            s=Path(r['path']).stat(follow_symlinks=False)
            if (s.st_size,s.st_mtime_ns,[s.st_dev,s.st_ino])!=(r['bytes'],r['mtime_ns'],r['physical_id']):candidate_drift.append(r['path'])
        except OSError:candidate_drift.append(r['path'])
    if candidate_drift:errors.append(dict(candidate_metadata_drift=candidate_drift))
    archives=json.loads((OUT/'archive-inventory-02.json').read_text('utf-8'))['archives'];archive_drift=[]
    for r in archives:
        try:
            s=Path(r['path']).stat(follow_symlinks=False)
            if (s.st_size,s.st_mtime_ns,[s.st_dev,s.st_ino])!=(r['bytes'],r['mtime_ns'],r['physical_id']):archive_drift.append(r['path'])
        except OSError:archive_drift.append(r['path'])
    if archive_drift:errors.append(dict(archive_metadata_drift=archive_drift))
    fs=json.loads((OUT/'filesystem-search-02.json').read_text('utf-8'));git=json.loads((OUT/'git-search.json').read_text('utf-8'));ar=json.loads((OUT/'archive-effective-results-03.json').read_text('utf-8'))
    if fs['matching_files'] or git['matches'] or ar['matches']:errors.append('Unexpected match: report must be reviewed before finalizing')
    if len(candidates)!=845 or fs['real_changes'] or fs['full_hash_agreement_count']!=845:errors.append('Candidate recheck incomplete')
    if len(archives)!=349:errors.append('Archive inventory changed')
    if any(row['exit_code'] for row in git['git_commands']):errors.append('Git search command failed')
    f=json.loads((ROOT/'docs/coverage/features.json').read_text('utf-8'));before=json.loads((OUT/'business-features-before.json').read_text('utf-8'))
    if any(f[k]!=v for k,v in before.items()):errors.append('Business feature/control/API/CLI/source mapping changed')
    cat=json.loads((ROOT/'docs/acceptance/catalog.json').read_text('utf-8'));task=next(t for t in cat['tasks'] if t['task_id']=='D22-02');report=ROOT/task['reports'][0]['path']
    if sha(report)!=task['reports'][0]['archive_sha256'] or f['requirements'][report.relative_to(ROOT).as_posix()]['signature']!=sha(report):errors.append('Report/source registration hash mismatch')
    spec=importlib.util.spec_from_file_location('original_archive',ROOT/'tools/doc_archive/archive.py');m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
    if (ROOT/'docs/acceptance/INDEX.md').read_text('utf-8')!=m.render_index(cat,ROOT):errors.append('Original index renderer mismatch')
    gate=json.loads((ROOT/'docs/coverage/check-result.json').read_text('utf-8'))
    if not gate['bookkeeping_passed']:errors.append('Coverage bookkeeping gate failed')
    cases={};runs=[]
    for filename in ['coverage-render-01.xml','coverage-check-01.xml']:
        nodes=list(ET.parse(OUT/filename).iter('testcase'));ids=[]
        for node in nodes:
            key=node.get('classname','')+'::'+node.get('name','');ids.append(key)
            if any(node.find(t) is not None for t in ['failure','error','skipped']):errors.append('Gate not PASS: '+key)
            cases[key]='PASS'
        runs.append(dict(file=filename,executions=len(nodes),unique_ids=ids))
    dump('test-deduplication.json',dict(runs=runs,unique_document_gate_tests=len(cases),cases=cases,
        search_ids=['T01','T02','T03','T04'],recovery_acceptance='BLOCKED',independent_match_verification='NOT RUN: no matching candidate',
        note='No historical tests counted; repeated gate nodes not counted twice; doc checks are not recovery success'))
    integrity=dict(utc=datetime.now(timezone.utc).isoformat(),status='PASS' if not errors else 'FAIL',errors=errors,
        existing_files_checked=len(b['files']),existing_changes=changed,databases_checked=len(db),databases=db,
        protection_group_counts={k:len(v) for k,v in pr['groups'].items()},protection_groups_unchanged=pr['groups']==b['protection']['groups'],
        owner_host_sha256=sha(host),owner_host_unchanged=sha(host)==b['owner_host_sha256'],sid_fingerprint_unchanged=sid_same,
        dpapi='No decrypt/protect/key regeneration in D22-02; original encrypted envelope unchanged; no credential verification',
        candidate_metadata_drift=candidate_drift,archive_metadata_drift=archive_drift,
        business_feature_objects_unchanged=all(f[k]==v for k,v in before.items()),git_before=b['git'],git_after=g,git_refs_unchanged=refs_unchanged,
        no_candidate_execution_copy_or_deployment=True,no_service_launch=True,no_network=True,no_git_staging_commit_push=True,
        command='./.venv/Scripts/python.exe -B docs/acceptance/d-series/evidence/d22_02/finalize.py')
    dump('final-integrity.json',integrity)
    aggregates={'delivery-manifest.json','evidence-index.json','validation.json'}
    files=[]
    for p in [report,*sorted(OUT.rglob('*'))]:
        if p.is_file() and p.name not in aggregates:
            files.append(dict(path=p.relative_to(ROOT).as_posix(),bytes=p.stat().st_size,sha256=sha(p),change='added',purpose='formal recovery acceptance' if p==report else 'D22-02 independent read-only recovery evidence/helper'))
    files.extend(dict(**r,change='modified',purpose='reviewed documentary source/original generated directory') for r in changed)
    manifest=dict(files=files,added_hashed_count=sum(r['change']=='added' for r in files),modified_count=len(changed),
        aggregate_files=[(OUT/n).relative_to(ROOT).as_posix() for n in sorted(aggregates)],
        excluded_self_hashes=sorted(aggregates),moved=[],deleted=[],recovered_or_deployed_executables=[])
    dump('delivery-manifest.json',manifest)
    dump('evidence-index.json',dict(task='D22-02',target_sha256=TARGET,report=report.relative_to(ROOT).as_posix(),
        authoritative_results=['filesystem-candidates-02.json','filesystem-search-02.json','git-search.json','archive-search-02.json','archive-supplement.json','archive-effective-results-03.json'],
        first_attempts_retained=['filesystem-search.json','filesystem-candidates.jsonl','archive-search.json','search_files-first-attempt.py','search_archives-first-attempt.py'],
        files=files,aggregate_files=manifest['aggregate_files'],status='BLOCKED',matches=0))
    links=[]
    for p in [report,ROOT/'docs/acceptance/INDEX.md']:
        for _,_,url in m.link_spans(p.read_text('utf-8')):
            resolved=m.resolve_link(url,p,ROOT)
            if resolved:
                exists=resolved[0].exists();links.append(dict(source=p.relative_to(ROOT).as_posix(),url=url,exists=exists))
                if not exists:errors.append('Broken local link: '+url)
    for r in files:
        if sha(ROOT/r['path'])!=(r.get('sha256') or r['after_sha256']):errors.append('Manifest hash mismatch: '+r['path'])
    old=set(b['git']['status']);new={r[3:] for r in state()['status'] if r.startswith('?? ') and r not in old}
    allowed={r['path'] for r in files if r['change']=='added'}|set(manifest['aggregate_files'])
    unexpected=sorted(new-allowed)
    if unexpected:errors.append(dict(unexpected_new_files=unexpected))
    dump('validation.json',dict(status='PASS' if not errors else 'FAIL',errors=errors,links=links,local_links_checked=len(links),
        manifest_hashes_verified=True,unexpected_new_files=unexpected,unique_document_gate_tests=len(cases),
        recovery_acceptance='BLOCKED',scope='Delivery, link and protection verification; not EXE recovery or startup success'))
    print(json.dumps(dict(status='PASS' if not errors else 'FAIL',errors=errors,existing_files=len(b['files']),databases=len(db),links=len(links),modified=len(changed),unique_document_tests=len(cases),git_tracked=g['tracked'],git_untracked=g['untracked'])),flush=True)
    if errors:raise SystemExit(1)
if __name__=='__main__':main()
