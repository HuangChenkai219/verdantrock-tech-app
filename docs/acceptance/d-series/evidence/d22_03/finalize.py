"""D22-03 document/asset verification; never applies the proposed security plan."""
import ast,ctypes,hashlib,importlib.util,json,os,xml.etree.ElementTree as ET
from datetime import datetime,timezone
from pathlib import Path
from audit import ROOT,OUT,sha,dump,state,protection,SHARED

def main():
    b=json.loads((OUT/'baseline.json').read_text('utf-8'));errors=[];changed=[]
    for rel,before in b['files'].items():
        p=ROOT/rel;after=sha(p) if p.is_file() else None
        if before!=after:
            changed.append(dict(path=rel,before_sha256=before,after_sha256=after))
            if rel not in SHARED:errors.append('Existing asset drift: '+rel)
    db=[]
    for row in b['databases']:
        p=ROOT/row['path'];after=sha(p) if p.is_file() else None;db.append(dict(path=row['path'],sha256=after,unchanged=after==row['sha256']))
        if after!=row['sha256']:errors.append('Database drift: '+row['path'])
    pr=protection()
    if pr['errors']:errors.extend(pr['errors'])
    if pr['groups']!=b['protection']['groups']:errors.append('Protection group records differ')
    before_identity=json.loads((OUT/'identity-before.json').read_text('utf-8'))
    host=ROOT/'data/test_tmp/d1_3_d5cf0d0c-4bb4-455c-86b0-9f0fb1542bc1/owner-host.json'
    if sha(host)!=b['owner_host_sha256']:errors.append('Host envelope changed')
    source=ROOT/'src/verdantrock_leads/management/owner_runtime.py';tree=ast.parse(source.read_text('utf-8'))
    fn=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='current_windows_sid_sha256')
    scope=dict(os=os,ctypes=ctypes,hashlib=hashlib);exec(compile(ast.Module(body=[fn],type_ignores=[]),str(source),'exec'),scope)
    sid_same=hashlib.sha256(scope['current_windows_sid_sha256']().encode()).hexdigest()==before_identity['sid_fingerprint_double_sha256']
    if not sid_same:errors.append('TokenUser identity fingerprint changed')
    spec=importlib.util.spec_from_file_location('original_windows_query',OUT.parent/'d22_01/inspect_windows.py');wm=importlib.util.module_from_spec(spec);spec.loader.exec_module(wm)
    labels=[]
    for prior in json.loads((OUT/'security-descriptors-before.json').read_text('utf-8')):
        now=wm.descriptor(Path(prior['path']));labels.append(dict(path=prior['path'],unchanged=now==prior))
        if now!=prior:errors.append('Descriptor/path state changed: '+prior['path'])
    for r in json.loads((OUT/'security-change-proposal.json').read_text('utf-8'))['existing_data_targets']:
        if wm.descriptor(Path(r['path']))!=r['original']:errors.append('Proposed target descriptor changed: '+r['path'])
        if r['approved'] or r['executed']:errors.append('Unexpected implementation approval flag')
    candidate=json.loads((OUT/'candidate-decision.json').read_text('utf-8'))
    if sha(Path(candidate['existing_path']))!=candidate['existing_sha256']:errors.append('Known Debug comparison artifact drift')
    approval=json.loads((OUT/'approval-bundle.json').read_text('utf-8'))
    if approval['target_sha256'] is not None or approval['implementation_approved'] or approval['rebind_executed'] or approval['new_runtime_deployed']:errors.append('Planning/execution boundary changed')
    if Path('D:/Thoma/VerdantRock-D22-Trusted').exists():errors.append('New trusted runtime unexpectedly created')
    g=state()
    for key in ['branch','head','staged','index_sha256']:
        if g[key]!=b['git'][key]:errors.append('Git '+key+' changed')
    f=json.loads((ROOT/'docs/coverage/features.json').read_text('utf-8'));before=json.loads((OUT/'business-features-before.json').read_text('utf-8'))
    if any(f[k]!=v for k,v in before.items()):errors.append('Business feature/control/API/CLI/source objects changed')
    docs=[ROOT/'docs/acceptance/d-series'/name for name in ['D22-03_ACCEPTANCE_REPORT.md','D22-03_EXACT_REBIND_PLAN.md','D22-03_TRUSTED_RUNTIME_PLAN.md','D22-03_STARTUP_WRITE_SCOPE.md']]
    c=json.loads((ROOT/'docs/acceptance/catalog.json').read_text('utf-8'));task=next(t for t in c['tasks'] if t['task_id']=='D22-03')
    if sha(docs[0])!=task['reports'][0]['archive_sha256']:errors.append('Acceptance report catalog hash mismatch')
    for p in docs:
        if f['requirements'][p.relative_to(ROOT).as_posix()]['signature']!=sha(p):errors.append('Requirement mapping drift: '+p.name)
    spec=importlib.util.spec_from_file_location('original_archive',ROOT/'tools/doc_archive/archive.py');m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
    if (ROOT/'docs/acceptance/INDEX.md').read_text('utf-8')!=m.render_index(c,ROOT):errors.append('Index original-renderer mismatch')
    gate=json.loads((ROOT/'docs/coverage/check-result.json').read_text('utf-8'))
    if not gate['bookkeeping_passed']:errors.append('Coverage gate failed')
    cases={};runs=[]
    for filename in ['coverage-render-01.xml','coverage-check-01.xml']:
        nodes=list(ET.parse(OUT/filename).iter('testcase'));ids=[]
        for n in nodes:
            key=n.get('classname','')+'::'+n.get('name','');ids.append(key)
            if any(n.find(t) is not None for t in ['failure','error','skipped']):errors.append('Document gate case not PASS: '+key)
            cases[key]='PASS'
        runs.append(dict(file=filename,executions=len(nodes),ids=ids))
    dump('test-deduplication.json',dict(runs=runs,unique_document_checks=len(cases),cases=cases,
        native_build='NOT RUN',rebind='NOT RUN',new_acl_mic='NOT RUN',startup_sql='NOT RUN',gui='NOT RUN',
        note='Document bookkeeping tests do not prove runtime/security implementation; historical tests not counted'))
    integrity=dict(utc=datetime.now(timezone.utc).isoformat(),status='PASS' if not errors else 'FAIL',errors=errors,
        existing_files_checked=len(b['files']),existing_changes=changed,databases_checked=len(db),databases=db,
        protected_group_counts={k:len(v) for k,v in pr['groups'].items()},protected_groups_unchanged=pr['groups']==b['protection']['groups'],
        owner_host_sha256=sha(host),owner_host_unchanged=sha(host)==b['owner_host_sha256'],sid_fingerprint_unchanged=sid_same,
        original_security_descriptors=labels,git_before=b['git'],git_after=g,
        existing_business_objects_unchanged=all(f[k]==v for k,v in before.items()),
        exact_final_exe_status='BLOCKED - final Release SHA not generated',runtime_deployed=False,rebind_executed=False,new_security_state=False,
        no_original_database_writes=True,no_production_source_or_dependency_changes=True,
        command='./.venv/Scripts/python.exe -B docs/acceptance/d-series/evidence/d22_03/finalize.py')
    dump('final-integrity.json',integrity)
    aggregates={'delivery-manifest.json','evidence-index.json','validation.json'};files=[]
    for p in [*docs,*sorted(OUT.rglob('*'))]:
        if p.is_file() and p.name not in aggregates:files.append(dict(path=p.relative_to(ROOT).as_posix(),sha256=sha(p),bytes=p.stat().st_size,change='added',purpose='D22-03 planning/report/evidence only'))
    files.extend(dict(**r,change='modified',purpose='reviewed document source/original generated directory') for r in changed)
    dump('delivery-manifest.json',dict(files=files,added_hashed_count=sum(r['change']=='added' for r in files),modified_count=len(changed),
        aggregate_files=[(OUT/n).relative_to(ROOT).as_posix() for n in sorted(aggregates)],self_hash_exclusions=sorted(aggregates),moved=[],deleted=[],deployed=[]))
    dump('evidence-index.json',dict(task='D22-03',acceptance='CONDITIONAL - planning only',implementation='BLOCKED',files=files,
        plans=[p.relative_to(ROOT).as_posix() for p in docs],key_inputs=['candidate-decision.json','approval-bundle.json','security-change-proposal.json','sqlite-sidecar-proposal.json','source-evidence.json','current-d22-readonly.json'],
        aggregate_files=sorted(aggregates)))
    links=[]
    for p in [*docs,ROOT/'docs/acceptance/INDEX.md']:
        for _,_,url in m.link_spans(p.read_text('utf-8')):
            resolved=m.resolve_link(url,p,ROOT)
            if resolved:
                exists=resolved[0].exists();links.append(dict(source=p.relative_to(ROOT).as_posix(),url=url,exists=exists))
                if not exists:errors.append('Broken local link: '+url)
    for r in files:
        if sha(ROOT/r['path'])!=(r.get('sha256') or r['after_sha256']):errors.append('Manifest hash mismatch: '+r['path'])
    old=set(b['git']['status']);new={r[3:] for r in state()['status'] if r.startswith('?? ') and r not in old}
    allowed={r['path'] for r in files if r['change']=='added'}|{(OUT/n).relative_to(ROOT).as_posix() for n in aggregates}
    unexpected=sorted(new-allowed)
    if unexpected:errors.append(dict(unexpected_new_files=unexpected))
    dump('validation.json',dict(status='PASS' if not errors else 'FAIL',errors=errors,links=links,local_links_checked=len(links),
        manifest_hashes_verified=True,unexpected_new_files=unexpected,unique_document_gate_tests=len(cases),
        stage_acceptance='CONDITIONAL',implementation='BLOCKED',no_implemented_runtime_or_rebind_claim=True))
    print(json.dumps(dict(status='PASS' if not errors else 'FAIL',errors=errors,existing_files=len(b['files']),databases=len(db),modified=len(changed),links=len(links),unique_document_tests=len(cases),git_tracked=g['tracked'],git_untracked=g['untracked'])),flush=True)
    if errors:raise SystemExit(1)
if __name__=='__main__':main()
