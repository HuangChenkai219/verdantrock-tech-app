"""Approved document-only single-canonical migration.

The legacy byte reader is ONLY for historical document integrity verification.
It is never imported by business/Worker/Owner authorization or database code.
No network, SQLite, Git mutation, symlinks or hardlinks are used.
"""
from pathlib import Path
import json
import os
import subprocess
import sys
from archive import sha256, undo_link_patches, relocate_links
import run_doc_archive_01 as run

ROOT=Path(__file__).resolve().parents[2]
OUT=run.OUT
# First Git snapshot containing the committed relocation journal and its
# link-only edits. Later revisions of retained documents remain authoritative.
RELOCATION_COMMIT='da99f8f4b417526aad25c5ca9f50497db986fe94'


def bounded(root,rel):
    root=Path(root).resolve();rel=Path(rel)
    if rel.is_absolute() or '..' in rel.parts:
        raise ValueError('Only explicit workspace-relative paths are allowed')
    p=root/rel
    if not p.resolve().is_relative_to(root):
        raise ValueError('Path escapes workspace')
    for parent in [p,*p.parents]:
        if parent==root:break
        if parent.is_symlink() or parent.is_junction():
            raise ValueError('Aliases are not accepted for canonical documents')
    return p


def restore_original(row,root):
    dest=bounded(root,row['destination'])
    if not dest.is_relative_to(Path(root).resolve()/'docs/acceptance'):
        raise ValueError('Canonical document must be under docs/acceptance')
    from task_documents import read_previous_bytes
    raw=read_previous_bytes(row['destination'],root)
    if sha256(raw)!=row['archive_sha256']:
        raise ValueError('Canonical bytes differ: '+row['destination'])
    original=undo_link_patches(raw,row['link_patches'])
    if sha256(original)!=row['sha256']:
        raise ValueError('Cannot verify original bytes: '+row['path'])
    return original


def retire_single(row,root,approved=False):
    if not approved:
        raise PermissionError('Explicit approval of protected document relocation is required')
    source=bounded(root,row['path']);dest=bounded(root,row['destination'])
    if source.suffix.lower()!='.md' and not source.name.endswith('_SBOM.cdx.json'):
        raise ValueError('Not an approved report or SBOM')
    original=source.read_bytes()
    if sha256(original)!=row['sha256']:
        raise ValueError('Original drift: '+row['path'])
    restored=restore_original(row,root)
    if restored!=original or source.samefile(dest):
        raise ValueError('Identity or content mismatch')
    # Exact resolved path checked above; never recursive, never a database path.
    source.unlink()


def write_json(path,value):
    raw=(json.dumps(value,ensure_ascii=False,indent=2)+'\n').encode('utf-8')
    atomic_write(path,raw)


def atomic_write(path,raw):
    path=Path(path);temp=path.with_name(path.name+'.doc-archive-tmp')
    if temp.exists():raise FileExistsError('Unresolved previous write: '+str(temp))
    with temp.open('xb') as f:
        f.write(raw);f.flush();os.fsync(f.fileno())
    os.replace(temp,path)


def prepare():
    if (OUT/'relocation-ledger.json').exists():
        raise FileExistsError('This approved migration already has a journal; do not rerun')
    approval=run.load('relocation-approval.json')
    if approval['answer']!='批准按精确清单迁移，只保留一份正文':
        raise PermissionError('Approval does not authorize this migration')
    proposal_path=OUT/'deduplication-proposal.json'
    if sha256(proposal_path.read_bytes())!=approval['proposal_sha256']:
        raise ValueError('Approved proposal changed')
    proposal=run.load('deduplication-proposal.json');rows=run.load('archive-ledger.json')
    if len(rows)!=136 or len(proposal['old_originals_to_retire'])!=136:
        raise ValueError('Approved count mismatch')
    approved={(r['source'],r['canonical'],r['original_sha256'],r['canonical_sha256']) for r in proposal['old_originals_to_retire']}
    for r in rows:
        if (str(bounded(ROOT,r['path'])),str(bounded(ROOT,r['destination'])),r['sha256'],r['archive_sha256']) not in approved:
            raise ValueError('Unapproved row: '+r['path'])
        if bounded(ROOT,r['path']).read_bytes()!=restore_original(r,ROOT):
            raise ValueError('Preflight bytes differ: '+r['path'])
    mapping={str(bounded(ROOT,r['path'])):bounded(ROOT,r['destination']) for r in rows}
    document_paths=sorted({r['document'] for r in proposal['live_md_link_updates']})
    edits=[]
    for rel in document_paths:
        p=bounded(ROOT,rel);old=p.read_bytes()
        new,patches=relocate_links(old,p,p,ROOT,mapping,only_mapped=True)
        expected=sum(r['document']==rel for r in proposal['live_md_link_updates'])
        if len(patches)!=expected or undo_link_patches(new,patches)!=old:
            raise ValueError('Link scope drift: '+rel)
        edits.append({'path':rel,'before_sha256':sha256(old),'after_sha256':sha256(new),
                      'link_patches':patches,'new_bytes':new})
    if len(edits)!=37 or sum(len(e['link_patches']) for e in edits)!=126:
        raise ValueError('Approved link migration scope mismatch')
    state=run.state()
    if state['branch']!='main' or state['head']!='936696d5d44dfacbc26415bf59d56bc88dce1fad' or state['staged']:
        raise ValueError('Git baseline changed; no file retired')
    return rows,edits,state,approval


def execute():
    rows,edits,state,approval=prepare()
    # Preserve the completed copy-phase observations as history, never replace them.
    for name in ('integrity','broken-links','safety-boundaries'):
        dest=OUT/('copy-phase-'+name+'.json')
        if dest.exists():raise FileExistsError(str(dest))
        dest.write_bytes((OUT/(name+'.json')).read_bytes())
    journal={'schema':'document_relocation.v1','scope':'documents_only_no_business_authority',
        'approval':approval,'git_before':state,'state':'PREPARED',
        'originals':rows,'edited_documents':[{k:v for k,v in e.items() if k!='new_bytes'} for e in edits],
        'edited_done':[],'retired_done':[],'old_manifests_modified':False,
        'recovery':'Original bytes are recoverable only after canonical SHA and inverse URL patch SHA both verify; no business execution or budget authority.'}
    path=OUT/'relocation-ledger.json';write_json(path,journal)
    for e in edits:
        p=bounded(ROOT,e['path'])
        if sha256(p.read_bytes())!=e['before_sha256']:raise ValueError('Concurrent document edit: '+e['path'])
        atomic_write(p,e['new_bytes'])
        journal['edited_done'].append(e['path']);journal['state']='UPDATING_LINKS';write_json(path,journal)
    for row in rows:
        retire_single(row,ROOT,approved=True)
        journal['retired_done'].append(row['path']);journal['state']='RETIRING_OLD_PATHS';write_json(path,journal)
    journal['state']='COMMITTED';write_json(path,journal)
    print('Single-canonical migration committed: 136 old paths retired; 37 documents / 126 URL-only edits')


def read_legacy_document(rel,root=ROOT,journal=None):
    """Explicit audit reader; restores historical bytes, never rewrites the file."""
    journal=journal or run.load('relocation-ledger.json')
    originals=list(journal['originals'])
    supplement=OUT/'supplemental-relocations.json'
    if Path(root).resolve()==ROOT and supplement.exists():
        extra=json.loads(supplement.read_text(encoding='utf-8'))
        if extra['state']=='COMMITTED':originals.extend(extra['entries'])
    row=next((r for r in originals if r['path']==rel),None)
    if row:
        name=Path(rel)
        if name.suffix.lower()!='.md' and not name.name.endswith('_SBOM.cdx.json'):
            raise ValueError('Document relocation cannot alias a database or business file')
        return restore_original(row,root)
    edit=next((r for r in journal['edited_documents'] if r['path']==rel),None)
    from task_documents import read_previous_bytes
    p=bounded(root,rel);raw=read_previous_bytes(rel,root)
    if edit:
        if sha256(raw)!=edit['after_sha256']:raise ValueError('Edited document drift: '+rel)
        restored=undo_link_patches(raw,edit['link_patches'])
        if sha256(restored)!=edit['before_sha256']:raise ValueError('Historical document mismatch: '+rel)
        return restored
    return raw


def protected_bytes(absolute,root=ROOT,journal=None):
    """External template paths are always physical read-only files, never aliases."""
    path=Path(absolute).resolve();root=Path(root).resolve()
    if not path.is_relative_to(root):
        return path.read_bytes()
    return read_legacy_document(path.relative_to(root).as_posix(),root,journal)


def verify():
    j=run.load('relocation-ledger.json')
    if j['state']!='COMMITTED':raise ValueError('Incomplete journal; inspect original operation, never assume success')
    failures=[];originals=list(j['originals']);supplement=OUT/'supplemental-relocations.json'
    if supplement.exists():
        extra=json.loads(supplement.read_text(encoding='utf-8'))
        if extra['state']!='COMMITTED':raise ValueError('Supplemental document relocation is incomplete')
        originals.extend(extra['entries'])
    restorable=0;retired=0
    for row in originals:
        if bounded(ROOT,row['path']).exists():failures.append('duplicate original remains: '+row['path'])
        else:retired+=1
        try:restore_original(row,ROOT)
        except (OSError,ValueError,AssertionError) as e:failures.append(str(e))
        else:restorable+=1
    verified_historical_edits=[]
    for edit in j['edited_documents']:
        path=edit['path']
        try:read_legacy_document(path,journal=j)
        except (OSError,ValueError,AssertionError) as e:
            try:
                bounded(ROOT,path)
                raw=subprocess.check_output(['git','show',RELOCATION_COMMIT+':'+path],
                                            cwd=ROOT,stderr=subprocess.DEVNULL)
                if sha256(raw)!=edit['after_sha256'] or sha256(undo_link_patches(raw,edit['link_patches']))!=edit['before_sha256']:
                    raise ValueError('Pinned relocation edit does not match the journal')
                verified_historical_edits.append(path)
            except (OSError,ValueError,AssertionError,subprocess.CalledProcessError):failures.append(str(e))
    # The committed relocation journals are the scope of this audit. Source
    # and database comparisons belong to the baseline of the current task.
    result={'approved_single_canonical':not failures,'old_paths_retired':retired,
       'primary_migration_count':len(j['retired_done']),'supplemental_snapshot_count':len(originals)-len(j['originals']),
       'historical_reports_restorable':restorable,'url_only_documents':len(j['edited_documents']),
       'failures':failures,'verification_scope':'committed_document_migration',
       'pinned_edit_commit':RELOCATION_COMMIT,'edits_verified_from_commit':verified_historical_edits,
       'current_code_integrity':'NOT_EVALUATED','current_database_protection':'NOT_EVALUATED'}
    print(json.dumps(result,ensure_ascii=False))
    if failures:raise SystemExit(1)


if __name__=='__main__':
    {'preflight':lambda:print('Preflight verified',len(prepare()[0]),'reports'),
     'execute':execute,'verify':verify}[sys.argv[1]]()
