"""Register and verify LRI-02 documentary delivery, with immutable production baseline."""
import csv, json, re, sys
from datetime import datetime, timezone
from urllib.parse import unquote
from audit import ROOT, OUT, SHARED, dump, sha, state, protection

DOC='docs/acceptance/lead-collection/'
REPORTS=['LRI-02_ACCEPTANCE_REPORT.md','LRI-02_OWNER_AUTHORIZATION_REPORT.md']
PRIMARY=['LRI-02_ACCEPTANCE_REPORT.md','LRI-02_OWNER_AUTHORIZATION_REPORT.md','LRI-02_SOURCE_SELECTION_MATRIX.csv','LRI-02_TARGET_DATABASE_MATRIX.csv','LRI-02_AUTHORIZATION_SCOPE.json']
IDS=['SOURCE-ACRA','ACRA-FILTERED','SOURCE-ACRA-CSV','SOURCE-ACRA-RECEPTION','GOVERNANCE-SINGLE-OWNER','WORKER-RUNTIME','WORKER-AUTHORITY','WORKER-BUDGET','WORKER-RETAINED-INGRESS']
def load(p):return json.loads(p.read_text('utf-8-sig'))
def write_if_changed(path,value):
    content=json.dumps(value,ensure_ascii=False,indent=2)+'\n'
    if path.read_text('utf-8')!=content:path.write_text(content,encoding='utf-8')

def register():
    cpath=ROOT/'docs/acceptance/catalog.json';catalog=load(cpath)
    entry=dict(task_id='LRI-02',category='lead-collection',reports=[dict(path=DOC+name,status='BLOCKED - preparation scope selected; current real Owner and signed source/target execution approval absent',archive_sha256=sha(ROOT/DOC/name)) for name in REPORTS],
        archive_status='Single original; preparation only; no network, seal, ingestion or production approval')
    found=[i for i,r in enumerate(catalog['tasks']) if r['task_id']=='LRI-02']
    if len(found)>1:raise ValueError('Duplicate task')
    if found:catalog['tasks'][found[0]]=entry
    else:catalog['tasks'].append(entry)
    write_if_changed(cpath,catalog)
    path=ROOT/'docs/coverage/features.json';features=load(path)
    if features['features']!=load(OUT/'business-features-before.json'):raise ValueError('Business feature states changed')
    if not set(IDS)<={r['id'] for r in features['features']}:raise ValueError('Unknown feature ID')
    for name in REPORTS:
        features['requirements'][DOC+name]=dict(signature=sha(ROOT/DOC/name),features=IDS,note='LRI-02 documentary preparation and isolated contracts only; real Owner/source approval BLOCKED; original business/native/authorization states unchanged')
    features['requirements']['docs/acceptance/INDEX.md']['signature']=sha(ROOT/'docs/acceptance/INDEX.md')
    write_if_changed(path,features)
    dump('reviewed-registration.json',dict(task='LRI-02',feature_ids=IDS,requirements=[DOC+x for x in REPORTS],business_feature_objects_unchanged=True,
        scope='Exact new documents and original INDEX signature only; no source/API/UI/authorization signature acceptance or state promotion'))
    print(json.dumps(dict(registered=True,reports=len(REPORTS))))

def integrity():
    baseline=load(OUT/'baseline.json');changes=[];errors=[]
    for rel,before in baseline['files'].items():
        p=ROOT/rel;after=sha(p) if p.is_file() else None
        if after!=before:
            changes.append(dict(path=rel,before=before,after=after))
            if rel not in SHARED:errors.append(dict(unexpected_change=rel))
    protected=protection();errors+=protected['errors'];dbs=[]
    for r in load(OUT/'database-audit.json')['databases']:
        path=ROOT/r['path'];after=sha(path);wal=path.with_name(path.name+'-wal');shm=path.with_name(path.name+'-shm')
        record=dict(path=r['path'],before=r['sha256_before'],after=after,unchanged=after==r['sha256_before'],wal_bytes=wal.stat().st_size if wal.exists() else 0,shm_exists=shm.exists())
        dbs.append(record)
        if not record['unchanged'] or record['wal_bytes']!=r['wal_bytes'] or record['shm_exists']!=r['shm_exists_before']:errors.append(dict(database_drift=r['path']))
    s=state()
    for key in ['branch','head','staged','index_sha256']:
        if s[key]!=baseline['git'][key]:errors.append(dict(git_drift=key))
    if load(ROOT/'docs/coverage/features.json')['features']!=load(OUT/'business-features-before.json'):errors.append('feature states changed')
    dump('final-integrity.json',dict(passed=not errors,utc=datetime.now(timezone.utc).isoformat(),baseline_files=len(baseline['files']),errors=errors,changes=changes,protection=protected,databases=dbs,git=s,
        production_source_changed=False if not errors else 'See errors',owner_or_source_configuration_changed=False if not errors else 'See errors'))
    print(json.dumps(dict(passed=not errors,errors=errors,changed_existing=len(changes),database_hashes=len(dbs),git={k:s[k] for k in ['branch','head','tracked_changed','untracked','staged']})))
    if errors:raise SystemExit(1)

def manifest():
    files=[ROOT/DOC/name for name in PRIMARY]+[p for p in OUT.rglob('*') if p.is_file() and p.name not in ['delivery-manifest.json','validation.json']]
    dump('delivery-manifest.json',dict(task='LRI-02',added=[dict(path=p.relative_to(ROOT).as_posix(),bytes=p.stat().st_size,sha256=sha(p)) for p in files],
        modified=load(OUT/'final-integrity.json')['changes'],deleted=[],moved=[load(OUT/'mislocated-test-artifact.json')],excluded_to_avoid_digest_cycle=['delivery-manifest.json','validation.json'],temporary_tests='.pytest-tmp/lri-02 (original artifacts and failed attempts preserved)'))
    print(json.dumps(dict(added_excluding_manifest_validation=len(files))))

def validate():
    checks=[]
    def check(identifier,result,details=None):checks.append(dict(id=identifier,status='PASS' if result else 'FAIL',details=details))
    scope=load(ROOT/DOC/'LRI-02_AUTHORIZATION_SCOPE.json');selection=load(OUT/'owner-selection.json')
    check('scope_selection_matches_human_reply',selection['answer']=='选择该零网络隔离方案' and scope['source_selected']['projected_records']==3 and scope['target_options']['A']['selected'] is True)
    check('no_manufactured_owner_or_execution',scope['owner']['identity_id'] is None and scope['owner']['policy_id'] is None and scope['approval_receipt'] is None and scope['valid_from'] is None and scope['valid_until'] is None and scope['production_target_selected'] is None and not scope['executable'] and not scope['production_authorized'] and not scope['execution_authorization'])
    check('CSV_no_network_ledger',scope['proposed_primary']['maximum_requests']==0 and scope['proposed_primary']['maximum_daily_requests']==0 and scope['proposed_primary']['usage']=='N/A')
    check('original_retention_preserved',scope['proposed_primary']['retention_until']==load(OUT/'csv-pending-verification.json')['retention_until'])
    check('selected_original_target_bindings',load(OUT/'target-identity-review.json')['selected_binding_check']=='PASS')
    with (ROOT/DOC/'LRI-02_TARGET_DATABASE_MATRIX.csv').open(encoding='utf-8-sig',newline='') as f:targets=list(csv.DictReader(f))
    dbs=load(OUT/'database-audit.json')['databases'];known={r['path']:r['sha256_before'] for r in dbs}
    check('all_database_rows_have_real_hashes',len(targets)==len(dbs) and all(known[r['relative_path']]==r['sha256'] for r in targets),dict(databases=len(dbs),rows=len(targets)))
    with (ROOT/DOC/'LRI-02_SOURCE_SELECTION_MATRIX.csv').open(encoding='utf-8-sig',newline='') as f:sources=list(csv.DictReader(f))
    check('three_ACRA_channels_distinct',len(sources)==3 and len({r['path'] for r in sources})==3)
    missing=[];checked=0
    for name in REPORTS:
        p=ROOT/DOC/name
        for target in re.findall(r'\[[^\]]*\]\(([^)]+)\)',p.read_text('utf-8')):
            value=unquote(target.split('#',1)[0].strip('<>'))
            if not value or re.match('^[a-zA-Z]+://',value):continue
            checked+=1
            if not (p.parent/value).is_file():missing.append(dict(report=name,target=target))
    check('report_links',not missing,dict(checked=checked,missing=missing))
    catalog=load(ROOT/'docs/acceptance/catalog.json');entries=[r for r in catalog['tasks'] if r['task_id']=='LRI-02']
    check('one_original_catalog_task',len(entries)==1 and len(entries[0]['reports'])==2)
    check('report_hashes_registered',len(entries)==1 and all(r['archive_sha256']==sha(ROOT/r['path']) for r in entries[0]['reports']))
    f=load(ROOT/'docs/coverage/features.json')
    check('feature_states_not_promoted',f['features']==load(OUT/'business-features-before.json'))
    check('requirement_signatures_current',all(f['requirements'][DOC+n]['signature']==sha(ROOT/DOC/n) for n in REPORTS) and f['requirements']['docs/acceptance/INDEX.md']['signature']==sha(ROOT/'docs/acceptance/INDEX.md'))
    t=load(OUT/'test-results.json')
    check('31_unique_contracts_and_no_history_recount',t['unique_count']==31 and t['counts']=={'PASS':31} and not t['historical_results_recounted'])
    check('retained_real_classification_not_synthetic',Counter(r['input_classification'] for r in t['cases'])=={'FIXTURE / SYNTHETIC':29,'RETAINED_REAL (temporary-target offline replay)':2})
    integrity_result=load(OUT/'final-integrity.json');check('production_and_history_integrity',integrity_result['passed'] and not integrity_result['errors'])
    inheritance=load(OUT/'lri01-inheritance.json');check('LRI01_source_and_results_preserved',inheritance['unchanged'] and inheritance['source_files']==48)
    check('current_owner_not_faked',load(OUT/'owner-state.json')['owner_identity_count']==0 and scope['status']=='BLOCKED')
    gates=load(OUT/'gate-results.json');check('original_document_gates',len(gates)==2 and all(r['exit_code']==0 for r in gates))
    manifest_result=load(OUT/'delivery-manifest.json');bad=[r['path'] for r in manifest_result['added'] if sha(ROOT/r['path'])!=r['sha256']]
    check('delivery_file_digests',not bad,dict(files=len(manifest_result['added']),errors=bad))
    before={r[3:] for r in load(OUT/'baseline.json')['git']['status'] if r.startswith('?? ')}
    after={r[3:] for r in state()['status'] if r.startswith('?? ')}
    listed={r['path'] for r in manifest_result['added']}|{(OUT/'delivery-manifest.json').relative_to(ROOT).as_posix(),(OUT/'validation.json').relative_to(ROOT).as_posix()}
    unlisted=sorted((after-before)-listed)
    check('all_new_untracked_files_accounted_for',not unlisted,dict(unlisted=unlisted))
    passed=all(r['status']=='PASS' for r in checks)
    dump('validation.json',dict(passed=passed,checks=checks,validation_is_not_business_authorization=True,overall_LRI02='BLOCKED',known_observation_failures='runtime-snapshot-01 failed; recheck remains BLOCKED; see first-attempts.json'))
    print(json.dumps(dict(passed=passed,checks=checks),ensure_ascii=True))
    if not passed:raise SystemExit(1)

from collections import Counter
if __name__=='__main__':{'register':register,'integrity':integrity,'manifest':manifest,'validate':validate}[sys.argv[1]]()
