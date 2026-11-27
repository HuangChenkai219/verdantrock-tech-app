"""Correct Windows file-ID handling; preserve initial enumeration and failed evidence."""
import hashlib,json,os,stat,time
from datetime import datetime,timezone
from pathlib import Path
from audit import ROOT,OUT,TARGET,dump,sha
from search_files import ROOTS,ARCHIVES,pe_signature_directory,verify_signature_offline

def main():
    if (OUT/'filesystem-search-02.json').exists():raise FileExistsError('Retain each recheck')
    first=json.loads((OUT/'filesystem-search.json').read_text('utf-8'))
    original=[json.loads(line) for line in (OUT/'filesystem-candidates.jsonl').read_text('utf-8').splitlines()]
    paths={r['path']:r for r in original};archive_paths={r['path']:r for r in json.loads((OUT/'archive-inventory.json').read_text('utf-8'))['archives']}
    unresolved=[];retried=[];seen_dirs=set();new_dirs=0;new_files=0
    stack=[Path(r['path']) for r in first['restrictions'] if r['reason']=='directory inaccessible']
    while stack:
        p=stack.pop()
        try:
            s=p.stat(follow_symlinks=False)
            if getattr(s,'st_file_attributes',0)&stat.FILE_ATTRIBUTE_REPARSE_POINT:
                unresolved.append(dict(path=str(p),reason='reparse point skipped'));continue
            identity=(s.st_dev,s.st_ino)
            if identity in seen_dirs:continue
            seen_dirs.add(identity);entries=list(os.scandir(p));new_dirs+=1;retried.append(dict(path=str(p),result='READABLE'))
            for e in entries:
                q=Path(e.path);v=q.stat(follow_symlinks=False)
                if getattr(v,'st_file_attributes',0)&stat.FILE_ATTRIBUTE_REPARSE_POINT:
                    unresolved.append(dict(path=str(q),reason='reparse point skipped'));continue
                if stat.S_ISDIR(v.st_mode):stack.append(q);continue
                if not stat.S_ISREG(v.st_mode):continue
                new_files+=1;name=e.name.lower()
                if name.endswith('.exe'):paths.setdefault(str(q),None)
                if name.endswith(ARCHIVES):archive_paths.setdefault(str(q),None)
        except OSError as e:
            unresolved.append(dict(path=str(p),reason='directory still inaccessible',error=str(e)));retried.append(dict(path=str(p),result='INACCESSIBLE'))
    unresolved.extend(r for r in first['restrictions'] if r['reason']=='reparse point skipped')
    records=[];cache={};matches=[];changed=[];bytes_hashed=0
    for name,prior in paths.items():
        p=Path(name)
        try:
            s=p.stat(follow_symlinks=False);identity=(s.st_dev,s.st_ino)
            assert s.st_ino!=0, 'Missing physical identity: do not deduplicate on zero'
            if getattr(s,'st_file_attributes',0)&stat.FILE_ATTRIBUTE_REPARSE_POINT:
                unresolved.append(dict(path=name,reason='reparse point candidate skipped'));continue
            row=dict(path=name,bytes=s.st_size,mtime_ns=s.st_mtime_ns,physical_id=list(identity),modified_utc=datetime.fromtimestamp(s.st_mtime,timezone.utc).isoformat(),kind='Original physical file')
            cached=cache.get(identity)
            if cached and (cached['bytes'],cached['mtime_ns'])==(s.st_size,s.st_mtime_ns):
                row.update(sha256=cached['sha256'],hash_reused_from=cached['path'],pe=cached['pe'],signature=cached['signature'])
            else:
                row['sha256']=sha(p);bytes_hashed+=s.st_size;row['pe']=pe_signature_directory(p)
                row['signature']=verify_signature_offline(p) if row['pe'].get('embedded_certificate_bytes') else dict(status='NO_EMBEDDED_SIGNATURE',note='No embedded certificate; no catalog signing check')
                cache[identity]=row
            after=p.stat(follow_symlinks=False)
            row['stable_during_read']=(s.st_size,s.st_mtime_ns,s.st_ino)==(after.st_size,after.st_mtime_ns,after.st_ino)
            row['matches_initial_full_hash']=None if prior is None else row['sha256']==prior['sha256']
            row['target_match']=row['sha256']==TARGET and row['stable_during_read']
            if not row['stable_during_read']:changed.append(dict(path=name,reason='Real file metadata changed during corrected read'))
            if row['target_match']:
                with p.open('rb') as f:row['independent_sha256']=hashlib.file_digest(f,'sha256').hexdigest()
                row['independent_match']=row['independent_sha256']==TARGET;matches.append(row)
            records.append(row)
        except (OSError,ValueError,AssertionError) as e:unresolved.append(dict(path=name,reason='candidate metadata/hash inaccessible',error=str(e)))
    archives=[]
    for name in archive_paths:
        try:
            p=Path(name);s=p.stat(follow_symlinks=False)
            assert s.st_ino!=0
            archives.append(dict(path=name,bytes=s.st_size,mtime_ns=s.st_mtime_ns,physical_id=[s.st_dev,s.st_ino]))
        except (OSError,AssertionError) as e:unresolved.append(dict(path=name,reason='archive metadata inaccessible',error=str(e)))
    counts={}
    for root in ROOTS:
        local=[]
        for r in records:
            try:Path(r['path']).relative_to(root);local.append(r)
            except ValueError:pass
        counts[str(root)]=dict(exe_paths=len(local),unique_physical_exes=len({tuple(r['physical_id']) for r in local}),matches=sum(r['target_match'] for r in local))
    dump('filesystem-candidates-02.json',records)
    dump('filesystem-search-02.json',dict(target_sha256=TARGET,scope_counts=counts,exe_paths=len(records),unique_physical_exe_files=len(cache),
        matching_files=matches,bytes_hashed=bytes_hashed,initial_enumeration_directories=first['directories'],initial_enumeration_files=first['files_seen'],
        additional_readable_directories=new_dirs,additional_files_seen=new_files,inaccessible_retries=retried,restrictions=unresolved,real_changes=changed,
        recheck_reason='Initial DirEntry stat supplied zero file IDs; first identity/dedup/change decisions invalid, not evidence of production drift. Fresh Path.stat before/after and physical-ID cache used here.',
        first_evidence_preserved=True,normal_user_read_only=True,full_hash_agreement_count=sum(r['matches_initial_full_hash'] is True for r in records),
        no_candidate_execution_copy_or_acl_change=True))
    dump('archive-inventory-02.json',dict(archives=archives,physical_archive_count=len({tuple(r['physical_id']) for r in archives})))
    print(json.dumps(dict(exe_paths=len(records),physical_files=len(cache),archives=len(archives),matches=len(matches),restrictions=len(unresolved),real_changes=changed,scope_counts=counts)),flush=True)
if __name__=='__main__':main()
