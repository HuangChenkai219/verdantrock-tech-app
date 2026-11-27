"""Parent-owned watchdog; only starts/kills its own isolated reader children.

No Worker processes, services, credentials, production database or dependency
environment are touched. First attempts remain in numbered run directories.
"""
from pathlib import Path
import hashlib
import json
import os
import platform
import statistics
import subprocess
import sys
import threading
import time
import psutil

ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/'docs/oss/evidence/oss_01_2_r3/r3_04_02'
SCRATCH=ROOT/'.pytest-tmp/oss-01-2-r3-04-02'
PY=ROOT/'.pytest-tmp/oss-01-2-r2/env-fixed/Scripts/python.exe'
CHILD=Path(__file__).with_name('integration.py')

def main():
    run=sys.argv[1]
    target=OUT/'runs'/run
    if target.exists():raise SystemExit('Run name exists; keep first evidence and choose another name')
    target.mkdir(parents=True)
    records=[]
    def child(label,args,expected=0):
        env={**os.environ,'PYTHONDONTWRITEBYTECODE':'1','PYTHONUTF8':'1','PYTHONIOENCODING':'utf-8','R30402_RUN':run}
        command=[str(PY),'-B',str(CHILD),*map(str,args)]
        start=time.perf_counter()
        process=subprocess.Popen(command,cwd=ROOT,stdout=subprocess.PIPE,stderr=subprocess.PIPE,
            text=True,encoding='utf-8',env=env)
        peak=[0];violations=[]
        root_process=psutil.Process(process.pid)
        observed_pids=set()
        def own_tree():
            try:return [root_process,*root_process.children(recursive=True)]
            except psutil.NoSuchProcess:return []
        def kill_own_tree():
            # Every target is obtained solely from this Popen process's tree.
            for p in reversed(own_tree()):
                try:p.kill()
                except psutil.NoSuchProcess:pass
        def monitor():
            while process.poll() is None:
                try:
                    processes=own_tree();rss=0
                    for p in processes:
                        try:rss+=p.memory_info().rss;observed_pids.add(p.pid)
                        except psutil.NoSuchProcess:pass
                    peak[0]=max(peak[0],rss)
                    if rss>512*1024*1024:
                        violations.append('512MiB own-process-tree RSS watchdog');kill_own_tree();return
                except psutil.NoSuchProcess:return
                time.sleep(.005)
        watcher=threading.Thread(target=monitor,daemon=True);watcher.start()
        try:stdout,stderr=process.communicate(timeout=60)
        except subprocess.TimeoutExpired:
            violations.append('60s_timeout');kill_own_tree();stdout,stderr=process.communicate()
        watcher.join(timeout=1)
        (target/(label+'.stdout.log')).write_text(stdout,encoding='utf-8')
        (target/(label+'.stderr.log')).write_text(stderr,encoding='utf-8')
        result=dict(label=label,command=command,exit_code=process.returncode,expected_exit_code=expected,
            status='PASS' if process.returncode==expected and not violations else 'FAIL',violations=violations,
            observed_peak_rss_bytes=peak[0],process_wall_seconds=time.perf_counter()-start,
            observed_pids=sorted(observed_pids),
            memory_measurement='parent psutil own-process-tree summed RSS at 5ms; sampled total, not hard OS limit. Reader also reports OS PeakWorkingSet.')
        if args[0]=='bench' and stdout.strip():
            try:result['measurement']=json.loads(stdout)
            except ValueError:result['parse_error']=True;result['status']='FAIL'
        records.append(result)
        print(label,result['status'],flush=True)
        (target/'commands.json').write_text(json.dumps(records,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
        return result
    if not SCRATCH.exists():
        if child('prepare',['prepare'])['status']!='PASS':raise SystemExit(1)
    performance_only='--performance-only' in sys.argv
    if not performance_only:
        units=child('units',['units']);suite=child('integration',['suite'])
    # Continue independent evidence collection if an assertion fails; never hide
    # the failure or rewrite its test. Performance is run only on valid inputs.
    if performance_only or (units['status']=='PASS' and suite['status']=='PASS'):
        # Rotate order so a fixed engine does not always get the same cache or
        # thermal position. No disk-cache flush or universal speed claim.
        for rep in range(5):
            order=['A','B','C','A-locator'];order=order[rep%4:]+order[:rep%4]
            for engine in order:
                child(f'benchmark-{engine}-{rep+1}', ['bench',engine,SCRATCH/'real-divisions-512.parquet',1])
        for rep in range(3):
            order=['A','B','C'];order=order[rep:]+order[:rep]
            for engine in order:
                child(f'stress-{engine}-{rep+1}',['bench',engine,SCRATCH/'stress-100000.parquet',512])
        if not performance_only:
            child('controlled-exit',['crash'],expected=73)
            child('reopen-after-exit',['bench','C',ROOT/'.pytest-tmp/oss-01-2-r2/real-public-divisions.parquet',64])
    groups={}
    for row in records:
        if 'measurement' not in row or row['status']!='PASS':continue
        key=row['label'].rsplit('-',1)[0] if row['label'].startswith(('benchmark-','stress-')) else row['label']
        groups.setdefault(key,[]).append(row)
    summary=[]
    for label,items in groups.items():
        summary.append(dict(label=label,runs=len(items),
            scan_seconds=[x['measurement']['scan_seconds'] for x in items],
            median_scan_seconds=statistics.median(x['measurement']['scan_seconds'] for x in items),
            observed_peak_rss_bytes=[x['observed_peak_rss_bytes'] for x in items],
            reader_peak_working_set_bytes=[x['measurement'].get('peak_working_set_bytes') for x in items],
            rows=[x['measurement']['rows'] for x in items],digests=[x['measurement']['digest'] for x in items],
            effective_parameters=items[0]['measurement'].get('effective'),
            warning='B upstream defaults differ; A-locator has stronger admission/pre-decode guards. Do not infer drop-in speedup.'))
    report=dict(run=run,platform=platform.platform(),machine=platform.machine(),logical_cpus=os.cpu_count(),
        physical_memory_bytes=psutil.virtual_memory().total,python_candidate=str(PY),
        memory_cap_bytes=512*1024*1024,timeout_seconds=60,records=records,performance=summary,
        passed=all(x['status']=='PASS' for x in records),
        repeated_performance_runs_are_not_unique_tests=True)
    (target/'run-summary.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(dict(run=run,commands=len(records),failed=sum(x['status']=='FAIL' for x in records))))
    raise SystemExit(0 if report['passed'] else 1)
if __name__=='__main__':main()
