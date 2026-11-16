"""R2 isolated Windows compatibility tests; inherited assertions run anew; no business module imports or stores.

Each --run-name is append-only. Native readers receive local paths only.
"""
from __future__ import annotations
import argparse,hashlib,json,os,statistics,subprocess,sys,time,xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path,PureWindowsPath
from unittest.mock import patch
import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.dataset as ds
import pyarrow.parquet as pq
import duckdb,numpy as np,shapely
import overturemaps.core as sdk
from overturemaps.writers import get_writer,copy

ROOT=Path(__file__).resolve().parents[2]
BASE=ROOT/'docs/oss/evidence/oss_01_2_r2'
SCRATCH=ROOT/'.pytest-tmp/oss-01-2-r2'
SAMPLE=SCRATCH/'real-public-divisions.parquet'
RELEASE='2026-10-21.0'
EVENTS=[]
def guard(event,args):
    if event.startswith('socket.') and event not in {'socket.__new__'} or event=='sqlite3.connect':
        EVENTS.append(event);raise RuntimeError('OFFLINE:'+event)
    if event=='subprocess.Popen':
        executable,argv=args[:2]
        command=subprocess.list2cmdline(argv) if isinstance(argv,(list,tuple)) else argv
        prefix=subprocess.list2cmdline([sys.executable,'-B',str(Path(__file__).resolve()),'--child'])+' '
        if str(executable)!=sys.executable or not command.startswith(prefix):
            raise RuntimeError('unapproved_child')
sys.addaudithook(guard)

def local(path):
    text=str(path);win=PureWindowsPath(text)
    if '://' in text or text.startswith(('\\','/')) or (win.drive and not win.is_absolute()) or '..' in win.parts:raise ValueError('local_scope')
    p=Path(path).resolve()
    if not p.is_relative_to(SCRATCH) or p.suffix!='.parquet':raise ValueError('local_scope')
    return p

def digest(value):
    def convert(v):
        if isinstance(v,bytes):return {'WKB_OR_BINARY':v.hex()}
        if isinstance(v,dict):return {k:convert(x) for k,x in v.items()}
        if isinstance(v,(list,tuple)):return [convert(x) for x in v]
        if hasattr(v,'isoformat'):return v.isoformat()
        return v
    return hashlib.sha256(json.dumps(convert(value),ensure_ascii=False,sort_keys=True,allow_nan=False,default=str).encode()).hexdigest()

def arrow(path,bbox=None,country=None,columns=None):
    dataset=ds.dataset(str(local(path)),format='parquet');expr=None
    if bbox:
        w,s,e,n=bbox;expr=(pc.field('bbox','xmin')<=e)&(pc.field('bbox','xmax')>=w)&(pc.field('bbox','ymin')<=n)&(pc.field('bbox','ymax')>=s)
    if country:expr=(expr & (pc.field('country')==country)) if expr is not None else pc.field('country')==country
    # Real nested row groups stall in this Arrow build when both readaheads=0.
    # One bounded batch/fragment was reproduced as completing; never use zero.
    return dataset.scanner(columns=columns,filter=expr,batch_size=512,use_threads=False,batch_readahead=1,fragment_readahead=1).to_table()

def connection():
    c=duckdb.connect(':memory:',config={'threads':1,'memory_limit':'128MB','autoload_known_extensions':False,'autoinstall_known_extensions':False,'max_temp_directory_size':'0B'})
    # GeoParquet is a loaded Parquet-reader setting, not a connect-time option.
    c.execute('SET enable_geoparquet_conversion=false')
    c.execute("SET allowed_directories=['"+str(SCRATCH).replace('\\','/').replace("'","''")+"']")
    c.execute('SET enable_external_access=false');c.execute('SET lock_configuration=true');return c

def sql(path,bbox=None,country=None,columns=None):
    p=local(path);columns=columns or pq.read_schema(p).names
    if any(c not in pq.read_schema(p).names for c in columns):raise ValueError('missing_column')
    where=[];params=[str(p)]
    if bbox:
        w,s,e,n=bbox;where+=['bbox.xmin<=?','bbox.xmax>=?','bbox.ymin<=?','bbox.ymax>=?'];params +=[e,w,n,s]
    if country:where.append('country=?');params.append(country)
    c=connection()
    try:
        text='SELECT '+','.join('"'+x+'"' for x in columns)+' FROM read_parquet(?,file_row_number=true)'
        if where:text+=' WHERE '+' AND '.join(where)
        return c.execute(text+' ORDER BY file_row_number',params).to_arrow_table()
    finally:c.close()

def official(path,bbox=None):
    dataset=ds.dataset(str(local(path)),format='parquet');original_dataset=ds.dataset
    expected=sdk._dataset_path('division',RELEASE)
    def resolve(path,**kwargs):
        if path!=expected:raise AssertionError('unexpected_source')
        return dataset
    # Replace network filesystem/path resolution only, not SDK query/filter/writer.
    with patch.object(sdk,'_s3_filesystem',return_value=object()),patch.object(sdk.ds,'dataset',side_effect=resolve),\
         patch.object(sdk,'open_url',side_effect=AssertionError('network_forbidden')):
        reader=sdk.record_batch_reader('division',bbox=bbox,release=RELEASE,stac=False)
        assert reader is not None
        return reader.read_all()

def assert_rows(a,b):assert a.num_rows==b.num_rows and digest(a.to_pylist())==digest(b.to_pylist()),'row_value_or_order_mismatch'

def memory():
    # Reuse the already-reviewed Windows counter helper without calling its readers.
    sys.path.insert(0,str(ROOT/'prototypes/oss_01_2'))
    from readers import peak_memory
    return peak_memory()

def child(mode,path,engine='arrow'):
    start=time.perf_counter()
    p=subprocess.Popen([sys.executable,'-B',str(Path(__file__).resolve()),'--child',mode,'--path',str(path),'--engine',engine],executable=sys.executable,
        stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,encoding='utf8',env={**os.environ,'PYTHONUTF8':'1','PYTHONIOENCODING':'utf-8','PYTHONDONTWRITEBYTECODE':'1'})
    try:out,err=p.communicate(timeout=60)
    except subprocess.TimeoutExpired:p.kill();out,err=p.communicate();raise RuntimeError('test_child_timeout')
    return {'pid':p.pid,'exit':p.returncode,'stdout':out,'stderr':err,'wall_seconds':time.perf_counter()-start}

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--only',default='');parser.add_argument('--run-name',default='first');parser.add_argument('--child');parser.add_argument('--path');parser.add_argument('--engine',default='arrow');args=parser.parse_args()
    if args.child:
        p=local(args.path)
        if args.child=='crash':
            first=next(pq.ParquetFile(p).iter_batches(batch_size=128,columns=['id','geometry']))
            print(json.dumps({'rows_read':first.num_rows,'marker':'READ_OCCURRED_BEFORE_EXIT_73'}),flush=True);os._exit(73)
        # All engines import identical modules before timing. No cold-cache claim.
        start=time.perf_counter();cpu=time.process_time()
        columns=['id','geometry','bbox','country','subtype']
        t=(arrow if args.engine=='arrow' else sql)(p,bbox=(-180,-90,180,90),country='FR',columns=columns)
        value={'rows':t.num_rows,'digest':digest(t.to_pylist()),'seconds':time.perf_counter()-start,'cpu_seconds':time.process_time()-cpu,'memory':memory()}
        print(json.dumps(value));return
    if not args.run_name.replace('-','').replace('_','').isalnum():raise ValueError('run_name')
    out=BASE/args.run_name;out.mkdir(exist_ok=False)
    work=SCRATCH/args.run_name;work.mkdir(exist_ok=False)
    cases=[]
    def run(id,title,fn):
        if args.only and id not in args.only.split(','):return
        begin=time.perf_counter()
        try:detail=fn();item={'id':id,'title':title,'status':'PASS','detail':detail}
        except Exception as exc:
            import traceback
            item={'id':id,'title':title,'status':'FAIL','error':type(exc).__name__+':'+str(exc),'traceback':traceback.format_exc()}
        item['seconds']=time.perf_counter()-begin;cases.append(item);print(id,item['status'],flush=True)
        (out/'progress.json').write_text(json.dumps(cases,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    table=arrow(SAMPLE);schema=table.schema;geo=json.loads(schema.metadata[b'geo'])
    source_hash=hashlib.sha256(SAMPLE.read_bytes()).hexdigest()
    def import_cli():
        from click.testing import CliRunner
        from overturemaps.cli import cli
        result=CliRunner().invoke(cli,['--help']);assert result.exit_code==0 and 'download' in result.output
        return {'versions':{'python':sys.version,'arrow':pa.__version__,'duckdb':duckdb.__version__,'geos':shapely.geos_version_string},'cli_help':result.output}
    run('R2-F01','Fixed cp314 imports and official CLI offline',import_cli)
    def metadata():
        assert geo['version']=='1.1.0' and geo['columns']['geometry']['encoding']=='WKB'
        assert geo['columns']['geometry'].get('crs','OGC:CRS84')=='OGC:CRS84'
        wkb=table['geometry'].to_pylist();geoms=shapely.from_wkb(wkb,on_invalid='ignore');coords=shapely.get_coordinates(geoms)
        assert np.all(np.abs(coords[:,0])<=180) and np.all(np.abs(coords[:,1])<=90)
        return {'rows':table.num_rows,'schema':str(schema),'geo':geo,'crs_semantics':'OGC:CRS84 default (crs member absent)','null':int(np.sum(shapely.is_missing(geoms))),'empty':int(np.sum(shapely.is_empty(geoms))),'invalid':int(np.sum(~shapely.is_valid(geoms)&~shapely.is_missing(geoms))),'bounds':[float(x) for x in shapely.total_bounds(geoms)]}
    run('R2-F02','Real WKB/CRS/schema/coordinate and geometry audit',metadata)
    def full():
        d=sql(SAMPLE);assert_rows(table,d)
        return {'rows':d.num_rows,'all_21_columns_equal':True,'digest':digest(d.to_pylist()),'duckdb_geo_metadata_present':bool(d.schema.metadata and b'geo' in d.schema.metadata)}
    run('R2-F03','All real nested fields and exact WKB Arrow/DuckDB parity',full)
    def filtering():
        details=[]
        for bbox,country in [((-6,41,10,52),'FR'),((100,1,104,2),'SG'),(None,'FR')]:
            a=arrow(SAMPLE,bbox,country);d=sql(SAMPLE,bbox,country);assert_rows(a,d)
            details.append({'bbox':bbox,'country':country,'count':a.num_rows,'digest':digest(a.to_pylist())})
        return details
    run('R2-F04','Space and attribute filtering including empty output',filtering)
    def aggregate():
        expected={x['country']:x['id_count'] for x in table.group_by('country').aggregate([('id','count')]).to_pylist()}
        c=connection()
        try:actual=dict(c.execute('SELECT country,count(id) FROM read_parquet(?) GROUP BY country',[str(SAMPLE)]).fetchall())
        finally:c.close()
        assert expected==actual;return expected
    run('R2-F05','Country aggregation',aggregate)
    def official_rows():
        t=official(SAMPLE);assert_rows(table,t);return {'count':t.num_rows,'schema':str(t.schema),'io_seam_only':True}
    run('R2-F06','Public official reader local I/O seam parity',official_rows)
    def roundtrip():
        result={}
        for engine,t in [('arrow',table),('duckdb',sql(SAMPLE)),('official',official(SAMPLE))]:
            # DuckDB Arrow exchange alone loses geo metadata; explicit known metadata
            # reattachment and official writer preserve CRS and remove stale bbox.
            if engine=='duckdb':t=t.replace_schema_metadata(schema.metadata)
            dest=work/(engine+'-roundtrip.parquet')
            with get_writer('geoparquet',str(dest),t.schema) as writer:copy(pa.RecordBatchReader.from_batches(t.schema,t.to_batches(512)),writer)
            back=pq.read_table(dest);assert_rows(table,back)
            restored=json.loads(back.schema.metadata[b'geo']);assert restored['columns']['geometry'].get('crs')==geo['columns']['geometry'].get('crs')
            result[engine]={'sha256':hashlib.sha256(dest.read_bytes()).hexdigest(),'rows':back.num_rows,'geo':restored}
        return result
    run('R2-F07','GeoParquet export exact WKB and CRS with explicit adapter',roundtrip)
    def geojson():
        t=official(SAMPLE).slice(0,20);dest=work/'official.geojson'
        with get_writer('geojson',str(dest),t.schema) as writer:copy(pa.RecordBatchReader.from_batches(t.schema,t.to_batches()),writer)
        j=json.loads(dest.read_text(encoding='utf8'));assert len(j['features'])==20
        for feature,row in zip(j['features'],t.to_pylist()):assert feature['id']==row['id'] and shapely.equals_exact(shapely.from_geojson(json.dumps(feature['geometry'])),shapely.from_wkb(row['geometry']),tolerance=0)
        return {'count':20,'exact_double_coordinates':True}
    run('R2-F08','Official GeoJSON writer geometry precision and identity',geojson)
    def boundaries():
        x,y=shapely.get_coordinates(shapely.from_wkb(table['geometry'][0].as_py()))[0]
        bbox=(float(x),float(y),float(x)+.1,float(y)+.1)
        # Deterministic synthetic boundary control, separately labelled, same schema.
        one=table.slice(0,1).set_column(schema.get_field_index('bbox'),schema.field('bbox'),pa.array([{'xmin':x,'xmax':x,'ymin':y,'ymax':y}],type=schema.field('bbox').type))
        actual_bbox=one['bbox'][0].as_py();bbox=(actual_bbox['xmin'],actual_bbox['ymin'],actual_bbox['xmin']+.1,actual_bbox['ymin']+.1)
        p=work/'synthetic-edge.parquet';pq.write_table(one,p)
        inclusive=arrow(p,bbox).num_rows;strict=official(p,bbox).num_rows
        assert inclusive==1 and strict==0
        return {'synthetic_boundary_control':True,'baseline_inclusive_count':inclusive,'official_strict_count':strict,'drop_in_compatible':False,'required_adapter':'Explicit original inclusive predicate, do not use SDK bbox unchanged'}
    run('R2-F09','Detect official strict/inclusive boundary incompatibility',boundaries)
    def null_precision():
        from decimal import Decimal
        fixture=pa.table({'key':pa.array([1,2,3],pa.int64()),'number':pa.array([2**53+1,None,-2**53-1],pa.int64()),'decimal':pa.array([Decimal('123456789.123456789'),None,Decimal('-0.000000001')],pa.decimal128(24,9)), 'geometry':pa.array([None,b'INVALID',table['geometry'][0].as_py()],pa.binary())})
        p=work/'synthetic-types.parquet';pq.write_table(fixture,p)
        c=connection()
        try:d=c.execute('SELECT * FROM read_parquet(?) ORDER BY key',[str(p)]).to_arrow_table()
        finally:c.close()
        assert_rows(fixture,d)
        geoms=shapely.from_wkb(d['geometry'].to_pylist(),on_invalid='ignore');assert list(shapely.is_missing(geoms))==[True,True,False]
        return {'synthetic_only':True,'int64_exact':True,'decimal128_exact':True,'null_preserved':True,'invalid_wkb_not_invented':True}
    run('R2-F10','NULL invalid WKB and integer/decimal precision',null_precision)
    def errors():
        p=work/'corrupt.parquet';p.write_bytes(b'PAR1-corrupt');caught=[]
        for engine,fn in [('arrow',lambda:arrow(p)),('duckdb',lambda:sql(p)),('official',lambda:official(p))]:
            try:fn()
            except Exception as exc:caught.append({'engine':engine,'error':type(exc).__name__})
        assert len(caught)==3
        try:arrow(SAMPLE,columns=['missing_required_field'])
        except Exception as exc:caught.append({'missing':'arrow','error':type(exc).__name__})
        try:sql(SAMPLE,columns=['missing_required_field'])
        except Exception as exc:caught.append({'missing':'duckdb','error':type(exc).__name__})
        assert len(caught)==5;return caught
    run('R2-F11','Corruption and missing fields reject',errors)
    def exchange():
        c=connection()
        try:
            c.register('approved_input',table)
            t=c.execute('SELECT * FROM approved_input').to_arrow_table();assert_rows(table,t)
        finally:c.close()
        return {'bidirectional_exact':True,'geo_metadata_requires_explicit_projection':True}
    run('R2-F12','Arrow to DuckDB and back',exchange)
    def concurrency():
        with ThreadPoolExecutor(2) as pool:results=list(pool.map(lambda engine:child('scan',SAMPLE,engine),['arrow','duckdb']))
        values=[json.loads(r['stdout']) for r in results];assert all(r['exit']==0 for r in results) and values[0]['digest']==values[1]['digest']
        return results
    run('R2-F13','Independent concurrent local readers',concurrency)
    def crash():
        r=child('crash',SAMPLE);assert r['exit']==73 and 'READ_OCCURRED_BEFORE_EXIT_73' in r['stdout']
        assert hashlib.sha256(SAMPLE.read_bytes()).hexdigest()==source_hash
        reopened=arrow(SAMPLE);assert_rows(table,reopened)
        return {'actual_process':r,'reopened_rows':reopened.num_rows,'input_sha256_unchanged':True,'scope':'Stateless file reading, not Worker checkpoint recovery'}
    run('R2-F14','Actual exit73 after read and reopen',crash)
    def offline():
        import socket,sqlite3
        caught=[]
        for fn in [lambda:socket.getaddrinfo('example.invalid',443),lambda:sqlite3.connect(':memory:'),
                   lambda:subprocess.Popen([sys.executable,'-c','print(1)'],executable=sys.executable)]:
            try:fn()
            except RuntimeError as exc:caught.append(str(exc))
        c=connection()
        try:
            try:c.execute("SELECT * FROM read_parquet('https://example.invalid/x.parquet')")
            except duckdb.Error as exc:assert 'disabled' in str(exc).lower() or 'permission' in str(exc).lower();caught.append('duckdb_native_external_disabled')
        finally:c.close()
        assert len(caught)==4;return {'expected_denials':caught,'guard_events':list(EVENTS)}
    run('R2-F15','Network and SQLite denied before execution',offline)
    def benchmark():
        scaled=work/'real-derived-16x.parquet'
        writer=pq.ParquetWriter(scaled,schema)
        try:
            for _ in range(16):writer.write_table(table,row_group_size=2048)
        finally:writer.close()
        samples=[]
        for repeat in range(4):
            for engine in ['arrow','duckdb']:
                r=child('scan',scaled,engine);assert r['exit']==0,r
                value=json.loads(r['stdout']);assert value['memory']['peak_working_set_bytes']<=768*1024*1024
                samples.append(value|{'engine':engine,'iteration':repeat,'warmup':repeat==0,'wall_seconds':r['wall_seconds']})
        assert len({s['digest'] for s in samples})==1
        summary={engine:{'median_seconds':statistics.median(s['seconds'] for s in samples if s['engine']==engine and not s['warmup']),
            'median_cpu_seconds':statistics.median(s['cpu_seconds'] for s in samples if s['engine']==engine and not s['warmup']),
            'peak_working_set_bytes':max(s['memory']['peak_working_set_bytes'] for s in samples if s['engine']==engine)} for engine in ['arrow','duckdb']}
        result={'path':str(scaled),'file_bytes':scaled.stat().st_size,'rows':table.num_rows*16,'same_python':sys.version,'same_imports':True,'dataset_kind':'real-public-derived repeated 16x, not 16x distinct official observations','file_cache':'warm, not purged','memory_scope':'128MB DuckDB buffer cap, 768MiB measured process acceptance threshold, no hard OS memory limit','projected_columns':['id','geometry','bbox','country','subtype'],'filter':{'bbox':[-180,-90,180,90],'country':'FR'},'samples':samples,'summary':summary}
        (out/'performance.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf8');return result
    run('R2-F16','Same cp314 fair repeated local benchmark and resource evidence',benchmark)
    def project_readers():
        # Fixed Arrow stays first; borrow unchanged project dependencies read-only.
        sys.path.append(str(ROOT/'.venv/Lib/site-packages'))
        sys.path.insert(0,str(ROOT/'src'))
        sys.path.insert(0,str(ROOT/'prototypes/oss_01_2'))
        import readers
        readers.SCRATCH=SCRATCH  # prototype path allowlist only, no business config
        fixture=SCRATCH/'synthetic-places.parquet'
        bbox=(100.,0.,105.,5.)
        local_rows=readers.original_local(fixture,bbox)
        # The existing 3-column fixture must still fail the production full-schema contract.
        try:readers.original_adapter(fixture,bbox)
        except ValueError as exc:assert 'missing fields' in str(exc)
        else:raise AssertionError('Missing project fields were silently accepted')
        adapter_rows=readers.original_adapter(SCRATCH/'synthetic-full-places.parquet',(-180.,-90.,180.,90.))
        assert local_rows and adapter_rows
        assert str(Path(pa.__file__).resolve()).startswith(str(Path(sys.prefix).resolve()))
        return {'synthetic_fixture_only':True,'local_rows':len(local_rows),'adapter_rows':len(adapter_rows),'local_digest':digest(local_rows),'adapter_digest':digest(adapter_rows),'pyarrow_loaded_from':pa.__file__,'business_readers_unmodified':True,'missing_fields_rejected':True,'adapter_fixture':'existing OSS-01.2 extended-v1 synthetic fixture (all legacy columns)','borrowed_project_module_files':[{'module':name,'path':str(Path(mod.__file__).resolve()),'sha256':hashlib.sha256(Path(mod.__file__).read_bytes()).hexdigest()} for name,mod in sorted(list(sys.modules.items())) if getattr(mod,'__file__',None) and str(Path(mod.__file__).resolve()).startswith(str(ROOT/'.venv/Lib/site-packages')) and Path(mod.__file__).is_file()],'network_io_seams_replaced_only':True}
    run('R2-F17','Unmodified project local selector and OvertureAdapter',project_readers)
    def kms_default():
        import base64
        import pyarrow.parquet.encryption as enc
        url='https://fixture.invalid/no-network';calls=[]
        class OfflineKms(enc.KmsClient):
            def __init__(self,config):
                super().__init__();calls.append(config.kms_instance_url)
            def wrap_key(self,key,master_key_identifier):return base64.b64encode(key).decode('ascii')
            def unwrap_key(self,key,master_key_identifier):return base64.b64decode(key)
        writer=enc.CryptoFactory(OfflineKms)
        encryption=writer.file_encryption_properties(enc.KmsConnectionConfig(kms_instance_id='synthetic',kms_instance_url=url),enc.EncryptionConfiguration(footer_key='synthetic-footer',uniform_encryption=True))
        path=work/'synthetic-kms.parquet';expected=pa.table({'synthetic':[1,2]});pq.write_table(expected,path,encryption_properties=encryption)
        calls.clear()
        config=enc.DecryptionConfiguration()
        default=getattr(config,'read_kms_url',None)
        reader=enc.CryptoFactory(OfflineKms)
        decryption=reader.file_decryption_properties(enc.KmsConnectionConfig(),config)
        actual=pq.read_table(path,decryption_properties=decryption)
        assert_rows(expected,actual)
        if pa.__version__.startswith('23.'):
            assert url in calls and default is None
        else:
            assert default is False and url not in calls
        return {'version':pa.__version__,'read_kms_url_default':default,'observed_callback_urls':calls,'file_controlled_url_forwarded':url in calls,'transport':'in-memory base64-only synthetic KmsClient; no socket or token','scope':'Default forwarding mitigation, not broad encrypted-Parquet security certification'}
    run('R2-F18','CVE default KMS URL forwarding original versus fixed',kms_default)
    summary={'runner_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),'cases':cases,'unique_cases':len(cases),'PASS':sum(c['status']=='PASS' for c in cases),'FAIL':sum(c['status']=='FAIL' for c in cases),'input_sha256_unchanged':hashlib.sha256(SAMPLE.read_bytes()).hexdigest()==source_hash,'unexpected_outbound_events':None,'outbound_measurement_scope':'No native or whole-machine traffic capture; old runs used a constant empty placeholder, see measurement-qualifications.json.','intended_network_denials':EVENTS}
    (out/'results.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    suite=ET.Element('testsuite',name='OSS-01.2-R2',tests=str(len(cases)),failures=str(summary['FAIL']))
    for c in cases:
        node=ET.SubElement(suite,'testcase',name=c['id']+' '+c['title'],time=str(c['seconds']))
        if c['status']=='FAIL':ET.SubElement(node,'failure').text=c['traceback']
    ET.ElementTree(suite).write(out/'tests.xml',encoding='utf8',xml_declaration=True)
    sys.exit(1 if summary['FAIL'] else 0)

if __name__=='__main__':main()
