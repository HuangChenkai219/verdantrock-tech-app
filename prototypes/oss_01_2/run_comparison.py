"""Reproducible offline comparison, fresh subprocesses, bounded prototype inputs.

Usage: project-python -B prototypes/oss_01_2/run_comparison.py
Requires the pre-existing cached cp312 DuckDB in SCRATCH/duckdb-env.
"""
from __future__ import annotations
import hashlib
import json
import os
from pathlib import Path
import statistics
import subprocess
import sys
import time
import threading
import xml.etree.ElementTree as ET
import importlib.metadata as metadata

ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT/'src'),str(Path(__file__).parent)]
import readers
import pyarrow as pa
import pyarrow.parquet as pq

OUT=ROOT/'docs/oss/evidence/oss_01_2'
SCRATCH=readers.SCRATCH
DUCK=SCRATCH/'duckdb-env/Scripts/python.exe'
FIXTURE=readers.FIXTURE
BBOX=(103.7,1.2,103.9,1.5)
SOURCE_VERSION=readers.RELEASE
CASES=[]
RAW=[]

def write_json(path,value):
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n',encoding='utf8')

def child(engine,path,bbox=BBOX,**kwargs):
    script='duckdb_scan.py' if engine=='duckdb' else 'readers.py'
    exe=DUCK if engine=='duckdb' else sys.executable
    request={'engine':engine,'path':str(path),'bbox':bbox,**kwargs}
    start=time.perf_counter()
    # Parent-owned watchdog; never targets existing API/Worker processes.
    env={**os.environ,'PYTHONDONTWRITEBYTECODE':'1','PYTHONUTF8':'1','PYTHONIOENCODING':'utf-8','PYTHONPATH':str(ROOT/'src')}
    process=subprocess.Popen([str(exe),'-B',str(Path(__file__).parent/script),json.dumps(request)],
        stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,encoding='utf8',env=env)
    violations=[]
    def monitor():
        import psutil
        proc=psutil.Process(process.pid)
        while process.poll() is None:
            try:
                if proc.memory_info().rss>512*1024*1024:
                    violations.append('process_rss_limit');process.kill();return
            except psutil.NoSuchProcess:return
            time.sleep(.005)
    watcher=threading.Thread(target=monitor,daemon=True);watcher.start()
    try:stdout,stderr=process.communicate(timeout=45)
    except subprocess.TimeoutExpired:
        process.kill();stdout,stderr=process.communicate();violations.append('45s_timeout')
    watcher.join(timeout=1)
    result=json.loads(stdout) if stdout.strip() else {'error':stderr}
    result.update(engine=engine,returncode=process.returncode,process_wall_seconds=time.perf_counter()-start,
                  request=request,stderr=stderr,violations=violations)
    RAW.append(result)
    return result

def case(name,fn):
    start=time.perf_counter()
    try:
        evidence=fn(); item={'id':name,'status':'PASS','evidence':evidence}
    except Exception as exc:
        item={'id':name,'status':'FAIL','error':type(exc).__name__+':'+str(exc)}
    item['seconds']=time.perf_counter()-start;CASES.append(item)
    print(name,item['status'],flush=True)

def assert_scan(result):
    assert result['returncode']==0 and not result.get('violations'),result
    assert not result.get('guard_events'),result
    return result['rows']

def build_inputs():
    SCRATCH.mkdir(parents=True,exist_ok=True)
    base=pq.read_table(FIXTURE).to_pylist()
    # Existing file is unchanged; derived fixtures are synthetic, never official releases.
    rows=[dict(base[0] if i%32==0 else base[1],id=f'oss-synthetic-{i:05}') for i in range(8000)]
    scaled=SCRATCH/'scaled.parquet'
    pq.write_table(pa.Table.from_pylist(rows,schema=pq.read_schema(FIXTURE)),scaled,row_group_size=16)
    strings=pa.list_(pa.string())
    schema=pa.schema([
        ('id',pa.string()),('version',pa.int64()),('names',pa.struct([('primary',pa.string())])),
        ('basic_category',pa.string()),('taxonomy',pa.struct([('primary',pa.string()),('hierarchy',strings),('alternates',strings)])),
        ('confidence',pa.float64()),('websites',strings),('emails',strings),('phones',strings),
        ('addresses',pa.list_(pa.struct([('freeform',pa.string()),('locality',pa.string())]))),
        ('sources',pa.list_(pa.struct([('dataset',pa.string()),('license',pa.string()),('update_time',pa.string())]))),
        ('bbox',pq.read_schema(FIXTURE).field('bbox').type),('operating_status',pa.string())])
    full=[]
    for i in range(7):
        record={**base[0],'id':f'oss-extended-{i}','version':1,'basic_category':'concrete',
            'taxonomy':{'primary':'concrete','hierarchy':['construction','concrete'],'alternates':['construction']},
            'confidence':.9,'websites':['https://synthetic.invalid'],'emails':[], 'phones':None,
            'addresses':[{'freeform':'SYNTHETIC ADDRESS','locality':'Singapore'}],
            'sources':[{'dataset':'oss-synthetic-only','license':'SYNTHETIC-NOT-DATA-RIGHTS','update_time':'2026-01-01T00:00:00Z'}],
            'operating_status':'open'}
        if i==1:record['names']={'primary':None}
        if i==2:record['id']=None
        if i==3:record['bbox']={'xmin':100.,'xmax':100.,'ymin':5.,'ymax':5.}
        if i==4:record.update(websites=None,addresses=None,sources=None,taxonomy=None)
        if i==5:record['bbox']={'xmin':103.7,'xmax':103.7,'ymin':1.2,'ymax':1.2}
        full.append(record)
    table=pa.Table.from_pylist(full,schema=schema)
    extended=SCRATCH/'extended-v1.parquet';pq.write_table(table,extended,row_group_size=2)
    evolved=SCRATCH/'extended-v2-extra.parquet'
    pq.write_table(table.set_column(1,pa.field('version',pa.int32()),pa.array([2]*7,type=pa.int32())).append_column('future_unlicensed_field',pa.array(['IGNORED']*7)),evolved,row_group_size=2)
    missing=SCRATCH/'extended-missing.parquet';pq.write_table(table.drop(['sources']),missing)
    wrong=SCRATCH/'extended-type-drift.parquet'
    pq.write_table(table.set_column(table.schema.get_field_index('bbox'),pa.field('bbox',pa.string()),pa.array(['not-a-bbox']*7)),wrong)
    manifest=[]
    for p in [FIXTURE,scaled,extended,evolved,missing,wrong]:
        manifest.append({'path':str(p.relative_to(ROOT)),'sha256':hashlib.sha256(p.read_bytes()).hexdigest(),
            'bytes':p.stat().st_size,'rows':pq.ParquetFile(p).metadata.num_rows,'schema':str(pq.read_schema(p)),
            'synthetic':True,'source_version':SOURCE_VERSION,'derived':p!=FIXTURE,
            'provenance':'Existing digest-bound synthetic fixture; extensions are test-only, not actual Overture release samples.'})
    write_json(OUT/'input-manifest.json',manifest)
    return scaled,extended,evolved,missing,wrong

def compare_local(path,bbox):
    expected=readers.original_local(path,bbox)
    arrow=readers.arrow_read(path,bbox)
    duck=assert_scan(child('duckdb',path,bbox))
    assert expected==arrow==duck
    return {'file':str(path.relative_to(ROOT)),'count':len(expected),'rows_sha256':hashlib.sha256(json.dumps(expected,sort_keys=True,ensure_ascii=False).encode()).hexdigest()}

def compare_full(path,limit=1000):
    from verdantrock_leads.providers import PLACE_COLUMNS
    expected=readers.original_adapter(path,BBOX,limit=limit)
    arrow=readers.mapped(readers.arrow_read(path,BBOX,columns=PLACE_COLUMNS,limit=limit,truncate=True))
    raw=assert_scan(child('duckdb',path,BBOX,columns=PLACE_COLUMNS,limit=limit,truncate=True))
    duck=readers.mapped(raw)
    assert expected==arrow==duck,(expected,arrow,duck)
    return {'count':len(expected),'mapped_records':expected,'release_binding':SOURCE_VERSION,'limit_counts_raw_rows_before_validation':True}

def rejects(path):
    from verdantrock_leads.providers import PLACE_COLUMNS
    errors={}
    for engine,fn in [('original',lambda:readers.original_adapter(path,BBOX)),('arrow',lambda:readers.arrow_read(path,BBOX,columns=PLACE_COLUMNS))]:
        try:fn()
        except Exception as exc:errors[engine]=type(exc).__name__+':'+str(exc)
    result=child('duckdb',path,columns=PLACE_COLUMNS)
    assert result['returncode']!=0 and result.get('error');errors['duckdb']=result['error']
    assert len(errors)==3
    return errors

def benchmark(path):
    samples=[]
    # One warmup plus three separate measured child processes per engine.
    # Windows filesystem cache remains warm; no cold-cache claim is made.
    reference=None
    for repetition in range(4):
        for engine in ['original','arrow','duckdb']:
            result=child(engine,path);rows=assert_scan(result)
            if reference is None:reference=rows
            assert rows==reference
            samples.append({k:v for k,v in result.items() if k!='rows'}|{'iteration':repetition,'warmup':repetition==0,'count':len(rows)})
    summary={}
    for engine in ['original','arrow','duckdb']:
        measured=[r for r in samples if r['engine']==engine and not r['warmup']]
        summary[engine]={'median_scan_seconds':statistics.median(r['scan_seconds'] for r in measured),
            'median_process_wall_seconds':statistics.median(r['process_wall_seconds'] for r in measured),
            'max_peak_working_set_bytes':max(r['memory']['peak_working_set_bytes'] for r in measured),
            'max_peak_private_commit_bytes':max(r['memory']['peak_private_commit_bytes'] for r in measured),'count':len(reference)}
    write_json(OUT/'performance.json',{'conditions':{'rows':pq.ParquetFile(path).metadata.num_rows,'file_bytes':path.stat().st_size,'bbox':BBOX,
        'warmups_per_engine':1,'measured_processes_per_engine':3,'process_rss_limit_bytes':512*1024*1024,'timeout_seconds':45,
        'duckdb_engine_memory_limit':'64MB','duckdb_threads':1,'arrow_threads':False,'arrow_batch_size':64,
        'warning':'Warm file cache; tiny synthetic geometry sample. Original includes manifest validation and conservative predecode checks that candidates do not replace. Python versions differ; not a controlled production speed comparison.'},'samples':samples,'summary':summary})
    return summary

def main():
    assert DUCK.is_file(),'isolated DuckDB environment not prepared'
    scaled,extended,evolved,missing,wrong=build_inputs()
    for name,bbox in [('bounded',BBOX),('edge',(103.8,1.35,103.8,1.35)),('all',(99,1,105,6)),('empty',(101,2,102,3))]:
        case('existing-'+name,lambda bbox=bbox:compare_local(FIXTURE,bbox))
    case('scaled-parity',lambda:compare_local(scaled,BBOX))
    case('extended-full-mapping',lambda:compare_full(extended))
    case('evolved-int32-extra-column',lambda:compare_full(evolved))
    case('raw-limit-before-invalid-row',lambda:compare_full(extended,limit=2))
    case('missing-field-rejects-all',lambda:rejects(missing))
    case('bbox-type-drift-rejects-all',lambda:rejects(wrong))
    def minimal_rejected():
        try:readers.original_adapter(FIXTURE,BBOX)
        except ValueError as exc:return {'expected_rejection':str(exc)}
        raise AssertionError('minimal fixture must not masquerade as full source schema')
    case('minimal-not-full-release',minimal_rejected)
    def decode():
        try:readers.arrow_read(FIXTURE,BBOX,max_decoded_bytes=0)
        except ValueError as exc:assert str(exc)=='decode_limit';return {'error':str(exc)}
        raise AssertionError('cap not enforced')
    case('arrow-decode-cap',decode)
    def memory_cap():
        r=child('duckdb',scaled,memory_limit='1KB')
        assert r['returncode']!=0 and 'memory' in r.get('error','').lower()
        return {'error':r['error'],'retained_usage':'N/A; no ledger or store opened'}
    case('duckdb-engine-cap-rejects',memory_cap)
    case('bounded-resource-benchmark',lambda:benchmark(scaled))
    write_json(OUT/'raw-process-results.json',RAW)
    write_json(OUT/'comparison-results.json',{'cases':CASES,'unique_cases':len(CASES),'pass':sum(c['status']=='PASS' for c in CASES),'fail':sum(c['status']=='FAIL' for c in CASES),
        'official_tool':{'status':'BLOCKED','reason':'No cached/installed overturemaps package or executable; no download/API permitted this round. Manifest from original audit available; no SDK runtime results fabricated.'}})
    suite=ET.Element('testsuite',name='oss-01-2-integration',tests=str(len(CASES)),failures=str(sum(c['status']=='FAIL' for c in CASES)))
    for c in CASES:
        node=ET.SubElement(suite,'testcase',name=c['id'],time=str(c['seconds']))
        if c['status']=='FAIL':ET.SubElement(node,'failure').text=c['error']
    ET.ElementTree(suite).write(OUT/'comparison.xml',encoding='utf8',xml_declaration=True)
    return 1 if any(c['status']=='FAIL' for c in CASES) else 0

if __name__=='__main__':sys.exit(main())
