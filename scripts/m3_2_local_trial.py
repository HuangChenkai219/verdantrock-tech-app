"""Actual loopback API + independent Worker + inert ACRA end-to-end rehearsal."""
from datetime import datetime,timedelta,timezone
import argparse
import json
from pathlib import Path
import secrets
import socket
import subprocess
import sys
from threading import Thread
import time
from urllib.parse import urlsplit,parse_qs
from uuid import uuid4
from zoneinfo import ZoneInfo

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'src'),str(ROOT/'tests')]
import m3_offline_tests  # Mandatory outer guard, unchanged network environment.


def child(directory):
    from verdantrock_leads.worker.acra_provider import AcraProvider,OfflineAcraTransport,ProviderRegistry
    from verdantrock_leads.worker.runtime import Worker
    from verdantrock_leads.worker.service import WorkerService
    from verdantrock_leads.storage import make_engine
    from verdantrock_leads.b2b_sources.acra.batch import BatchStore,load_batch_config
    from verdantrock_leads.b2b_sources.acra.config import load_acra
    from test_m2_1_provider import wire
    value=json.loads((directory/'manifest.json').read_text())
    engine=make_engine('sqlite:///'+value['business_database']);transport=OfflineAcraTransport(wire())
    adapter=AcraProvider(BatchStore(directory/'batch.sqlite3'),engine,load_acra('config'),load_batch_config('config'),transport=transport)
    service=WorkerService(directory/'worker.sqlite3',provider_registry=ProviderRegistry(adapter))
    Worker(service,lease_seconds=5,heartbeat_seconds=.5).serve(poll_seconds=.1,max_seconds=18)
    with (directory/'worker_receipt.json').open('x',encoding='utf-8') as stream:
        json.dump(dict(synthetic=True,external_http_requests=0,mock_wire_attempts=len(transport.calls),
            runs=[dict(execution_id=r['execution_id'],status=r['status'],receipt=r['receipt']) for r in service.history()]),stream,indent=2)
    engine.dispose()


def trial(*,wecom_protocol=False):
    import httpx,uvicorn
    from test_m2_1_provider import environment
    from test_m3_2_publication import publication
    from verdantrock_leads.api import create_app
    from verdantrock_leads.management.wecom import WecomFlow,WecomSettings,OfflineWecomGateway
    from verdantrock_leads.management.contracts import EmployeeWrite
    from verdantrock_leads.lead_collection.trial_preparation import DATABASES,database_snapshot
    before={n:database_snapshot(ROOT/'data'/n) for n in DATABASES}
    label='m3_3' if wecom_protocol else 'm3_2'
    directory=ROOT/'data/test_tmp'/(label+'_trial_'+str(uuid4()));directory.mkdir(parents=True)
    g1=environment.__wrapped__(directory);e=next(g1)
    now=datetime.now(timezone.utc);e['now'][0]=now
    due=(now+timedelta(seconds=12)).astimezone(ZoneInfo('Asia/Singapore'))
    e['spec']=e['spec'].model_copy(update={'schedule':e['spec'].schedule.model_copy(update=dict(
        local_time=due.strftime('%H:%M:%S'),anchor_date=due.date()))})
    g2=publication.__wrapped__(e);p=next(g2)
    config=WecomSettings(corp_id='ww_isolated_company',agent_id='1000002',
        redirect_uri='https://login.example.invalid/v1/auth/wecom/callback')
    if wecom_protocol:
        from verdantrock_leads.management.wecom_gateway import ServerWecomGateway,OfflineWecomTransport
        from pydantic import SecretStr
        identity_wire=OfflineWecomTransport()
        gateway=ServerWecomGateway(config,lambda:SecretStr('ISOLATED-APP-SECRET'),identity_wire)
        register=identity_wire.register_login
    else:
        gateway=OfflineWecomGateway();register=gateway.register
    flow=WecomFlow(p['m'],config,gateway)
    for role in ('admin','researcher'):
        p['m'].bootstrap_employee(EmployeeWrite(issuer=flow.config.issuer,subject=role,
            display_name='ISOLATED WECOM '+role,role=role,countries=['SG']))
    app=create_app(p['app'].state.settings,management=p['m'],wecom_flow=flow,publication=p['p'])
    with socket.socket() as sock:sock.bind(('127.0.0.1',0));port=sock.getsockname()[1]
    server=uvicorn.Server(uvicorn.Config(app,host='127.0.0.1',port=port,access_log=False,log_level='warning',proxy_headers=False,server_header=False))
    thread=Thread(target=server.run,daemon=True);thread.start();process=None;events=[];tokens={}
    try:
        with httpx.Client(base_url=f'http://127.0.0.1:{port}',trust_env=False,follow_redirects=False,timeout=15) as client:
            for _ in range(80):
                if server.started:break
                time.sleep(.1)
            else:raise RuntimeError('api_start_failed')
            def call(method,path,body=None,role='admin',key=None,revision=None,expected=200):
                headers={'Authorization':'Bearer '+tokens[role]} if role in tokens else {}
                if key:headers['Idempotency-Key']=key
                if revision is not None:headers['If-Match']='"'+revision+'"'
                result=client.request(method,path,json=body,headers=headers)
                events.append(dict(method=method,path=path,status=result.status_code))
                if result.status_code!=expected:raise RuntimeError('trial_response_failed')
                return result.json().get('data') if result.headers.get('content-type','').startswith('application/json') else result.content
            call('GET','/v1/me',expected=401)
            for role in ('admin','researcher'):
                start=call('POST','/v1/auth/wecom/start',{})
                params=parse_qs(urlsplit(start['authorization_url']).query);code=secrets.token_urlsafe(40)
                register(code,dict(errcode=0,userid=role),dict(errcode=0,userid=role,status=1))
                tokens[role]=call('POST','/v1/auth/wecom/callback',dict(state=params['state'][0],code=code))['access_token']
            call('GET','/v1/me',role='researcher')
            if wecom_protocol:
                call('GET','/v1/employees',role='researcher',expected=403)
                call('GET','/v1/leads?country_code=MY',role='researcher',expected=403)
            refs=[]
            for record in p['records']:
                row=call('PUT','/v1/configurations/'+record['id'],dict(kind=record['kind'].split(':',1)[1],value=record['value']),
                    key='save-'+record['id'],revision=record['revision'])
                refs.append(dict(id=row['id'],revision=row['revision']))
            proposal=call('POST','/v1/authorization-requests',p['approval']['value']['request'],role='researcher',key='new-request',expected=201)
            call('POST','/v1/authorization-requests/'+proposal['id']+'/decision',dict(action='approve',reason='Isolated reviewed business request'),
                key='http-business-approve',revision=proposal['revision'])
            draft=p['draft'].model_dump(mode='json');draft.update(configurations=refs,authorization_request_id=proposal['id'])
            pub=call('POST','/v1/publications',draft,role='researcher',key='draft',expected=201)
            url='/v1/publications/'+pub['id']
            pub=call('POST',url+'/validate',{},role='researcher',key='validate',revision=pub['revision'])
            pub=call('POST',url+'/decision',dict(action='approve',reason='Isolated two-person publication approval'),key='publish-approve',revision=pub['revision'])
            pub=call('POST',url+'/publish',{},key='publish',revision=pub['revision'])
            assert not e['service'].plan(pub['value']['worker_plan_id'])['enabled']
            pub=call('POST',url+'/handoff',{},key='handoff',revision=pub['revision'])
            (directory/'manifest.json').write_text(json.dumps(dict(business_database=str(e['adapter'].database))))
            process=subprocess.Popen([sys.executable,__file__,'--child',str(directory)],cwd=ROOT,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
            if process.wait(timeout=35)!=0:raise RuntimeError('worker_process_failed')
            worker=json.loads((directory/'worker_receipt.json').read_text());run=worker['runs'][0]
            assert run['status']=='completed' and worker['mock_wire_attempts']==5
            result=call('GET','/v1/worker/runs/'+run['execution_id'])
            leads=call('GET','/v1/leads?country_code=SG',role='researcher')
            job=call('POST','/v1/exports',dict(mode='review',query=dict(country_code='SG',provider='sg_acra',limit=100)),
                role='researcher',key='review',expected=202)
            assert job['value']['status']=='completed'
            csv=call('GET','/v1/exports/'+job['id']+'/download',role='researcher')
            assert b'simulation_only' in csv
            call('GET',url+'/history')
            if wecom_protocol:
                employee=call('GET','/v1/me',role='researcher')
                call('POST','/v1/auth/logout',{},role='researcher',key='m33-logout',revision=employee['revision'])
                call('GET','/v1/me',role='researcher',expected=401)
            summary=dict(synthetic=True,external_http_requests=0,production_identity_passed=False,
                identity_mode='server_wecom_gateway_mock_http' if wecom_protocol else 'inert_wecom_corporate_gateway',
                identity_mock_calls=list(gateway.receipts) if wecom_protocol else [],
                api_loopback=True,independent_worker=True,operations=events,
                publication_id=pub['id'],snapshot_hash=pub['value']['snapshot_hash'],scope_hash=pub['value']['snapshot']['worker_scope_hash'],
                authority_id=e['service'].authority_id,authorization_id=pub['value']['handoff']['authorization_id'],
                worker=worker,api_receipt=result['receipt'],query_records=len(leads['items']),
                review_export_records=job['value']['receipt']['exported_records'],csv_bytes=len(csv),sales_confirmations_added=0,
                provider_accounting=result['provider_execution'],directory=str(directory))
    finally:
        if process is not None and process.poll() is None:process.terminate();process.wait(timeout=10)
        server.should_exit=True;thread.join(timeout=10);g2.close();g1.close()
    after={n:database_snapshot(ROOT/'data'/n) for n in DATABASES}
    assert before==after
    summary['formal_databases_unchanged']=True
    output=ROOT/'data/diagnostics'/(label+'_e2e_'+directory.name+'.json')
    with output.open('x',encoding='utf-8') as stream:json.dump(summary,stream,indent=2)
    print(json.dumps(dict(status='passed',synthetic=True,external_http_requests=0,
        mock_requests=worker['mock_wire_attempts'],query_records=summary['query_records'],
        review_export_records=summary['review_export_records'],formal_databases_unchanged=True,evidence_file=str(output)),indent=2))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--child',type=Path);args=parser.parse_args()
    try:
        if args.child:child(args.child)
        else:trial()
    except Exception:
        print(json.dumps(dict(error_code='isolated_trial_failed',external_http_requests=0)))
        raise SystemExit(2)
