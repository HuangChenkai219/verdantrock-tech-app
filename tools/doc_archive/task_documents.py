"""Task-report/supporting-MD relocation only; no business or database authority."""
from pathlib import Path
import json
import sys
from archive import sha256,undo_link_patches,relocate_links,safe_copy,link_spans,resolve_link
import run_doc_archive_01 as run
import relocate

ROOT=Path(__file__).resolve().parents[2]
OUT=run.OUT
# Current classifications added after the frozen migration plan and ledger.
CURRENT_PROJECT_DOCUMENTS = {
    'VERDANTROCK_PROJECT_MASTER_PLAN.md': 'active project governance baseline',
    'docs/HANDOVER.md': 'active cross-account development handover',
    'docs/coverage/FEATURE_REGISTER.md': 'active generated product feature register',
    'docs/architecture/adr/0007-acra-c-observed-content-binding.md': 'active Accepted ACRA C-only ADR in the architecture register',
    'docs/architecture/adr/0008-acra-collection-observed-binding.md': 'Accepted ACRA collection ADR in the architecture register',
    'docs/architecture/adr/0009-acra-standing-execution.md': 'Accepted ACRA standing execution ADR in the architecture register',
}
GENERATED={'API_MAP.md','BACKEND_UI_GAPS.md','CLI_MAP.md','FEATURE_MATRIX.md','PRIORITIES.md','REQUIREMENTS_INDEX.md','REQUIREMENT_GAPS.md','UI_UNWIRED.md'}


def read_previous_bytes(rel,root=ROOT,journal=None):
    """Read the document version immediately BEFORE this additional MD phase."""
    root=Path(root).resolve();path=relocate.bounded(root,rel)
    ledger=root/'docs/acceptance/platform/evidence/doc_archive_01/task-documents-ledger.json'
    if journal is None:
        if not ledger.exists():return path.read_bytes()
        journal=json.loads(ledger.read_text(encoding='utf-8'))
    if journal['state']!='COMMITTED':return path.read_bytes()
    row=next((r for r in journal['moves'] if r['path']==rel),None)
    row=row or next((r for r in journal['edits'] if r['path']==rel),None)
    if not row:return path.read_bytes()
    if Path(rel).suffix.lower()!='.md':
        raise ValueError('Only document MD versions can be resolved here')
    dest=relocate.bounded(root,row['destination'])
    if not dest.is_relative_to(root/'docs/acceptance') and row['destination']!=rel:
        raise ValueError('Relocated task document escapes central archive')
    raw=dest.read_bytes()
    if row.get('generated'):
        if rel!='docs/coverage/'+Path(rel).name or Path(rel).name not in GENERATED or row['destination']!='docs/acceptance/platform/generated/'+Path(rel).name:
            raise ValueError('Only fixed, original generated MD outputs may refresh')
        return raw  # existing mutable output; old SHA is retained, never re-signed
    if sha256(raw)!=row['after_sha256']:raise ValueError('Task-document current SHA drift: '+rel)
    before=undo_link_patches(raw,row['link_patches'])
    if sha256(before)!=row['before_sha256']:raise ValueError('Previous task-document SHA mismatch: '+rel)
    return before


def scope_violations(root,retained,paths=None):
    root=Path(root).resolve();retained=set(retained) | CURRENT_PROJECT_DOCUMENTS.keys()
    if paths is None:
        tr,ot=run.owned();paths=sorted(tr|ot)
    bad=[]
    for rel in paths:
        p=root/rel
        if not p.is_file() or p.suffix.lower()!='.md' or rel.startswith('docs/acceptance/'):continue
        if rel not in retained:bad.append(rel)
    return bad


def execute():
    ledger=OUT/'task-documents-ledger.json'
    if ledger.exists():raise FileExistsError('Task-document migration already journaled; never rerun')
    plan=run.load('task-documents-plan.json');approval=run.load('nonreport-link-approval.json')
    proposal=run.load('nonreport-link-proposal.json')
    if approval['answer']!='允许仅适配6个URL' or approval['proposal_sha256']!=sha256((OUT/'nonreport-link-proposal.json').read_bytes()):
        raise PermissionError('Non-report link approval does not match exact proposal')
    state=run.state();initial=run.load('baseline.json')['git']
    if state['branch']!=initial['branch'] or state['head']!=initial['head'] or state['staged']!=initial['staged']:
        raise ValueError('Git branch/HEAD/staged baseline changed; no task document moved')
    mapping={str(relocate.bounded(ROOT,r['path'])):relocate.bounded(ROOT,r['destination']) for r in plan['moves']}
    rows=[]
    for r in plan['moves']:
        source=relocate.bounded(ROOT,r['path']);dest=relocate.bounded(ROOT,r['destination']);raw=source.read_bytes()
        if sha256(raw)!=r['sha256_before'] or dest.exists():raise ValueError('Task-document preflight drift/collision: '+r['path'])
        generated=r['type']=='generated'
        revised,patches=(raw,[]) if generated else relocate_links(raw,source,dest,ROOT,mapping)
        if undo_link_patches(revised,patches)!=raw:raise ValueError('Non-URL edit detected')
        rows.append(dict(r,before_sha256=sha256(raw),after_sha256=sha256(revised),link_patches=patches,generated=generated,new_bytes=revised))
    moved={r['path'] for r in rows};edits=[];tr,ot=run.owned()
    active={'AGENTS.md','docs/acceptance/README.md','docs/acceptance/INDEX.md','docs/acceptance/platform/DOC-ARCHIVE-01_ACCEPTANCE_REPORT.md'}
    for rel in sorted(tr|ot):
        p=ROOT/rel
        if rel in moved or rel in active or p.suffix.lower()!='.md' or not p.is_file():continue
        old=p.read_bytes();new,patches=relocate_links(old,p,p,ROOT,mapping,only_mapped=True)
        if patches:edits.append({'path':rel,'destination':rel,'before_sha256':sha256(old),'after_sha256':sha256(new),'link_patches':patches,'generated':False,'new_bytes':new})
    by={r['path']:r for r in edits}
    for approved in proposal['files']:
        row=by[approved['path']]
        if row['before_sha256']!=approved['before_sha256'] or row['after_sha256']!=approved['after_sha256'] or row['link_patches']!=approved['patches']:
            raise ValueError('Non-report link scope differs from approved exact URLs')
    if 'docs/d22/GOVERNANCE_POLICY.md' in by:raise ValueError('Runtime Owner policy is not an editable task report')
    journal={'schema':'task_document_relocation.v1','state':'PREPARED','scope':'task reports/support MD only; active non-report files not moved','git_before':state,
      'plan_sha256':sha256((OUT/'task-documents-plan.json').read_bytes()),'nonreport_link_approval':approval,
      'moves':[{k:v for k,v in r.items() if k!='new_bytes'} for r in rows],
      'edits':[{k:v for k,v in r.items() if k!='new_bytes'} for r in edits],
      'retired':[],'rewritten':[],'retained_non_reports':plan['retained_non_reports'],
      'generated_md_refreshes':'Only original feature_coverage generator, not manually edited matrices'}
    relocate.write_json(ledger,journal)
    for r in rows:
        safe_copy(r['new_bytes'],relocate.bounded(ROOT,r['destination']))
    for r in edits:
        p=relocate.bounded(ROOT,r['path'])
        if sha256(p.read_bytes())!=r['before_sha256']:raise ValueError('Concurrent link edit: '+r['path'])
        relocate.atomic_write(p,r['new_bytes']);journal['rewritten'].append(r['path']);relocate.write_json(ledger,journal)
    for r in rows:
        # Uses existing checked single-file retirement, no recursive operations.
        standard={'path':r['path'],'destination':r['destination'],'sha256':r['before_sha256'],'archive_sha256':r['after_sha256'],'link_patches':r['link_patches']}
        relocate.retire_single(standard,ROOT,approved=True);journal['retired'].append(r['path']);relocate.write_json(ledger,journal)
    journal['state']='COMMITTED';relocate.write_json(ledger,journal)
    print('Task supporting MD migration committed:',len(rows),'moves;',len(edits),'URL-only document updates')


def verify():
    j=run.load('task-documents-ledger.json');errors=[]
    if j['state']!='COMMITTED':raise ValueError('Incomplete task-document operation; inspect original journal')
    for row in j['moves']:
        if (ROOT/row['path']).exists():errors.append('old task document still present: '+row['path'])
        if not (ROOT/row['destination']).is_file():errors.append('missing canonical task document: '+row['destination']);continue
        try:read_previous_bytes(row['path'],ROOT,j)
        except (OSError,ValueError,AssertionError) as e:errors.append(str(e))
    for row in j['edits']:
        try:read_previous_bytes(row['path'],ROOT,j)
        except (OSError,ValueError,AssertionError) as e:errors.append(str(e))
    retained=[r['path'] for r in j['retained_non_reports']]
    errors.extend('unclassified project MD outside archive: '+p for p in scope_violations(ROOT,retained))
    policy=next(r for r in j['retained_non_reports'] if r['path']=='docs/d22/GOVERNANCE_POLICY.md')
    if sha256((ROOT/policy['path']).read_bytes())!=policy['sha256_before']:errors.append('Runtime Owner policy bytes changed')
    result={'passed':not errors,'task_support_documents_moved':len(j['moves']),'retained_non_report_files':len(retained),'url_only_updated_documents':len(j['edits']),'errors':errors,'business_files_moved':0}
    print(json.dumps(result,ensure_ascii=False,indent=2))
    if errors:raise SystemExit(1)


def check():
    plan=run.load('task-documents-plan.json');bad=scope_violations(ROOT,[r['path'] for r in plan['retained_non_reports']])
    missing = sorted(path for path in CURRENT_PROJECT_DOCUMENTS if not (ROOT / path).is_file())
    passed = not bad and not missing
    print(json.dumps({'task_related_md_outside_acceptance': bad,
                      'current_project_documents': CURRENT_PROJECT_DOCUMENTS,
                      'missing_current_project_documents': missing,
                      'passed': passed}, ensure_ascii=False, indent=2))
    if not passed:
        raise SystemExit(1)


if __name__=='__main__':
    {'execute':execute,'verify':verify,'check':check}[sys.argv[1]]()
