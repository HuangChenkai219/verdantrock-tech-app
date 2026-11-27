"""Use existing standard readers for single gzip streams and small nested TARs."""
import gzip,hashlib,io,json,tarfile,time,zipfile
from pathlib import Path
from audit import OUT,TARGET,dump

def stream_hash(f):
    h=hashlib.sha256();count=0;prefix=b''
    while True:
        b=f.read(1024*1024)
        if not b:break
        if not prefix:prefix=b[:2]
        count+=len(b)
        if count>4*1024**3:raise ValueError('4 GiB expanded stream safety bound')
        h.update(b)
    return h.hexdigest(),count,prefix==b'MZ'

def main():
    if (OUT/'archive-supplement.json').exists():raise FileExistsError('Preserve supplement')
    data=json.loads((OUT/'archive-search-02.json').read_text('utf-8'));records=[];matches=[];nested_candidates=[]
    for r in data['archives']:
        path=Path(r['path'])
        if path.name.endswith('.gz') and r['status'] in ['BLOCKED','CHECKED_WITH_LIMITATIONS']:
            row=dict(path=str(path),reader='Python stdlib gzip, single decompressed payload',prior_status=r['status'])
            try:
                with gzip.open(path,'rb') as f:digest,size,mz=stream_hash(f)
                row.update(status='CHECKED_SINGLE_COMPRESSED_STREAM',payload_sha256=digest,payload_bytes=size,mz_header=mz,target_match=digest==TARGET)
                if digest==TARGET:
                    with gzip.open(path,'rb') as f:second,n,_=stream_hash(f)
                    row.update(independent_sha256=second,independent_match=second==TARGET,independent_bytes=n);matches.append(row)
                r['status']=row['status'];r['limitations']=[];r['supplement']=row
            except (OSError,ValueError,EOFError) as e:row.update(status='BLOCKED',error=str(e))
            records.append(row)
        unresolved=[]
        for issue in r.get('limitations',[]):
            if issue['reason'].startswith('Nested non-ZIP'):
                row=dict(container=str(path),member=issue['member'],reader='Python stdlib zipfile + in-memory tarfile')
                try:
                    with zipfile.ZipFile(path) as z:
                        info=z.getinfo(issue['member'])
                        if info.file_size>64*1024**2:raise ValueError('Nested archive >64 MiB not materialized')
                        payload=z.read(info)
                    row['nested_archive_sha256']=hashlib.sha256(payload).hexdigest();count=0;links=0
                    with tarfile.open(fileobj=io.BytesIO(payload),mode='r:*') as t:
                        for m in t:
                            if not m.isfile():
                                if m.issym() or m.islnk():links+=1
                                continue
                            count+=1
                            with t.extractfile(m) as f:prefix=f.read(2)
                            if prefix==b'MZ' or m.name.lower().endswith('.exe'):
                                with t.extractfile(m) as f:digest,n,mz=stream_hash(f)
                                c=dict(container=str(path)+'!'+issue['member'],member=m.name,sha256=digest,bytes=n,target_match=digest==TARGET)
                                if digest==TARGET:
                                    with t.extractfile(m) as f:second,n,_=stream_hash(f)
                                    c.update(independent_sha256=second,independent_match=second==TARGET);matches.append(c)
                                nested_candidates.append(c)
                    row.update(status='CHECKED',members_inspected=count,archive_links_skipped=links)
                except (OSError,ValueError,KeyError,tarfile.TarError,zipfile.BadZipFile) as e:
                    row.update(status='BLOCKED',error=str(e));unresolved.append(issue)
                records.append(row)
            else:unresolved.append(issue)
        r['limitations']=unresolved
        if r['status']=='CHECKED_WITH_LIMITATIONS' and not unresolved:r['status']='CHECKED'
    dump('archive-supplement.json',dict(records=records,matches=matches,nested_pe_candidates=nested_candidates,
        preserved_first_results=['archive-search.json','archive-search-02.json'],no_disk_extraction=True))
    dump('archive-effective-results.json',dict(archives=data['archives'],candidate_members_primary_count=len(data['candidate_members']),
        nested_candidate_count=len(nested_candidates),matches=data['matches']+matches,
        primary='archive-search-02.json',supplement='archive-supplement.json',
        note='Merged presentation only; original logs/results retained; signatures of archived PE not verified, no matching candidate exists'))
    print(json.dumps(dict(supplement_records=len(records),matches=len(matches),nested_candidates=len(nested_candidates),statuses={s:sum(r['status']==s for r in data['archives']) for s in sorted({r['status'] for r in data['archives']})})),flush=True)
if __name__=='__main__':main()
