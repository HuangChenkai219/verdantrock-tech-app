"""Acquire one bounded official division row group, not company leads.

The 557 MiB parent is NEVER fully downloaded. Preserve range evidence separately;
the local re-encoded sample SHA is not claimed as the full source object SHA.
"""
import hashlib,io,json,struct
import pyarrow as pa
import pyarrow.parquet as pq
from acquire import OUT,SCRATCH,fetch

class OfflineRanges(io.RawIOBase):
    def __init__(self,size,ranges):self.size=size;self.ranges=ranges;self.pos=0
    def readable(self):return True
    def seekable(self):return True
    def tell(self):return self.pos
    def seek(self,offset,whence=0):
        self.pos=offset if whence==0 else self.pos+offset if whence==1 else self.size+offset
        if not 0<=self.pos<=self.size:raise ValueError('seek_scope')
        return self.pos
    def read(self,n=-1):
        n=self.size-self.pos if n<0 else min(n,self.size-self.pos)
        if n>16*1024*1024:raise ValueError('offline_range_read_cap')
        result=bytearray(n);start=self.pos;end=start+n
        for a,b in self.ranges:
            lo=max(start,a);hi=min(end,a+len(b))
            if lo<hi:result[lo-start:hi-start]=b[lo-a:hi-a]
        self.pos=end;return bytes(result)

def main():
    candidates=json.loads((OUT/'sample-candidates.json').read_text(encoding='utf8'))
    obj=candidates['objects'][0];size=obj['size'];url='https://overturemaps-us-west-2.s3.amazonaws.com/'+obj['key']
    tail_path=fetch(url,'sample-footer',limit=8,byte_range=(size-8,size-1));tail=tail_path.read_bytes()
    assert tail[-4:]==b'PAR1';length=struct.unpack('<I',tail[:4])[0];assert 0<length<=2*1024*1024
    ledger=json.loads((OUT/'acquisition.json').read_text(encoding='utf8'))
    etag=next(x['etag'] for x in ledger['requests'] if x['url']==url and x.get('status')=='complete')
    footer_start=size-8-length
    footer_path=fetch(url,'sample-footer',limit=2*1024*1024+8,byte_range=(footer_start,size-1),if_match=etag)
    footer=footer_path.read_bytes();meta=pq.read_metadata(pa.BufferReader(b'PAR1'+footer))
    groups=[]
    for i in range(meta.num_row_groups):
        rg=meta.row_group(i);starts=[];ends=[]
        for j in range(rg.num_columns):
            c=rg.column(j);starts.append(min(o for o in [c.dictionary_page_offset,c.data_page_offset] if o is not None and o>=4));ends.append(starts[-1]+c.total_compressed_size)
        groups.append({'index':i,'rows':rg.num_rows,'decoded_declared':rg.total_byte_size,'start':min(starts),'end':max(ends)})
    eligible=[g for g in groups if g['end']-g['start']<=10*1024*1024 and g['decoded_declared']<=64*1024*1024 and g['rows']<=100000]
    summary={'source_url':url,'source_object_bytes':size,'source_full_sha256':None,'source_etag':etag,
        'release':candidates['release'],'row_groups':groups,'footer_sha256':hashlib.sha256(footer).hexdigest(),
        'license':'ODbL-1.0','attribution':candidates['attribution'],'kind':'real_public_official_divisions','production_data':False}
    (OUT/'sample-rowgroups.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    if not eligible:raise RuntimeError('no_bounded_rowgroup:parent_object_not_downloaded')
    selected=min(eligible,key=lambda g:g['end']-g['start'])
    payload_path=fetch(url,'sample-rowgroup',limit=10*1024*1024,byte_range=(selected['start'],selected['end']-1),if_match=etag)
    raw=OfflineRanges(size,[(0,b'PAR1'),(footer_start,footer),(selected['start'],payload_path.read_bytes())])
    table=pq.ParquetFile(raw,pre_buffer=False).read_row_group(selected['index'],use_threads=False)
    assert table.num_rows==selected['rows'] and b'geo' in table.schema.metadata
    path=SCRATCH/'real-public-divisions.parquet';pq.write_table(table,path,row_group_size=1024)
    summary.update(sample_path=str(path.relative_to(SCRATCH.parents[1])),selected_row_group=selected,
        sample_bytes=path.stat().st_size,sample_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
        rows=table.num_rows,schema=str(table.schema),geo=json.loads(table.schema.metadata[b'geo']),
        sample_note='Real rows from one complete official row group, re-encoded offline with original schema metadata. Not an unchanged full object and not a production dataset.')
    (OUT/'real-sample.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    print(json.dumps({k:v for k,v in summary.items() if k not in ['schema','row_groups']},ensure_ascii=False,indent=2))

if __name__=='__main__':main()
