"""Trusted offline integration cases, isolated candidate Python only.

A-locator = unmodified production byte-admission/row-group reader.
A-dataset = existing PyArrow Dataset primitive, not a claim of complete
           production Provider compatibility on administrative division data.
B = exact official public Reader function chain with local I/O seam.
C = explicitly adapted source primitives from reused.py.
"""
from pathlib import Path
import sys
from sandbox import ROOT,SCRATCH,OUT,EVENTS,install,local
install()
# Read existing project validation dependencies without installing or upgrading
# either environment. Candidate Arrow is already ahead on this process sys.path.
sys.path += [str(ROOT/'src'),str(ROOT/'.venv/Lib/site-packages')]
import ast
import hashlib
import json
import os
import platform
import statistics
import time
import unittest
from decimal import Decimal
from unittest.mock import patch
import xml.etree.ElementTree as ET
import pyarrow as pa
import pyarrow.dataset as ds
import pyarrow.parquet as pq
import official
import reused

# urllib3 otherwise probes IPv6 by bind(::1) during requests import. Suppress
# only that optional local capability probe; the network audit is not relaxed.
# This does not exercise the production HTTP stack and is recorded as an I/O
# dependency seam. No response or data is mocked.
with patch('socket.has_ipv6',False):
    import verdantrock_leads.providers
    import verdantrock_leads.multi_source.overture_controlled.local_locator

assert pa.__version__=='26.0.1'
assert Path(sys.prefix).resolve()==(ROOT/'.pytest-tmp/oss-01-2-r2/env-fixed').resolve()
FIXED=ROOT/'.pytest-tmp/oss-01-2-r2'
REAL=FIXED/'real-public-divisions.parquet'
SMALL=SCRATCH/'real-divisions-512.parquet'
BOUND=SCRATCH/'boundaries.parquet'
STRESS=SCRATCH/'stress-100000.parquet'
COLS=['id','bbox','names']
BBOX=(103.7,1.2,103.9,1.5)
CASES=[]
RUN_DIR=OUT/'runs'/os.environ.get('R30402_RUN','manual')
RUN_DIR.mkdir(parents=True,exist_ok=True)

def dump(name,obj):
    (RUN_DIR/name).write_text(json.dumps(obj,ensure_ascii=False,indent=2,default=str)+'\n',encoding='utf-8')
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def digest(rows):
    def norm(v):
        if isinstance(v,bytes):return {'binary':v.hex()}
        if isinstance(v,dict):return {k:norm(x) for k,x in v.items()}
        if isinstance(v,list):return [norm(x) for x in v]
        return v
    return hashlib.sha256(json.dumps(norm(rows),sort_keys=True,ensure_ascii=False,default=str).encode()).hexdigest()
def dataset(path):return ds.dataset(str(local(path)),format='parquet')
def table_c(path,bbox=None,columns=None,**kw):
    d=dataset(path)
    return reused.local_reader(d,columns=columns or d.schema.names,bbox=bbox,**kw).read_all()
def table_b(path,bbox=None):return official.reader(dataset(path),bbox=bbox).read_all()
def table_a(path,bbox=None,columns=None,batch_size=64):
    d=dataset(path)
    return d.scanner(columns=columns,filter=reused.bbox_filter(bbox),batch_size=batch_size,
                     use_threads=False,batch_readahead=1,fragment_readahead=1).to_table()
def locator(path,bbox=(-180,-90,180,90),**kw):
    from verdantrock_leads.multi_source.overture_controlled.local_locator import VerifiedRegionalParquet,select_local_records
    p=local(path);raw=p.read_bytes();release='2026-10-21.0'
    # A local-only host fixture manifest. No real source admission, no requests.
    asset=VerifiedRegionalParquet(asset_id='r30402-offline-comparison',release=release,
        official_url=f'https://overturemaps-us-west-2.s3.amazonaws.com/release/{release}/theme=places/type=place/part-offline.parquet',
        sha256=sha(p),byte_size=len(raw),country_code='SG',region_bbox=(-180,-90,180,90),synthetic=True)
    return select_local_records(asset,raw,bbox=bbox,max_records=1000,max_decoded_bytes=128*1024*1024,**kw)
def attempt(fn):
    try:
        v=fn();return dict(status='RETURNED',value=v)
    except Exception as e:return dict(status='REJECTED',error=type(e).__name__+':'+str(e)[:350])
def parity(a,b,c):
    rows=[x.select(COLS).to_pylist() if isinstance(x,pa.Table) else x for x in [a,b,c]]
    assert rows[0]==rows[1]==rows[2]
    return dict(rows=len(rows[0]),digest=digest(rows[0]),parity='MATCH')
def case(i,title,fn):
    start=time.perf_counter()
    try:row=dict(id=i,title=title,status='PASS',evidence=fn())
    except BaseException as e:row=dict(id=i,title=title,status='FAIL',error=type(e).__name__+':'+str(e))
    row['seconds']=time.perf_counter()-start
    CASES.append(row)
    dump('case-progress.json',dict(cases=CASES,guard_events=EVENTS))
    print(i,row['status'],row.get('error',''),flush=True)

def prepare():
    SCRATCH.mkdir(parents=True,exist_ok=True)
    for p in [SMALL,BOUND,STRESS]:
        if p.exists():raise FileExistsError('Use a new task scratch directory; do not overwrite fixtures')
    real=pq.read_table(REAL)
    assert real.num_rows==11553
    # Derived official administrative rows, not enterprise Places data. Same
    # derived file is used in every A/B/C comparison, with explicit provenance.
    pq.write_table(real.select(['id','bbox','names','geometry']).slice(0,512),SMALL,row_group_size=16)
    base=pq.read_table(FIXED/'synthetic-places.parquet')
    template=base.to_pylist()[0]
    rows=[]
    for i,(x,y) in enumerate([(0,0),(1,1),(10,10)]):
        row=dict(template);row.update(id=f'boundary-{i}',bbox=dict(xmin=x,ymin=y,xmax=x,ymax=y))
        rows.append(row)
    # Use the existing fixture schema, plus genuine WKB from the trusted real
    # sample if the synthetic base has no geometry column.
    t=pa.Table.from_pylist(rows,schema=base.schema)
    if 'geometry' not in t.schema.names:t=t.append_column('geometry',pa.array([None]*3,type=pa.binary()))
    if not t.schema.metadata or b'geo' not in t.schema.metadata:
        t=t.replace_schema_metadata({b'geo':real.schema.metadata[b'geo'],b'source_version':b'SYNTHETIC-boundaries'})
    pq.write_table(t,BOUND,row_group_size=1)
    # A bounded synthetic file larger than the original locator's 2 MiB scope.
    # This is a batch primitive stress profile, not relaxed business admission.
    big=pa.concat_tables([t]*33334).slice(0,100000)
    pq.write_table(big,STRESS,row_group_size=512,compression='NONE',use_dictionary=False)
    assert STRESS.stat().st_size<32*1024*1024
    manifest=[]
    for p in [REAL,FIXED/'synthetic-places.parquet',FIXED/'synthetic-full-places.parquet',SMALL,BOUND,STRESS]:
        q=pq.ParquetFile(p)
        manifest.append(dict(path=str(p.relative_to(ROOT)),sha256=sha(p),bytes=p.stat().st_size,
            rows=q.metadata.num_rows,row_groups=q.metadata.num_row_groups,schema=str(q.schema_arrow),
            geo=json.loads(q.schema_arrow.metadata[b'geo']) if q.schema_arrow.metadata and b'geo' in q.schema_arrow.metadata else None,
            kind='real public re-encoded administrative data' if p in [REAL,SMALL] else 'synthetic',
            production_data=False))
    dump('dataset-manifest.json',dict(inputs=manifest,original_source_manifest='docs/oss/evidence/oss_01_2_r1/real-sample.json',
        real_data_licence='ODbL-1.0 as frozen in original sample evidence; no new download',
        notes='512 subset keeps exact selected values, same derived file for A/B/C; not full Places schema verification'))
    return manifest

def run_tests():
    def sources():
        tree=json.loads((OUT/'upstream/tree.json').read_text('utf-8'))['response']['tree']
        details=[]
        for name in ['core.py','models.py','writers.py']:
            p=Path(__file__).parent/'upstream/overturemaps'/name
            raw=p.read_bytes();blob=hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()
            assert blob==next(x['sha'] for x in tree if x['path']=='overturemaps/'+name)
            installed=FIXED/'env-fixed/Lib/site-packages/overturemaps'/name
            assert sha(p)==sha(installed)
            details.append(dict(file=name,sha256=sha(p),git_blob=blob,installed_copy_matches=True))
        return details
    case('INT-01','Pinned official source identity and installed source match',sources)
    case('INT-02','Actual production locator / official / adapted reader on real512',
         lambda:parity(locator(SMALL)['records'],table_b(SMALL),table_c(SMALL,columns=COLS,batch_size=1)))
    def boundary():
        a=locator(BOUND,bbox=(0,0,10,10))['records'];b=table_b(BOUND,(0,0,10,10));c=table_c(BOUND,(0,0,10,10),COLS,batch_size=1)
        assert len(a)==3 and b.num_rows==1 and len(c)==3
        assert a==c.to_pylist()
        return dict(A_rows=3,B_rows=1,C_rows=3,parity='SEMANTIC_DIFFERENCE',reason='upstream strict bbox; project inclusive')
    case('INT-03','Strict versus inclusive boundaries are not silently equated',boundary)
    def full_real():
        a=table_a(REAL);b=table_b(REAL);c=table_c(REAL,batch_size=64)
        assert a.to_pylist()==b.to_pylist()==c.to_pylist()
        assert a.schema.metadata==b.schema.metadata==c.schema.metadata
        rejected=attempt(lambda:locator(REAL));assert rejected['status']=='REJECTED'
        return dict(rows=a.num_rows,digest=digest(a.to_pylist()),wkb_and_nested_values_exact=True,
            source_and_geo_metadata_exact=True,A_scope='existing Dataset API primitive; not full Provider',
            original_locator=rejected,parity='MATCH for Dataset primitive; full locator NOT COMPARABLE (>2MiB)')
    case('INT-04','Full real divisions, exact WKB and nested fields; admission scope preserved',full_real)
    def projection():
        b=official.reader(dataset(SMALL));c=reused.local_reader(dataset(SMALL),columns=COLS,batch_size=1)
        bs=list(b);cs=list(c)
        assert b.schema.names==['id','bbox','names','geometry'] and c.schema.names==COLS
        assert all(x.num_rows<=1 for x in cs)
        assert pa.Table.from_batches(bs).select(COLS).to_pylist()==pa.Table.from_batches(cs).to_pylist()
        return dict(B_columns=b.schema.names,C_columns=c.schema.names,B_batch_max=max(x.num_rows for x in bs),
            C_batch_max=max(x.num_rows for x in cs),B_decoded_bytes=sum(x.nbytes for x in bs),C_decoded_bytes=sum(x.nbytes for x in cs),
            parity='VALUES_MATCH; B projection/batch configuration NOT COMPARABLE')
    case('INT-05','Projection and batching differences measured explicitly',projection)
    def nulls():
        t=pq.read_table(BOUND);rows=t.to_pylist();rows[1]['bbox']=None;rows[2]['names']=None
        p=SCRATCH/'nulls.parquet';pq.write_table(pa.Table.from_pylist(rows,schema=t.schema),p,row_group_size=1)
        a=attempt(lambda:locator(p,bbox=(0,0,10,10)))
        b=table_b(p,(0,0,10,10));c=table_c(p,(0,0,10,10),COLS)
        assert a['status']=='REJECTED' and c.num_rows==2 and b.num_rows==0
        return dict(A=a,B_rows=b.num_rows,C_rows=c.num_rows,parity='SEMANTIC_DIFFERENCE',
            reason='A rejects bad bbox atomically; Dataset filters omit NULL comparisons; strict edge exclusion also differs')
    case('INT-06','NULL/error policy differences block a drop-in locator replacement',nulls)
    def precision():
        t=pq.read_table(BOUND).append_column('large',pa.array([2**63-2]*3,pa.int64())).append_column('precise',
            pa.array([Decimal('12345678901234567890.123456789012')]*3,pa.decimal128(38,12)))
        p=SCRATCH/'precision.parquet';pq.write_table(t,p)
        a=table_a(p);b=table_b(p);c=table_c(p)
        assert a.to_pylist()==b.to_pylist()==c.to_pylist()
        return dict(int64=a['large'][0].as_py(),decimal=str(c['precise'][0].as_py()),parity='MATCH; A Dataset primitive')
    case('INT-07','int64/decimal128 and NULL geometry precision',precision)
    def missing():
        p=SCRATCH/'missing-names.parquet';pq.write_table(pq.read_table(BOUND).drop(['names']),p)
        a=attempt(lambda:locator(p));c=attempt(lambda:table_c(p,columns=COLS));b=table_b(p)
        assert a['status']==c['status']=='REJECTED' and b.num_rows==3
        return dict(A=a,C=c,B_rows=3,parity='A/C reject required field; B has no application contract')
    case('INT-08','Missing required field is not hidden by upstream success',missing)
    def mixed():
        p=SCRATCH/'bad-id.parquet';t=pq.read_table(BOUND);t=t.set_column(0,'id',pa.array([1,2,3],type=pa.int64()));pq.write_table(t,p)
        errors={}
        for name in ['A','B','C']:
            def read():
                d=ds.dataset([str(local(p)),str(local(BOUND))],format='parquet')
                if name=='A':return d.to_table()
                if name=='B':return official.reader(d).read_all()
                return reused.local_reader(d,columns=d.schema.names).read_all()
            errors[name]=attempt(read)
            assert errors[name]['status']=='REJECTED'
        return dict(results=errors,parity='ALL_REJECT incompatible fragment casts')
    case('INT-09','Incompatible multi-file schemas reject lazily decoded casts',mixed)
    def corrupted():
        p=SCRATCH/'corrupt.parquet';p.write_bytes(b'PAR1brokenPAR1')
        states={n:attempt(fn) for n,fn in [('A',lambda:locator(p)),('B',lambda:table_b(p)),('C',lambda:table_c(p))]}
        assert all(x['status']=='REJECTED' for x in states.values())
        return states
    case('INT-10','Corrupt Parquet errors propagate with no fallback network',corrupted)
    def budget():
        from verdantrock_leads.multi_source.overture_controlled.local_locator import LocatorError
        a=attempt(lambda:locator(BOUND,max_scanned=1))
        c=attempt(lambda:table_c(BOUND,columns=COLS,batch_size=1,max_decoded_bytes=1))
        assert a['status']=='REJECTED'
        assert c['status']=='REJECTED'
        b=table_b(BOUND)
        return dict(A_scan_preflight=a,C_post_decode_budget=c,B_rows=b.num_rows,
            parity='NOT_EQUIVALENT_SAFETY',note='C batch byte guard is not A pre-decode expansion bound or atomic admission; B has no requested cap')
    case('INT-11','Resource guards have distinct scopes, not a false safety equivalence',budget)
    def provider():
        import verdantrock_leads.providers as prod
        p=FIXED/'synthetic-full-places.parquet';t=pq.read_table(p);rows=t.to_pylist()
        assert len(rows)>=2
        rows[0]['names']=None
        p2=SCRATCH/'raw-limit-before-mapping.parquet';pq.write_table(pa.Table.from_pylist(rows,schema=t.schema),p2)
        d=dataset(p2);expected='overturemaps-us-west-2/release/2026-10-21.0/theme=places/type=place/'
        def resolve(value,**kwargs):
            assert value==expected;return d
        with patch.object(prod.ds,'dataset',side_effect=resolve),patch.object(prod.fs,'S3FileSystem',return_value=None),\
             patch.object(prod.requests,'get',side_effect=AssertionError('network_forbidden')):
            adapter=prod.OvertureAdapter(release='2026-10-21.0')
            a=[x.model_dump(mode='json') for x in adapter.iter_places((-180,-90,180,90),'SG','Singapore',1,1,16)]
        raw=table_c(p2,(-180,-90,180,90),prod.PLACE_COLUMNS,batch_size=1,max_raw_records=1).to_pylist()
        c=[prod.adapt_overture(x,'2026-10-21.0','SG','Singapore') for x in raw];c=[x.model_dump(mode='json') for x in c if x is not None]
        assert a==c==[] and adapter.scanned_records==1
        return dict(A=a,C=c,raw_rows_seen=1,parity='MATCH with unchanged business mapper; limit before mapping')
    case('INT-12','Original Provider raw limit and mapper remain authoritative',provider)
    def multiple():
        paths=[str(SMALL),str(SMALL)];d=ds.dataset(paths,format='parquet')
        a=d.scanner(batch_size=64,use_threads=False,batch_readahead=1,fragment_readahead=1).to_table()
        b=official.reader(d).read_all();c=reused.local_reader(d,columns=d.schema.names,batch_size=64).read_all()
        assert a.to_pylist()==b.to_pylist()==c.to_pylist()
        return dict(rows=a.num_rows,fragments=2,digest=digest(a.to_pylist()),parity='MATCH')
    case('INT-13','Multi-file Dataset management without custom file scanner',multiple)
    def stress():
        d=dataset(STRESS);counts={};bytes_={};peaks={}
        readers={'A':d.scanner(batch_size=512,use_threads=False,batch_readahead=1,fragment_readahead=1).to_batches(),
                 'B':official.reader(d),'C':reused.local_reader(d,columns=d.schema.names,batch_size=512)}
        hashes={}
        for name,reader in readers.items():
            h=hashlib.sha256();n=b=mx=0
            for batch in reader:
                n+=batch.num_rows;b+=batch.nbytes;mx=max(mx,batch.num_rows)
                for value in batch.column('id').to_pylist():h.update(value.encode()+b'\n')
            counts[name]=n;bytes_[name]=b;peaks[name]=mx;hashes[name]=h.hexdigest()
        assert set(counts.values())=={100000} and len(set(hashes.values()))==1 and peaks['C']<=512
        rejected=attempt(lambda:locator(STRESS));assert rejected['status']=='REJECTED'
        return dict(rows=counts,decoded_bytes=bytes_,batch_max=peaks,digests=hashes,original_locator=rejected,
            file_bytes=STRESS.stat().st_size,parity='Dataset primitives MATCH; business locator rejects out-of-scope size')
    case('INT-14','100000-row uncompressed stress file streams in bounded batches',stress)
    def schema_metadata():
        s=pq.read_schema(SMALL);i=s.get_field_index('geometry')
        s=s.set(i,s.field(i).with_metadata({b'custom':b'keep',b'ARROW:extension:metadata':b'{"crs":null}'}))
        b=official.context()['geoarrow_schema_adapter'](s);c=reused.geoarrow_schema_adapter(s)
        assert b.field(i).metadata=={b'ARROW:extension:name':b'geoarrow.wkb'}
        assert c.field(i).metadata[b'custom']==b'keep'
        assert c.field(i).metadata[b'ARROW:extension:metadata']==b'{"crs":null}'
        return dict(B_field_metadata='replaced',C_field_metadata='preserved and augmented',parity='INTENTIONAL_ADAPTATION')
    case('INT-15','Upstream field-metadata replacement requires explicit adaptation',schema_metadata)
    def writers():
        t=pq.read_table(SMALL); ns=official.context()
        bpath=SCRATCH/'official-output.parquet';cpath=SCRATCH/'adapted-output.parquet'
        with ns['get_writer']('geoparquet',str(bpath),t.schema) as w:w.write_table(t)
        with pq.ParquetWriter(cpath,reused.geoparquet_output_schema(t.schema)) as w:w.write_table(t)
        b=pq.read_table(bpath);c=pq.read_table(cpath)
        assert b.to_pylist()==c.to_pylist()==t.to_pylist()
        bg=json.loads(b.schema.metadata[b'geo']);cg=json.loads(c.schema.metadata[b'geo'])
        assert bg==cg
        assert all('bbox' not in x for x in cg['columns'].values())
        if 'crs' in cg['columns']['geometry']:
            assert cg['columns']['geometry']['crs']==json.loads(t.schema.metadata[b'geo'])['columns']['geometry']['crs']
        return dict(rows=c.num_rows,geo_equal=True,wkb_exact=True,source_metadata_preserved=c.schema.metadata==b.schema.metadata,
            stale_extent_removed=True,parity='MATCH; no current production export path replaced')
    case('INT-16','Official/adapted GeoParquet writer round trip and CRS',writers)
    def network_guard():
        import socket,sqlite3
        start=len(EVENTS)
        for fn in [lambda:socket.getaddrinfo('localhost',80),lambda:sqlite3.connect(':memory:'),
                   lambda:(ROOT/'r30402-must-not-exist.tmp').write_text('blocked')]:
            observed=attempt(fn);assert observed['status']=='REJECTED' and 'offline_guard' in observed['error']
        assert not (ROOT/'r30402-must-not-exist.tmp').exists()
        observed=EVENTS[start:];del EVENTS[start:]
        return dict(expected_denials=observed,unexpected_runtime_events=list(EVENTS),writes_outside_scratch=False)
    case('INT-17','Runtime network/SQLite/write denial self-test',network_guard)
    def missing_geometry():
        s=pq.read_schema(BOUND);s=pa.schema([s.field(x) for x in s.names if x!='geometry'])
        b=attempt(lambda:official.context()['geoarrow_schema_adapter'](s));c=attempt(lambda:reused.geoarrow_schema_adapter(s))
        assert c['status']=='REJECTED'
        if b['status']=='RETURNED':b['value']=str(b['value'])
        return dict(B=b,C=c,parity='C makes required geometry identity explicit')
    case('INT-18','Missing geometry is not silently treated as a valid WKB schema',missing_geometry)
    dump('integration-results.json',dict(cases=CASES,unexpected_guard_events=EVENTS,
        runtime=dict(python=sys.version,platform='Windows '+str(sys.getwindowsversion()),arrow=pa.__version__,prefix=sys.prefix,
                     unused_modules_loaded={n:n in sys.modules for n in ['duckdb','pyfiglet','overturemaps.cli']}),
        original_ids_or_business_writes='NOT APPLICABLE: file-reading prototype; no new Run/Usage/Operation'))
    suite=ET.Element('testsuite',name='r30402-offline-integration',tests=str(len(CASES)),failures=str(sum(c['status']=='FAIL' for c in CASES)))
    for c in CASES:
        n=ET.SubElement(suite,'testcase',name=c['id'],time=str(c['seconds']))
        if c['status']=='FAIL':ET.SubElement(n,'failure').text=c['error']
    ET.ElementTree(suite).write(RUN_DIR/'integration-results.xml',encoding='utf-8',xml_declaration=True)
    return all(c['status']=='PASS' for c in CASES) and not EVENTS

def benchmark(engine,path,batch_size):
    d=dataset(path);start=time.perf_counter()
    if engine=='A':reader=d.scanner(columns=COLS,batch_size=batch_size,use_threads=False,batch_readahead=1,fragment_readahead=1).to_batches()
    elif engine=='A-locator':
        rows=locator(path)['records'];return dict(rows=len(rows),digest=digest(rows),scan_seconds=time.perf_counter()-start,
             effective=dict(columns=COLS,batch_size=1,predecode_guard=True),guard_events=EVENTS,**process_memory())
    elif engine=='B':reader=official.reader(d)
    else:reader=reused.local_reader(d,columns=COLS,batch_size=batch_size)
    rows=[];decoded=0;max_batch=0
    for batch in reader:
        decoded+=batch.nbytes;max_batch=max(max_batch,batch.num_rows)
        rows.extend(batch.select(COLS).to_pylist())
    return dict(rows=len(rows),digest=digest(rows),scan_seconds=time.perf_counter()-start,decoded_bytes=decoded,
        batch_max=max_batch,effective=dict(columns='ALL then result projection' if engine=='B' else COLS,
        batch_size='upstream default' if engine=='B' else batch_size,
        use_threads=engine=='B',batch_readahead=16 if engine=='B' else 1,fragment_readahead=4 if engine=='B' else 1,
        predecode_guard=False),guard_events=EVENTS,**process_memory())

def process_memory():
    """Query the actual reader process, not Windows venv's redirector parent."""
    import ctypes
    from ctypes import wintypes
    class Counters(ctypes.Structure):
        _fields_=[('cb',wintypes.DWORD),('PageFaultCount',wintypes.DWORD)]+[(name,ctypes.c_size_t) for name in [
            'PeakWorkingSetSize','WorkingSetSize','QuotaPeakPagedPoolUsage','QuotaPagedPoolUsage',
            'QuotaPeakNonPagedPoolUsage','QuotaNonPagedPoolUsage','PagefileUsage','PeakPagefileUsage']]
    kernel=ctypes.WinDLL('kernel32',use_last_error=True)
    psapi=ctypes.WinDLL('psapi',use_last_error=True)
    kernel.GetCurrentProcess.restype=wintypes.HANDLE
    psapi.GetProcessMemoryInfo.argtypes=[wintypes.HANDLE,ctypes.POINTER(Counters),wintypes.DWORD]
    psapi.GetProcessMemoryInfo.restype=wintypes.BOOL
    value=Counters();value.cb=ctypes.sizeof(value)
    if not psapi.GetProcessMemoryInfo(kernel.GetCurrentProcess(),ctypes.byref(value),value.cb):
        raise ctypes.WinError(ctypes.get_last_error())
    return dict(reader_pid=os.getpid(),peak_working_set_bytes=value.PeakWorkingSetSize,
        working_set_bytes=value.WorkingSetSize,memory_source='GetProcessMemoryInfo in actual reader process; includes imports and output materialisation')

if __name__=='__main__':
    mode=sys.argv[1]
    if mode=='prepare':prepare()
    elif mode=='units':
        import test_prototype
        tests=unittest.defaultTestLoader.loadTestsFromTestCase(test_prototype.PrototypeContract)
        ids=[t.id() for t in tests]
        result=unittest.TextTestRunner(verbosity=2).run(tests)
        failures={t.id():s for t,s in result.failures+result.errors}
        rows=[dict(id=f'UNIT-{i+1:02}',test=x,status='FAIL' if x in failures else 'PASS',error=failures.get(x)) for i,x in enumerate(ids)]
        dump('unit-results.json',dict(cases=rows,unique_tests=len(ids),guard_events=EVENTS))
        suite=ET.Element('testsuite',name='r30402-source-unit',tests=str(len(ids)),failures=str(len(failures)))
        for row in rows:
            n=ET.SubElement(suite,'testcase',name=row['id'])
            if row['status']=='FAIL':ET.SubElement(n,'failure').text=row['error']
        ET.ElementTree(suite).write(RUN_DIR/'unit-results.xml',encoding='utf-8',xml_declaration=True)
        raise SystemExit(0 if result.wasSuccessful() and not EVENTS else 1)
    elif mode=='suite':raise SystemExit(0 if run_tests() else 1)
    elif mode=='bench':print(json.dumps(benchmark(sys.argv[2],Path(sys.argv[3]),int(sys.argv[4])),default=str))
    elif mode=='crash':
        first=next(iter(reused.local_reader(dataset(REAL),columns=COLS,batch_size=64)))
        dump('controlled-read-exit.json',dict(rows_read=first.num_rows,input_sha256=sha(REAL),planned_exit=73))
        os._exit(73)
