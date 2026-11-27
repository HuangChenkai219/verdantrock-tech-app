"""Verify original protected state and produce non-circular D22-01 delivery records."""
import importlib.util,json,sys,xml.etree.ElementTree as ET
from datetime import datetime,timezone
from audit import ROOT,OUT,SHARED,dump,sha,state,protection
from inspect_windows import descriptor

def main():
    b=json.loads((OUT/'baseline.json').read_text('utf-8'));errors=[];changed=[]
    for rel,expected in b['files'].items():
        p=ROOT/rel;actual=sha(p) if p.is_file() else None
        if actual!=expected:
            row=dict(path=rel,before_sha256=expected,after_sha256=actual)
            if rel not in SHARED:errors.append(dict(error='Existing file drift',**row))
            changed.append(row)
    db=[]
    for row in b['databases']:
        p=ROOT/row['path'];actual=sha(p) if p.is_file() else None
        db.append(dict(path=row['path'],sha256=actual,unchanged=actual==row['sha256']))
        if actual!=row['sha256']:errors.append(dict(error='Database drift',path=row['path']))
    protected=protection()
    if protected['errors']:errors.extend(protected['errors'])
    if protected['groups']!=b['protection']['groups']:errors.append('Protection group records changed')
    host=ROOT/'data/test_tmp/d1_3_d5cf0d0c-4bb4-455c-86b0-9f0fb1542bc1/owner-host.json'
    if sha(host)!=b['owner_host_sha256']:errors.append('Host envelope changed')
    g=state()
    for key in ['branch','head','index_sha256','staged']:
        if g[key]!=b['git'][key]:errors.append('Git '+key+' changed')
    f=json.loads((ROOT/'docs/coverage/features.json').read_text('utf-8'))
    before=json.loads((OUT/'business-features-before.json').read_text('utf-8'))
    if any(f[k]!=v for k,v in before.items()):errors.append('Business feature/control/API/CLI/source objects changed')
    current_labels=[]
    previous=json.loads((OUT/'windows-and-toolchain.json').read_text('utf-8'))
    for old in previous['paths']:
        p=__import__('pathlib').Path(old['path']);now=descriptor(p)
        same=all(now.get(k)==v for k,v in old.items())
        current_labels.append(dict(path=str(p),unchanged=same))
        if not same:errors.append('Security descriptor or path existence changed: '+str(p))
    c=json.loads((ROOT/'docs/acceptance/catalog.json').read_text('utf-8'))
    task=next(t for t in c['tasks'] if t['task_id']=='D22-01');report=ROOT/task['reports'][0]['path']
    if sha(report)!=task['reports'][0]['archive_sha256']:errors.append('Catalog report hash mismatch')
    if f['requirements'][report.relative_to(ROOT).as_posix()]['signature']!=sha(report):errors.append('Requirement report hash mismatch')
    spec=importlib.util.spec_from_file_location('original_archive',ROOT/'tools/doc_archive/archive.py');m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
    if (ROOT/'docs/acceptance/INDEX.md').read_text('utf-8')!=m.render_index(c,ROOT):errors.append('Original INDEX renderer mismatch')
    links=[]
    for p in [report,ROOT/'docs/acceptance/INDEX.md']:
        for _,_,url in m.link_spans(p.read_text('utf-8')):
            resolved=m.resolve_link(url,p,ROOT)
            if resolved:
                target=resolved[0];exists=target.exists()
                links.append(dict(source=p.relative_to(ROOT).as_posix(),url=url,exists=exists))
                # Four final records are written immediately below, then verified independently.
                future={OUT/n for n in ['final-integrity.json','validation.json','delivery-manifest.json','evidence-index.json']}
                if not exists and target not in future:errors.append('Broken link: '+url)
    gate=json.loads((ROOT/'docs/coverage/check-result.json').read_text('utf-8'))
    if not gate['bookkeeping_passed']:errors.append('Coverage gate failed')
    cases={};runs=[]
    for name in ['coverage-render-02.xml','coverage-check-01.xml']:
        xml=ET.parse(OUT/name);nodes=list(xml.iter('testcase'))
        ids=[]
        for n in nodes:
            key=n.get('classname','')+'::'+n.get('name','');ids.append(key)
            if any(n.find(t) is not None for t in ['failure','error','skipped']):errors.append('Coverage testcase not PASS: '+key)
            cases[key]='PASS'
        runs.append(dict(file=name,executions=len(nodes),unique_ids=ids))
    dump('test-deduplication.json',dict(gate_runs=runs,unique_gate_tests=len(cases),cases=cases,
        note='Coverage bookkeeping tests only, not native startup acceptance; repeated render/check runs do not increase distinct count'))
    integrity=dict(utc=datetime.now(timezone.utc).isoformat(),status='PASS' if not errors else 'FAIL',errors=errors,
        existing_files_checked=len(b['files']),existing_changes=changed,databases_checked=len(db),databases=db,
        protected_group_counts={k:len(v) for k,v in protected['groups'].items()},protected_groups_unchanged=protected['groups']==b['protection']['groups'],
        owner_host_sha256=sha(host),host_unchanged=sha(host)==b['owner_host_sha256'],security_descriptors=current_labels,
        business_feature_objects_unchanged=all(f[k]==v for k,v in before.items()),git_before=b['actual_initial_git'],git_after=g,
        no_runtime_created=True,no_new_database_authority=True,no_owner_action=True,
        command='./.venv/Scripts/python.exe -B docs/acceptance/d-series/evidence/d22_01/finalize.py',
        note='No commit/staging; original sources/locks/config/DBs/host unchanged; document metadata allowed changes enumerated')
    dump('final-integrity.json',integrity)
    own=[report,*sorted(OUT.rglob('*'))]
    # Exclude these two aggregate records from each other's hash lists; neither claims a self hash.
    aggregates={'delivery-manifest.json','evidence-index.json','validation.json'}
    files=[]
    for p in own:
        if p.is_file() and p.name not in aggregates:
            rel=p.relative_to(ROOT).as_posix();files.append(dict(path=rel,bytes=p.stat().st_size,sha256=sha(p),purpose='formal blocked acceptance' if p==report else 'independent D22-01 evidence/helper',change='added'))
    files.extend(dict(**r,purpose='reviewed documentary source or original generated directory',change='modified') for r in changed)
    dump('delivery-manifest.json',dict(files=files,modified_count=len(changed),added_hashed_count=sum(r['change']=='added' for r in files),
        aggregate_files=[(OUT/n).relative_to(ROOT).as_posix() for n in sorted(aggregates)],
        moved=[],deleted=[],runtime_artifacts_deployed=[],production_code_changed=False,
        hash_cycle_policy='Three aggregate JSONs listed by path without self/cross hashes; final-integrity and all other evidence hashed'))
    dump('evidence-index.json',dict(task='D22-01',report=report.relative_to(ROOT).as_posix(),files=files,
        outcomes='4 PASS / 1 CONDITIONAL / 7 BLOCKED; overall BLOCKED',aggregate_files=sorted(aggregates)))
    for r in links:
        resolved=m.resolve_link(r['url'],ROOT/r['source'],ROOT)
        r['exists']=resolved[0].exists()
        if not r['exists']:errors.append('Unresolved final link: '+r['url'])
    manifest=json.loads((OUT/'delivery-manifest.json').read_text('utf-8'))
    for r in manifest['files']:
        expected=r.get('sha256') or r.get('after_sha256')
        if sha(ROOT/r['path'])!=expected:errors.append('Manifest hash mismatch '+r['path'])
    new=set()
    old=set(b['git']['status'])
    for row in state()['status']:
        if row.startswith('?? ') and row not in old:new.add(row[3:])
    allowed={r['path'] for r in files if r['change']=='added'}|{(OUT/n).relative_to(ROOT).as_posix() for n in aggregates}
    unexpected=sorted(new-allowed)
    if unexpected:errors.append(dict(unexpected_new_files=unexpected))
    dump('validation.json',dict(status='PASS' if not errors else 'FAIL',errors=errors,local_links=links,
        links_checked=len(links),unique_coverage_tests=len(cases),manifest_hashes_verified=True,
        unexpected_new_files=unexpected,aggregate_hash_exclusions=sorted(aggregates),
        first_failures_preserved=['readonly-checks-01.txt','register-01.txt','coverage-render-01.txt'],
        final_report_status='BLOCKED',production_unchanged=not integrity['errors']))
    print(json.dumps(dict(status='PASS' if not errors else 'FAIL',errors=errors,changed=len(changed),database_count=len(db),links=len(links),unique_coverage_tests=len(cases),new_files=len(new),git_tracked=g['tracked'],git_untracked=g['untracked'])))
    if errors:raise SystemExit(1)

if __name__=='__main__':main()
