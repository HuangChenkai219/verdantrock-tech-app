"""Sparse local file interface to PyArrow, with exact, whitelisted Range reads.

Metadata and selected column chunks are the only bytes fetched. Reads across gaps
return zero padding, so Arrow's initial footer read cannot fetch unrelated columns.
No Arrow filesystem, S3 URI, prefetcher or native remote reader is constructed.
"""
import io
import struct
from hashlib import sha256
import re

import pyarrow.parquet as pq

from ...providers import PLACE_DISCOVERY_COLUMNS
from . import TrialError


class RangeFile(io.RawIOBase):
    def __init__(self,http,asset):
        self.http,self.asset=http,asset;self.position=0;self.size=asset['size']
        self.cache=[];self.intervals=[]
        expected=http.campaign.snapshot()['state'].get('footer_sha256',{}).get(asset['url'],'')
        if not re.fullmatch('[a-f0-9]{64}',expected):raise TrialError('admission_required')
        magic=self._fetch(0,4)
        tail=self._fetch(self.size-8,self.size)
        if magic!=b'PAR1' or tail[4:]!=b'PAR1':raise TrialError('response_format')
        footer_size=struct.unpack('<I',tail[:4])[0]
        if not 0<footer_size<=min(2*1024**2,self.size-12):raise TrialError('schema_incompatible')
        start=self.size-8-footer_size
        footer=self._fetch(start,self.size-8)
        if sha256(footer).hexdigest()!=expected:raise TrialError('asset_changed')
        self.intervals=[(0,4),(start,self.size)]

    def _fetch(self,start,end):
        for offset,data in self.cache:
            if offset<=start and end<=offset+len(data):return data[start-offset:end-offset]
        data=self.http.get('range',self.asset['url'],byte_range=(start,end-1),asset=self.asset)
        if len(data)!=end-start:raise TrialError('range_invalid')
        self.cache.append((start,data))
        merged=[]
        for offset,part in sorted(self.cache,key=lambda item:item[0]):
            if merged and offset<=merged[-1][0]+len(merged[-1][1]):
                left,prior=merged[-1];overlap=left+len(prior)-offset
                merged[-1]=(left,prior+part[max(0,overlap):])
            else:merged.append((offset,part))
        self.cache=merged
        return data

    def readable(self):return True
    def seekable(self):return True
    def tell(self):return self.position
    def seek(self,offset,whence=0):
        target=offset if whence==0 else self.position+offset if whence==1 else self.size+offset if whence==2 else -1
        if target<0:raise TrialError('range_invalid')
        self.position=target;return target

    def read(self,n=-1):
        n=min(self.size-self.position,n) if n>=0 else self.size-self.position
        if n<=0:return b''
        if n>self.http.campaign.caps.max_response_bytes:raise TrialError('byte_limit')
        start=self.position;end=start+n;output=bytearray(n)
        for left,right in self.intervals:
            a,b=max(start,left),min(end,right)
            if a<b:output[a-start:b-start]=self._fetch(a,b)
        self.position=end;return bytes(output)

    def readinto(self,buffer):
        data=self.read(len(buffer));buffer[:len(data)]=data;return len(data)

    def select_group(self,metadata,index,remaining_decoded,remaining_scan):
        rowgroup=metadata.row_group(index)
        if rowgroup.num_rows>remaining_scan:raise TrialError('scan_limit')
        intervals=[];upper=0
        for i in range(rowgroup.num_columns):
            column=rowgroup.column(i)
            if column.path_in_schema.split('.')[0] not in PLACE_DISCOVERY_COLUMNS:continue
            start=min(x for x in (column.dictionary_page_offset,column.data_page_offset) if x is not None and x>=4)
            length=column.total_compressed_size
            if length<=0 or start+length>self.size-8:raise TrialError('schema_incompatible')
            # Pessimistic expansion bound, including repeated dictionary values.
            # Reject an unprovable group before decoding; never treat compressed
            # or uncompressed Parquet size alone as Arrow allocation size.
            if column.num_values<0 or column.total_uncompressed_size<0:raise TrialError('schema_incompatible')
            upper+=(column.num_values+1)*(column.total_uncompressed_size+128)+4096
            intervals.append((start,start+length))
        if upper>remaining_decoded:raise TrialError('row_group_too_large')
        merged=[]
        for start,end in sorted(intervals):
            if merged and start<=merged[-1][1]:merged[-1]=(merged[-1][0],max(end,merged[-1][1]))
            else:merged.append((start,end))
        # Coalesce ONLY physically adjacent selected chunks, never gaps containing
        # unselected fields. The controlled transport still accounts every range.
        for start,end in merged:self._fetch(start,end)
        self.intervals=sorted(set(self.intervals+intervals))
        return upper


def groups_in_bbox(metadata,bbox):
    """Only prune with complete, trustworthy numeric statistics; otherwise unknown."""
    w,s,e,n=bbox
    for index in range(metadata.num_row_groups):
        group=metadata.row_group(index);bounds={}
        for i in range(group.num_columns):
            column=group.column(i)
            if column.path_in_schema in {'bbox.xmin','bbox.xmax','bbox.ymin','bbox.ymax'}:
                stats=column.statistics
                if stats and stats.has_min_max:
                    bounds[column.path_in_schema]=(stats.min,stats.max)
        if len(bounds)==4 and (bounds['bbox.xmin'][0]>e or bounds['bbox.xmax'][1]<w
            or bounds['bbox.ymin'][0]>n or bounds['bbox.ymax'][1]<s):continue
        yield index


def batches(http,asset,bbox):
    remote=RangeFile(http,asset)
    # Metadata is now local/sparse. A string URL is never passed into PyArrow.
    file=pq.ParquetFile(remote,pre_buffer=False,memory_map=False,buffer_size=0)
    if set(PLACE_DISCOVERY_COLUMNS)-set(file.schema_arrow.names):raise TrialError('schema_incompatible')
    for group in range(file.metadata.num_row_groups):
        rowgroup=file.metadata.row_group(group)
        for i in range(rowgroup.num_columns):
            column=rowgroup.column(i)
            if column.path_in_schema.split('.')[0] not in PLACE_DISCOVERY_COLUMNS:
                if column.statistics and column.statistics.has_min_max:raise TrialError('rights_denied')
    for index in groups_in_bbox(file.metadata,bbox):
        state=http.campaign.snapshot()['state']
        remote.select_group(file.metadata,index,http.campaign.caps.max_decoded_bytes-state['decoded_bytes'],
            http.campaign.caps.max_scanned-state['scanned'])
        for batch in file.iter_batches(batch_size=1,row_groups=[index],columns=PLACE_DISCOVERY_COLUMNS,use_threads=False):
            state=http.campaign.snapshot()['state']
            if state['decoded_bytes']+batch.nbytes>http.campaign.caps.max_decoded_bytes:raise TrialError('decode_limit')
            if state['scanned']>=http.campaign.caps.max_scanned:raise TrialError('scan_limit')
            http.campaign.change(lambda con,status,s:s.update(decoded_bytes=s['decoded_bytes']+batch.nbytes,
                scanned=s['scanned']+batch.num_rows) and None)
            yield batch
            state=http.campaign.snapshot()['state']
            if state['scanned']>=http.campaign.caps.max_scanned:raise TrialError('scan_limit')
            if state['decoded_bytes']>=http.campaign.caps.max_decoded_bytes:raise TrialError('decode_limit')
