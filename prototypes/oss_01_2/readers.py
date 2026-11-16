"""OSS-01.2 disposable local-file readers. No provider/DB/Worker entry point.

Only this prototype can call these functions; they are not production adapters.
"""
from __future__ import annotations
import hashlib
import json
import math
from pathlib import Path, PureWindowsPath
import sys
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
SCRATCH = ROOT / '.pytest-tmp/oss-01-2'
FIXTURE = ROOT / 'src/verdantrock_leads/lead_collection/offline_fixtures/sg_overture.parquet'
COLUMNS = ['id','names','bbox']
RELEASE = '2026-09-23.1'
GUARD_EVENTS = []
_GUARD_INSTALLED = False

def safe_path(path):
    text=str(path)
    windows=PureWindowsPath(text)
    # Reject SMB, NT/device namespaces and drive-relative forms before any
    # resolve/stat. Native Windows path resolution is outside socket auditing.
    if ('://' in text or text.startswith(('\\','/')) or windows.drive.startswith('\\')
            or (windows.drive and not windows.is_absolute()) or '..' in windows.parts):
        raise ValueError('local_parquet_only')
    p=Path(path).resolve()
    if p.suffix != '.parquet' or (p != FIXTURE and not p.is_relative_to(SCRATCH)):
        raise ValueError('input_scope')
    if Path(path).is_symlink() or not p.is_file(): raise ValueError('input_scope')
    if p.stat().st_size > 2*1024*1024: raise ValueError('input_byte_limit')
    return p

def offline_guard():
    """Deny Python network/DB entry points. Native scans are local-file-only too."""
    global _GUARD_INSTALLED
    if _GUARD_INSTALLED:return
    def audit(event,args):
        if event in {'socket.connect','socket.connect_ex','socket.getaddrinfo',
                     'socket.bind','sqlite3.connect','subprocess.Popen'}:
            GUARD_EVENTS.append(event)
            raise RuntimeError('offline_guard:'+event)
    sys.addaudithook(audit);_GUARD_INSTALLED=True

def validate_bbox(bbox):
    w,s,e,n=bbox
    if not all(math.isfinite(v) for v in bbox) or not(-180<=w<=e<=180 and -90<=s<=n<=90):
        raise ValueError('invalid_bbox')
    return w,s,e,n

def original_local(path,bbox,limit=1000,max_decoded_bytes=128*1024*1024):
    from verdantrock_leads.multi_source.overture_controlled.local_locator import VerifiedRegionalParquet,select_local_records
    p=safe_path(path);raw=p.read_bytes()
    asset=VerifiedRegionalParquet(asset_id='oss-01-2-synthetic',release=RELEASE,
        official_url=f'https://overturemaps-us-west-2.s3.amazonaws.com/release/{RELEASE}/theme=places/type=place/part-oss-synthetic.parquet',
        sha256=hashlib.sha256(raw).hexdigest(),byte_size=len(raw),country_code='SG',
        region_bbox=(-180,-90,180,90),synthetic=True)
    return select_local_records(asset,raw,bbox=bbox,max_records=limit,max_scanned=10000,
                                max_decoded_bytes=max_decoded_bytes)['records']

def arrow_read(path,bbox,limit=1000,columns=COLUMNS,max_decoded_bytes=128*1024*1024,truncate=False):
    import pyarrow.dataset as ds
    import pyarrow.compute as pc
    p=safe_path(path);w,s,e,n=validate_bbox(bbox)
    dataset=ds.dataset(str(p),format='parquet')
    if set(columns)-set(dataset.schema.names): raise ValueError('schema_incompatible')
    f=(pc.field('bbox','xmin')<=e)&(pc.field('bbox','xmax')>=w)&(pc.field('bbox','ymin')<=n)&(pc.field('bbox','ymax')>=s)
    rows=[];decoded=0
    for batch in dataset.scanner(columns=columns,filter=f,batch_size=64,use_threads=False,batch_readahead=0,fragment_readahead=0).to_batches():
        decoded+=batch.nbytes
        if decoded>max_decoded_bytes:raise ValueError('decode_limit')
        for row in batch.to_pylist():
            if len(rows)>=limit:
                if truncate:return rows
                raise ValueError('record_limit')
            rows.append(row)
    return rows

def original_adapter(path,bbox,limit=1000,profile='legacy'):
    import pyarrow.dataset as ds
    from verdantrock_leads.providers import OvertureAdapter
    local=ds.dataset(str(safe_path(path)),format='parquet')
    expected=f'overturemaps-us-west-2/release/{RELEASE}/theme=places/type=place/'
    def resolver(value,**kwargs):
        if value!=expected:raise ValueError('unexpected_dataset')
        return local
    # Replace only network I/O seams. The production filter, limit, DTO mapper
    # and field validation are exercised unmodified, with a pinned release.
    with patch('verdantrock_leads.providers.fs.S3FileSystem',return_value=object()),\
         patch('verdantrock_leads.providers.ds.dataset',side_effect=resolver),\
         patch('verdantrock_leads.providers.requests.get',side_effect=AssertionError('no_network')):
        adapter=OvertureAdapter(release=RELEASE,profile=profile)
        return [r.model_dump(mode='json') for r in adapter.iter_places(bbox,'SG','Singapore',limit,64,16)]

def mapped(rows):
    from verdantrock_leads.providers import adapt_overture
    result=[]
    for row in rows:
        try:r=adapt_overture(row,RELEASE,'SG','Singapore')
        except (TypeError,ValueError,KeyError):continue
        if r is not None:result.append(r.model_dump(mode='json'))
    return result

def peak_memory():
    import ctypes
    from ctypes import wintypes
    class Counters(ctypes.Structure):
        _fields_=[('cb',wintypes.DWORD),('PageFaultCount',wintypes.DWORD)]+[(n,ctypes.c_size_t) for n in
            ['PeakWorkingSetSize','WorkingSetSize','QuotaPeakPagedPoolUsage','QuotaPagedPoolUsage',
             'QuotaPeakNonPagedPoolUsage','QuotaNonPagedPoolUsage','PagefileUsage','PeakPagefileUsage']]
    counters=Counters();counters.cb=ctypes.sizeof(counters)
    kernel=ctypes.WinDLL('kernel32',use_last_error=True);kernel.GetCurrentProcess.restype=wintypes.HANDLE
    psapi=ctypes.WinDLL('psapi',use_last_error=True)
    psapi.GetProcessMemoryInfo.argtypes=[wintypes.HANDLE,ctypes.POINTER(Counters),wintypes.DWORD]
    if not psapi.GetProcessMemoryInfo(kernel.GetCurrentProcess(),ctypes.byref(counters),counters.cb):
        raise ctypes.WinError(ctypes.get_last_error())
    return {'peak_working_set_bytes':counters.PeakWorkingSetSize,'working_set_bytes':counters.WorkingSetSize,
            'peak_private_commit_bytes':counters.PeakPagefileUsage}

if __name__=='__main__':
    import time
    sys.path.insert(0,str(ROOT/'src'))
    import pyarrow
    # Common import warmup is excluded from scan time, included in process wall/RSS.
    from verdantrock_leads.multi_source.overture_controlled.local_locator import select_local_records
    request=json.loads(sys.argv[1]);offline_guard();start=time.perf_counter()
    rows=(original_local if request['engine']=='original' else arrow_read)(request['path'],request['bbox'])
    elapsed=time.perf_counter()-start
    print(json.dumps({'rows':rows,'scan_seconds':elapsed,'memory':peak_memory(),
                      'python':sys.version,'pyarrow':pyarrow.__version__,'guard_events':GUARD_EVENTS},ensure_ascii=False))
