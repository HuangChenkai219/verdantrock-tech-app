"""Read all locally discoverable Git objects, with no fetch, checkout or lost-found."""
import hashlib,json,os,re,subprocess,time
from pathlib import Path
from audit import ROOT,OUT,ENV,TARGET,dump,sha

def command(name,args):
    r=subprocess.run(['git',*args],cwd=ROOT,env=ENV,capture_output=True)
    (OUT/(name+'.txt')).write_bytes(r.stdout+r.stderr)
    return r

def main():
    if (OUT/'git-search.json').exists():raise FileExistsError('Do not replace Git evidence')
    refs=command('git-refs',['for-each-ref','--format=%(refname) %(objectname)'])
    reflog=command('git-reflog',['reflog','show','--all','--format=%H %gD'])
    fsck=command('git-fsck',['fsck','--full','--no-reflogs','--unreachable','--no-progress'])
    inventory=command('git-all-objects',['cat-file','--batch-all-objects','--batch-check=%(objectname) %(objecttype) %(objectsize)'])
    named=command('git-object-paths',['rev-list','--objects','--all','--reflog'])
    counts=command('git-object-store',['count-objects','-v'])
    names={}
    for line in named.stdout.decode('utf-8',errors='replace').splitlines():
        oid,sep,path=line.partition(' ')
        if sep:names.setdefault(oid,[]).append(path)
    objects=[]
    for line in inventory.stdout.decode('ascii').splitlines():
        oid,kind,size=line.split();objects.append((oid,kind,int(size)))
    blobs=[r for r in objects if r[1]=='blob'];skipped=[];candidates=[];pointers=[];matches=[];readbytes=0
    # Never retain source bodies or secrets: only hashes and binary/length metadata.
    batch=subprocess.Popen(['git','cat-file','--batch'],cwd=ROOT,env=ENV,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
    def content(oid):
        batch.stdin.write((oid+'\n').encode('ascii'));batch.stdin.flush()
        header=batch.stdout.readline().decode('ascii').strip();parts=header.split()
        if len(parts)!=3 or parts[1]!='blob':raise RuntimeError('Unexpected Git object result: '+header)
        size=int(parts[2]);remain=size;h=hashlib.sha256();prefix=b''
        while remain:
            block=batch.stdout.read(min(remain,1024*1024))
            if not block:raise EOFError('Truncated Git object')
            if len(prefix)<1024:prefix=(prefix+block)[:1024]
            h.update(block);remain-=len(block)
        if batch.stdout.read(1)!=b'\n':raise ValueError('Git framing mismatch')
        return h.hexdigest(),prefix,size
    for oid,kind,size in blobs:
        paths=names.get(oid,[])
        if any(any(p.lower().startswith('.env') or any(x in p.lower() for x in ['private-key','secret-key','credentials.json']) for p in paths) for _ in [0]):
            skipped.append(dict(oid=oid,reason='Known credential/secret path body not read',paths=paths));continue
        digest,prefix,size=content(oid);readbytes+=size
        if prefix.startswith(b'version https://git-lfs.github.com/spec/v1'):
            oidmatch=re.search(rb'(?m)^oid sha256:([a-f0-9]{64})$',prefix)
            sizematch=re.search(rb'(?m)^size ([0-9]+)$',prefix)
            pointer=dict(git_oid=oid,paths=paths,kind='Git LFS pointer, not EXE binary',pointer_sha256=digest,lfs_oid=oidmatch[1].decode() if oidmatch else None,expected_bytes=int(sizematch[1]) if sizematch else None)
            if oidmatch:
                lo=pointer['lfs_oid'];local=ROOT/'.git/lfs/objects'/lo[:2]/lo[2:4]/lo
                pointer['local_object_exists']=local.is_file()
                if local.is_file():
                    pointer['local_object_sha256']=sha(local);pointer['local_object_bytes']=local.stat().st_size
                    if pointer['local_object_sha256']==TARGET:
                        pointer['independent_sha256']=sha(local);matches.append(dict(kind='LOCAL_LFS_BINARY',**pointer))
            pointers.append(pointer)
        binary=prefix[:2]==b'MZ';named_exe=any(p.lower().endswith('.exe') for p in paths)
        if binary or named_exe:
            row=dict(kind='Git blob',git_oid=oid,paths=paths,bytes=size,sha256=digest,mz_header=binary,target_match=digest==TARGET)
            if digest==TARGET:
                second,_,secondsize=content(oid);row.update(independent_sha256=second,independent_bytes=secondsize,independent_match=second==TARGET);matches.append(row)
            candidates.append(row)
    batch.stdin.close();batch.stdout.close();stderr=batch.stderr.read();code=batch.wait()
    if code:raise RuntimeError('Git cat-file failed: '+stderr.decode('utf-8',errors='replace'))
    unreachable=[line for line in fsck.stdout.decode('ascii',errors='replace').splitlines() if line.startswith('unreachable ')]
    roots=sorted({r.split()[0] for r in reflog.stdout.decode('ascii').splitlines() if r.split()})
    result=dict(target_sha256=TARGET,git_commands=[dict(name=n,exit_code=r.returncode) for n,r in [('refs',refs),('reflog',reflog),('fsck',fsck),('all_objects',inventory),('object_paths',named),('object_store',counts)]],
        refs=refs.stdout.decode('utf-8').splitlines(),tag_count=sum('refs/tags/' in line for line in refs.stdout.decode().splitlines()),
        reflog_entries=len(reflog.stdout.splitlines()),distinct_reflog_roots=roots,object_counts={t:sum(r[1]==t for r in objects) for t in ['commit','tree','blob','tag']},
        unreachable_objects=len(unreachable),blob_bodies_read=len(blobs)-len(skipped),bytes_streamed=readbytes,
        candidates=candidates,lfs_pointers=pointers,matches=matches,skipped_sensitive_objects=skipped,
        actual_scope='All locally enumerable loose/packed objects including unreachable, refs, tags and reflogs; no remote queries, lazy fetch, GC, prune or lost-found',
        signature_check='Candidate Git binary not materialized or executed; embedded signatures, if any, require separate in-memory verification',
        limitations=['Referenced objects absent from local store cannot be fetched in this task','Existing tmp_obj garbage is reported by Git and left untouched'])
    dump('git-search.json',result)
    print(json.dumps(dict(objects=len(objects),blob_bodies_read=result['blob_bodies_read'],pe_candidates=len(candidates),lfs_pointers=len(pointers),matches=len(matches),unreachable=result['unreachable_objects'],command_exit_codes=[r['exit_code'] for r in result['git_commands']])) ,flush=True)
if __name__=='__main__':main()
