"""Stream archive contents without materializing or executing candidate EXEs."""
import hashlib,io,json,os,subprocess,tarfile,time,zipfile
from pathlib import Path
from audit import ROOT,OUT,TARGET,ENV,dump,sha
MAX_ENTRY=4*1024**3;MAX_NESTED=64*1024**2;MAX_TOTAL=32*1024**3
NESTED=('.zip','.whl','.7z','.rar','.tar','.tar.gz','.tgz','.tar.bz2','.tar.xz','.nupkg','.vsix','.jar')

def main():
    if (OUT/'archive-search-02.json').exists():raise FileExistsError('Preserve archive results')
    inventory=json.loads((OUT/'archive-inventory-02.json').read_text('utf-8'))['archives']
    results=[];candidates=[];matches=[];limitations=[];seen={};total=0
    tool=Path(os.environ.get('SystemRoot','C:/Windows'))/'System32/tar.exe'
    version=subprocess.run([str(tool),'--version'],capture_output=True,stdin=subprocess.DEVNULL,timeout=15)
    (OUT/'archive-tool-version-02.txt').write_bytes(version.stdout+version.stderr)
    def digest_stream(stream,declared_size):
        nonlocal total
        if declared_size>MAX_ENTRY:raise ValueError('Expanded entry exceeds explicit 4 GiB resource bound')
        h=hashlib.sha256();count=0;start=time.monotonic()
        while True:
            block=stream.read(1024*1024)
            if not block:break
            h.update(block);count+=len(block);total+=len(block)
            if count>MAX_ENTRY or total>MAX_TOTAL or time.monotonic()-start>300:raise ValueError('Archive streaming resource/time bound reached')
        return h.hexdigest(),count
    def record(container,name,size,opener,kind):
        with opener() as stream:digest,actual=digest_stream(stream,size)
        row=dict(container=container,member=name,kind=kind,bytes=actual,declared_bytes=size,sha256=digest,target_match=digest==TARGET,
            signature='NOT RUN: not materialized; no signature-based identity inference')
        if actual!=size:row['size_disagreement']=True
        if digest==TARGET:
            with opener() as stream:second,n=digest_stream(stream,size)
            row.update(independent_sha256=second,independent_bytes=n,independent_match=second==TARGET)
            matches.append(row)
        candidates.append(row)
    def zip_scan(source,label,depth=0):
        count=0;subissues=[]
        with zipfile.ZipFile(source) as z:
            for info in z.infolist():
                if info.is_dir():continue
                count+=1;name=info.filename
                try:
                    if info.flag_bits&1:raise ValueError('Encrypted ZIP entry; no password requested')
                    if info.file_size>MAX_ENTRY:raise ValueError('Expanded entry >4 GiB, not read')
                    with z.open(info) as f:prefix=f.read(2)
                    if name.lower().endswith('.exe') or prefix==b'MZ':record(label,name,info.file_size,lambda:z.open(info),'ZIP member')
                    if name.lower().endswith(NESTED):
                        if depth>=2 or info.file_size>MAX_NESTED:raise ValueError('Nested archive depth/64 MiB bound; not materialized')
                        with z.open(info) as f:payload=f.read(MAX_NESTED+1)
                        if len(payload)>MAX_NESTED:raise ValueError('Nested compressed payload exceeds bound')
                        nested=io.BytesIO(payload)
                        if zipfile.is_zipfile(nested):
                            sub=zip_scan(nested,label+'!'+name,depth+1);subissues.extend(sub['limitations'])
                        else:subissues.append(dict(member=name,reason='Nested non-ZIP archive cannot be streamed with existing Python reader; not extracted'))
                except (OSError,ValueError,RuntimeError,zipfile.BadZipFile,NotImplementedError) as e:
                    subissues.append(dict(member=name,reason=str(e),type=type(e).__name__))
        return dict(reader='Python standard-library zipfile',members_inspected=count,limitations=subissues)
    def tar_scan(path,label):
        count=0;subissues=[]
        with tarfile.open(path,'r:*') as t:
            for member in t:
                if not member.isfile():
                    if member.issym() or member.islnk():subissues.append(dict(member=member.name,reason='Archive symbolic/hard link skipped'))
                    continue
                count+=1
                try:
                    if member.size>MAX_ENTRY:raise ValueError('Expanded TAR entry >4 GiB')
                    with t.extractfile(member) as f:prefix=f.read(2)
                    if member.name.lower().endswith('.exe') or prefix==b'MZ':record(label,member.name,member.size,lambda:t.extractfile(member),'TAR member')
                    if member.name.lower().endswith(NESTED):subissues.append(dict(member=member.name,reason='Nested TAR container not recursively materialized'))
                except (OSError,ValueError,tarfile.TarError) as e:subissues.append(dict(member=member.name,reason=str(e)))
        return dict(reader='Python standard-library tarfile',members_inspected=count,limitations=subissues)
    def libarchive_scan(path,label):
        listing=subprocess.run([str(tool),'-tf',str(path)],capture_output=True,stdin=subprocess.DEVNULL,timeout=90)
        identifier=hashlib.sha256(str(path).encode()).hexdigest()[:18]
        (OUT/('archive-list-02-'+identifier+'.txt')).write_bytes(listing.stdout+listing.stderr)
        if listing.returncode:return dict(reader='Existing Windows bsdtar',status='BLOCKED',exit_code=listing.returncode,limitations=[dict(reason='Existing reader cannot list archive; unsupported, corrupt, encrypted or inaccessible',log='archive-list-02-'+identifier+'.txt')])
        members=listing.stdout.decode('utf-8',errors='replace').splitlines();issues=[];processed=0
        for name in members:
            if name.lower().endswith(NESTED):issues.append(dict(member=name,reason='Nested archive requires materialization; not done'))
            if not name.lower().endswith(('.exe','.exe.bak','.exe.old')):continue
            if any(c in name for c in ['*','?','[','\ufffd']):issues.append(dict(member=name,reason='Ambiguous member name not passed as tool pattern'));continue
            # Read-only stdout extraction: never use a disk extraction destination.
            h=hashlib.sha256();count=0
            proc=subprocess.Popen([str(tool),'-xOf',str(path),'--',name],stdout=subprocess.PIPE,stderr=subprocess.PIPE,stdin=subprocess.DEVNULL)
            try:digest,count=digest_stream(proc.stdout,0)
            except Exception:
                proc.kill();proc.communicate();raise
            err=proc.stderr.read();exitcode=proc.wait();proc.stdout.close()
            row=dict(container=label,member=name,kind='Existing bsdtar streamed member',bytes=count,sha256=digest,target_match=digest==TARGET,reader_exit_code=exitcode,signature='NOT RUN: no materialized PE')
            if exitcode:issues.append(dict(member=name,reason=err.decode('utf-8',errors='replace'),exit_code=exitcode));continue
            if digest==TARGET:
                second=subprocess.Popen([str(tool),'-xOf',str(path),'--',name],stdout=subprocess.PIPE,stderr=subprocess.PIPE,stdin=subprocess.DEVNULL)
                again,n=digest_stream(second.stdout,0);second.stdout.close();e=second.stderr.read();code=second.wait()
                row.update(independent_sha256=again,independent_bytes=n,independent_exit_code=code,independent_match=again==TARGET and code==0);matches.append(row)
            candidates.append(row);processed+=1
        return dict(reader='Existing Windows bsdtar',members_listed=len(members),candidate_members_hashed=processed,
            limitations=issues+[dict(reason='This fallback only enumerates executable-name members; renamed PE and nested containers not fully inspected')])
    for i,item in enumerate(inventory):
        path=Path(item['path']);key=tuple(item['physical_id']);row=dict(path=str(path),bytes=item['bytes'])
        if key in seen:
            row.update(status='DUPLICATE_PHYSICAL_ARCHIVE',same_as=seen[key]);results.append(row);continue
        seen[key]=str(path)
        try:
            before=path.stat();row['sha256_before']=sha(path)
            if zipfile.is_zipfile(path):row.update(zip_scan(path,str(path)))
            elif path.name.lower().endswith(('.tar','.tar.gz','.tgz','.tar.bz2','.tbz2','.tar.xz','.txz')):row.update(tar_scan(path,str(path)))
            else:row.update(libarchive_scan(path,str(path)))
            after=path.stat();row['unchanged_metadata']=(before.st_size,before.st_mtime_ns,before.st_ino)==(after.st_size,after.st_mtime_ns,after.st_ino)
            row['status']=row.get('status','CHECKED_WITH_LIMITATIONS' if row.get('limitations') else 'CHECKED')
            if not row['unchanged_metadata']:row['status']='BLOCKED';row.setdefault('limitations',[]).append(dict(reason='Archive changed during read'))
        except (OSError,ValueError,RuntimeError,zipfile.BadZipFile,tarfile.TarError,subprocess.TimeoutExpired) as e:
            row.update(status='BLOCKED',error=type(e).__name__+': '+str(e))
        results.append(row)
        if row.get('limitations') or row['status']=='BLOCKED':limitations.append(dict(archive=str(path),status=row['status'],issues=row.get('limitations'),error=row.get('error')))
        if i%20==0:dump('archive-progress-02.json',dict(archives_done=i+1,total_archives=len(inventory),candidates=len(candidates),matches=len(matches),expanded_bytes=total))
    dump('archive-search-02.json',dict(target_sha256=TARGET,archives=results,archive_paths=len(results),unique_physical_archives=len(seen),
        candidate_members=candidates,matches=matches,limitations=limitations,expanded_bytes_processed=total,
        resource_limits=dict(single_entry_bytes=MAX_ENTRY,nested_archive_bytes=MAX_NESTED,total_streamed_bytes=MAX_TOTAL,nested_zip_depth=2),
        downloaded=False,installed=False,materialized_exe=False,tools_executed=[str(tool)+' --version / -tf / -xOf (existing archive reader only)']))
    print(json.dumps(dict(archives=len(results),candidates=len(candidates),matches=len(matches),limitations=len(limitations),expanded_bytes=total)),flush=True)
if __name__=='__main__':main()
