"""Real loopback HTTP/process acceptance. Never sends external/provider requests."""
from datetime import datetime,timedelta,timezone
import json
from pathlib import Path
import subprocess
import sys
import time
from uuid import uuid4

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
import m3_offline_tests  # Strict external DNS/HTTP guard; loopback is explicitly allowed.
from m3_prepare_local import prepare,ROOT
from verdantrock_leads.worker.service import WorkerService
from verdantrock_leads.worker.contracts import StandingAuthorization
from verdantrock_leads.lead_collection.trial_preparation import database_snapshot,DATABASES
import httpx


def main():
    identity=str(uuid4());directory=ROOT/'data/test_tmp'/('m3_smoke_'+identity)
    port=18765
    before={n:database_snapshot(ROOT/'data'/n) for n in DATABASES}
    prepare(directory,port=port)
    # Child inherits the external network guard, but no credentials in argv/stdout.
    code="import sys,runpy;sys.path.insert(0,'scripts');import m3_offline_tests;runpy.run_module('verdantrock_leads.api',run_name='__main__')"
    argv=[sys.executable,'-c',code,'serve','--settings',str(directory/'settings.json'),
        '--identities',str(directory/'identities.json')]
    process=subprocess.Popen(argv,cwd=ROOT,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    events=[]
    try:
        with httpx.Client(base_url=f'http://127.0.0.1:{port}',trust_env=False,timeout=10,follow_redirects=False) as client:
            for _ in range(60):
                if process.poll() is not None:
                    raise RuntimeError('api_process_failed')
                try:
                    ready=client.get('/v1/health')
                    if ready.status_code==200:break
                except httpx.TransportError:pass
                time.sleep(.2)
            else:raise RuntimeError('api_start_timeout')
            tokens=json.loads((directory/'dev-sessions.json').read_text())['tokens']
            def call(method,path,*,role='admin',body=None,key=None,revision=None,expected=200,authenticated=True):
                headers={'Authorization':'Bearer '+tokens[role]} if authenticated else {}
                if key:headers['Idempotency-Key']=key
                if revision is not None:headers['If-Match']='"'+revision+'"'
                started=time.monotonic();result=client.request(method,path,json=body,headers=headers)
                events.append(dict(method=method,path=path,status=result.status_code,response_bytes=len(result.content),
                    elapsed_seconds=round(time.monotonic()-started,4)))
                assert result.status_code==expected
                return result.json().get('data')
            health=call('GET','/v1/health',authenticated=False)
            schema=client.get('/openapi.json');assert schema.status_code==200
            events.append(dict(method='GET',path='/openapi.json',status=200,response_bytes=len(schema.content)))
            call('GET','/v1/leads',expected=401,authenticated=False)
            candidates=call('GET','/v1/leads?country_code=SG&limit=100',role='readonly')
            row=candidates['items'][0]
            call('GET','/v1/leads/'+row['id'],role='sales')
            call('GET','/v1/leads/'+row['id']+'/evidence')
            maps=call('GET','/v1/map/places')
            command_url='/v1/reviews/registrations/'+row['candidate_id']
            reviewed=call('POST',command_url,role='researcher',key='smoke-review',revision=row['revision'],
                body=dict(action='defer',dimension='industry',reason='ISOLATED HTTP acceptance; no independent confirmation'))
            call('POST',command_url,role='researcher',key='smoke-undo',revision=reviewed['revision'],
                body=dict(action='undo',dimension='industry',reason='Undo isolated smoke action'))
            call('GET',command_url+'/history')
            spec=json.loads((directory/'example-plan.json').read_text())
            plan=call('POST','/v1/worker/plans',body=spec,key='smoke-plan',expected=201)
            repeated=call('POST','/v1/worker/plans',body=spec,key='smoke-plan',expected=201)
            assert repeated['plan_id']==plan['plan_id']
            # Explicit synthetic fixture grant in the isolated authority only; not an HTTP company approval.
            worker=WorkerService(directory/'worker.sqlite3');now=datetime.now(timezone.utc)
            grant=worker.install_authorization(StandingAuthorization(authority_id=worker.authority_id,
                scope_hash=plan['scope_hash'],valid_from=now-timedelta(seconds=10),valid_until=now+timedelta(hours=1),
                minimum_interval_seconds=1,maximum_runs=1,maximum_requests=0,maximum_requests_per_run=0,
                maximum_requests_per_day=0,maximum_cost_microusd=0,license_version='fixture-v1',
                actor='ISOLATED HTTP SMOKE',reference='Synthetic local process acceptance only'))
            worker.bind_authorization(plan['plan_id'],grant['authorization_id'])
            url='/v1/worker/plans/'+plan['plan_id']
            plan=call('GET',url)
            plan=call('POST',url+'/enable',body={},key='smoke-enable',revision=plan['revision'])
            queued=call('POST',url+'/trigger',body={},key='smoke-trigger',revision=plan['revision'],expected=202)
            assert queued['status']=='queued'
            completed=subprocess.run([sys.executable,'-m','verdantrock_leads.worker','--database',str(worker.path),'once'],
                cwd=ROOT,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=30)
            assert completed.returncode==0
            run=call('GET','/v1/worker/runs/'+queued['execution_id'])
            assert run['status']=='completed' and run['receipt']['synthetic']
            plan=call('POST',url+'/pause',body={},key='smoke-pause',revision=plan['revision'])
            call('GET','/v1/worker/history');call('GET','/v1/worker/logs');budget=call('GET','/v1/worker/budget')
            assert budget['requests']==0
            schema_path=directory/'observed-openapi.json';schema_path.write_text(json.dumps(schema.json(),indent=2),encoding='utf-8')
        after={n:database_snapshot(ROOT/'data'/n) for n in DATABASES}
        assert before==after
        out=dict(status='passed',acceptance_kind='real_loopback_http_and_independent_worker_with_isolated_data',
            api_process_id=process.pid,api_base_url=f'http://127.0.0.1:{port}',external_requests=0,
            formal_databases_unchanged=True,source_candidate_count=candidates['total'],sg_map_place_count=maps['total'],
            fixture_task_status=run['status'],fixture_processed_steps=run['receipt']['processed_records'],
            fixture_synthetic=True,new_enterprises=0,production_auth_configured=False,
            real_network_enabled=health['real_network_enabled'],events=events,directory=str(directory),
            api_schema=str(schema_path),timestamp=datetime.now(timezone.utc).isoformat())
    finally:
        process.terminate()
        try:process.wait(timeout=10)
        except subprocess.TimeoutExpired:process.kill();process.wait()
    out['api_process_stopped']=process.poll() is not None
    target=ROOT/'data/diagnostics'/('m3_smoke_'+identity+'.json')
    target.write_text(json.dumps(out,indent=2),encoding='utf-8')
    print(json.dumps(dict(status=out['status'],evidence=str(target),http_calls=len(events),
        external_requests=0,fixture_task_status=out['fixture_task_status'],formal_databases_unchanged=True)))


if __name__=='__main__':main()
