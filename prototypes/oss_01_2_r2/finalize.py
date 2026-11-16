"""R2-only preservation check and delivery records; never opens a database."""
from pathlib import Path
import hashlib,json,os,subprocess,sys,xml.etree.ElementTree as ET
ROOT=Path(__file__).resolve().parents[2];OUT=ROOT/'docs/oss/evidence/oss_01_2_r2'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest() if p.is_file() else None
def read(p):return json.loads(p.read_text(encoding='utf-8'))
def put(name,value):(OUT/name).write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
def git(*args):return subprocess.check_output(['git','--no-optional-locks',*args],cwd=ROOT,env=dict(os.environ,GIT_OPTIONAL_LOCKS='0')).decode('utf-8')

def main():
    b=read(OUT/'baseline.json');changed=[p for p,h in b['files'].items() if sha(ROOT/p)!=h]
    allowed={'docs/acceptance/catalog.json','docs/acceptance/INDEX.md','docs/coverage/features.json',
      'docs/coverage/CONTROL_MATRIX.csv','docs/coverage/FEATURE_MATRIX.csv','docs/coverage/SOURCE_MAP.json','docs/coverage/check-result.json','docs/coverage/inventory.json'}
    allowed|={'docs/acceptance/platform/generated/'+n for n in ['API_MAP.md','BACKEND_UI_GAPS.md','CLI_MAP.md','FEATURE_MATRIX.md','PRIORITIES.md','REQUIREMENTS_INDEX.md','REQUIREMENT_GAPS.md','UI_UNWIRED.md']}
    unexpected=[p for p in changed if p not in allowed]
    sys.path.insert(0,str(ROOT/'tools/doc_archive'));import relocate,archive,task_documents
    groups={}
    for name,items in b['protected_groups'].items():
        errors=[]
        for absolute,row in items.items():
            try:actual=hashlib.sha256(relocate.protected_bytes(Path(absolute))).hexdigest()
            except Exception as e:errors.append({'path':absolute,'error':type(e).__name__});continue
            if actual!=row['historical_sha256']:errors.append({'path':absolute,'error':'hash mismatch'})
        groups[name]={'count':len(items),'errors':errors,'method':'Existing approved document original-byte proof; actual physical file for all non-MD business/DB paths'}
    template=read(ROOT/'desktop/evidence/source-integrity.json')
    groups['workbuddy74']={'count':len(template['files']),'errors':[p for p,h in template['files'].items() if sha(Path(template['source'])/p)!=h]}
    groups['screenshots26']={'count':len(template['screenshots']),'errors':[p for p,h in template['screenshots'].items() if sha(ROOT/'data/diagnostics/workbuddy_template_audit/screenshots'/p)!=h]}
    pyarrow_errors=[p for p,h in b['production_pyarrow_files'].items() if sha(Path(sys.prefix)/p)!=h]
    source=read(OUT/'sample-provenance.json');sample_same=sha(Path(source['original']))==sha(Path(source['copy']))==source['sha256']
    issues=read(ROOT/'docs/d6/issues.json');disabled=read(ROOT/'config/source_admission.disabled.json')
    assert len(issues['issues'])==89 and len(disabled['candidates'])==23
    assert sha(ROOT/'docs/d6/issues.json')==b['files']['docs/d6/issues.json']
    assert sha(ROOT/'config/source_admission.disabled.json')==b['files']['config/source_admission.disabled.json']
    assert disabled['runtime_enabled'] is False and all(x['enabled'] is False and x['max_requests']==x['max_cost_microusd']==0 for x in disabled['candidates'])
    old_states=read(ROOT/'docs/acceptance/platform/evidence/doc_archive_01/feature-state-before.json')
    catalog=read(ROOT/'docs/coverage/features.json');states=[{k:f[k] for k in old_states[0]} for f in catalog['features']]
    assert states==old_states
    location=archive.check_report_locations(ROOT)
    retained=read(ROOT/'docs/acceptance/platform/evidence/doc_archive_01/task-documents-plan.json')['retained_non_reports']
    outside=task_documents.scope_violations(ROOT,[r['path'] for r in retained])
    branch=git('branch','--show-current').strip();head=git('rev-parse','HEAD').strip();staged=git('diff','--cached','--name-status');index=sha(ROOT/'.git/index')
    failures=unexpected+[str(g['errors']) for g in groups.values() if g['errors']]+pyarrow_errors+outside
    if not sample_same:failures.append('Reused R1 sample changed')
    if not location['passed']:failures.append('Misplaced acceptance MD')
    if branch!=b['branch'] or head!=b['head'] or staged!=b['staged'] or index!=b['index_sha256']:failures.append('Git baseline changed')
    result={'status':'FAIL' if failures else 'PASS','existing_files_frozen':len(b['files']),'changed_existing':changed,'allowed_document_only_changes':sorted(allowed),'unexpected_changes':unexpected,'protected_groups':groups,'production_pyarrow_file_count':len(b['production_pyarrow_files']),'production_pyarrow_errors':pyarrow_errors,'root_pyproject_sha_unchanged':sha(ROOT/'pyproject.toml')==b['files']['pyproject.toml'],'historical_issue_count':89,'issue_file_sha_unchanged':True,'disabled_sources':23,'source_config_sha_unchanged':True,'feature_capability_states_unchanged':True,'R1_original_sample_unchanged':sample_same,'task_MD_outside_acceptance':outside,'report_location_check':location,'original_databases_opened':False,'business_code_changed':False,'failures':failures}
    put('integrity.json',result)
    paths=set(git('ls-files','-z').split('\0'))|set(git('ls-files','--others','--exclude-standard','-z').split('\0'))
    existing={p for p in paths if p and (ROOT/p).is_file()}
    added=sorted(existing-set(b['files']))
    put('final-workspace.json',{'before':{k:v for k,v in b.items() if k in ['branch','head','git_status_verbatim','git_status_counts','staged','index_sha256']},'after':{'branch':branch,'head':head,'git_status_verbatim':git('status','--porcelain=v1','--untracked-files=all'),'staged':staged,'index_sha256':index},'existing_changes':changed,'new_project_files':added,'deleted_existing_files':[p for p in b['files'] if not (ROOT/p).exists()],'git_write_commands_executed':False,'notes':'Preexisting doc migration deletions and untracked OSS work preserved. Isolated .pytest-tmp environments are ignored and enumerated by lock/acquisition records.'})
    index_entries=[]
    for p in sorted(OUT.rglob('*')):
        if not p.is_file() or p.name in {'delivery-manifest.json','evidence-index.json'}:continue
        rel=p.relative_to(ROOT).as_posix();role='R2 raw evidence / metadata'
        if p.suffix=='.xml':role='Actual test result XML; repeated IDs not counted twice'
        elif '/licenses/' in rel:role='Exact packaged license/NOTICE bytes; not independent asset license approval'
        elif p.name=='integrity.json':role='Original files, historical groups, original environment and DB hashes, no DB opening'
        elif 'resolution' in p.name or p.suffix=='.lock':role='Pinned Python/Wheel closure; not static native build attestation'
        elif 'first' in rel or 'retry' in rel or 'retest' in rel:role='First attempt/retest preserved independently; inspect status, not assumed PASS'
        index_entries.append({'path':rel,'bytes':p.stat().st_size,'sha256':sha(p),'proves':role,'does_not_prove':'Production replacement authorization or complete unknown native supply-chain clearance'})
    put('evidence-index.json',{'task':'OSS-01.2-R2','entries':index_entries,'reports':[p.relative_to(ROOT).as_posix() for p in sorted((ROOT/'docs/acceptance/oss').glob('OSS-01.2-R2_*'))],'new_sample_downloaded':False,'raw_first_failures_preserved':True})
    manifest={}
    for base in [OUT,ROOT/'prototypes/oss_01_2_r2']:
        for p in base.rglob('*'):
            if p.is_file() and p.name!='delivery-manifest.json' and '__pycache__' not in p.parts:manifest[p.relative_to(ROOT).as_posix()]={'sha256':sha(p),'bytes':p.stat().st_size}
    for p in (ROOT/'docs/acceptance/oss').glob('OSS-01.2-R2_*'):manifest[p.relative_to(ROOT).as_posix()]={'sha256':sha(p),'bytes':p.stat().st_size}
    put('delivery-manifest.json',{'task':'OSS-01.2-R2','overall':'PARTIAL / native supply chain BLOCKED','integrity_status':result['status'],'files':manifest,'self_excluded':'delivery-manifest.json','git_committed':False})
    print(json.dumps({'integrity':result['status'],'protected':{k:len(v['errors']) for k,v in groups.items()},'existing_changes':changed,'new_project_files':len(added),'failures':failures},ensure_ascii=False,indent=2))
    if failures:raise SystemExit(1)

if __name__=='__main__':main()
