"""Isolated M3.1 prepare/serve/demo. No production authentication or provider HTTP."""
from datetime import datetime, timedelta, timezone
import argparse
import json
from pathlib import Path
import secrets
import subprocess
import sys
import time
from uuid import uuid4

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
import m3_offline_tests  # External DNS/HTTP forbidden, loopback only.
from m3_prepare_local import prepare as prepare_m3
from verdantrock_leads.api import create_app
from verdantrock_leads.api.contracts import ApiSettings
from verdantrock_leads.management.contracts import EmployeeWrite
from verdantrock_leads.management.identity import FixtureIdentityAdapter, VerifiedIdentity
from verdantrock_leads.management.service import ManagementService


def directory_at(path):
    path=path.resolve()
    if not path.is_relative_to(ROOT/'data/test_tmp'): raise ValueError('isolated_directory_required')
    return path


def prepare(path,port):
    path=directory_at(path);prepare_m3(path,port=port)
    service=ManagementService.create(path/'management.sqlite3',isolated_root=path)
    entries=[]
    for role in ('admin','researcher','sales','readonly'):
        service.bootstrap_employee(EmployeeWrite(issuer=FixtureIdentityAdapter.issuer,subject=role,
            display_name='ISOLATED '+role,role=role,countries=['SG']))
        entries.append(dict(role=role,code=secrets.token_urlsafe(40)))
    with (path/'fixture-login.json').open('x',encoding='utf-8') as stream:
        json.dump(dict(development_only=True,expires_at=(datetime.now(timezone.utc)+timedelta(hours=8)).isoformat(),grants=entries),stream)
    return dict(status='isolated_prepared',real_network_enabled=False,production_auth_configured=False,
        formal_databases_modified=False,directory=str(path))


def application(path):
    path=directory_at(path)
    settings=ApiSettings.model_validate_json((path/'settings.json').read_text())
    if settings.mode!='development' or settings.isolated_root.resolve()!=path: raise ValueError('isolated_only')
    adapter=FixtureIdentityAdapter();value=json.loads((path/'fixture-login.json').read_text())
    if not value.get('development_only') or datetime.fromisoformat(value['expires_at'])<=datetime.now(timezone.utc):
        raise ValueError('fixture_expired')
    for entry in value['grants']:
        if entry['role'] not in {'admin','researcher','sales','readonly'}: raise ValueError('fixture_role')
        adapter.register(entry['code'],VerifiedIdentity(issuer=adapter.issuer,subject=entry['role']))
    service=ManagementService(path/'management.sqlite3',isolated_root=path)
    return create_app(settings,management=service,identity_adapter=adapter),settings


def demo():
    import httpx
    from verdantrock_leads.lead_collection.trial_preparation import DATABASES,database_snapshot
    path=ROOT/'data/test_tmp'/('m3_1_demo_'+str(uuid4()))
    import socket
    with socket.socket() as sock:
        sock.bind(('127.0.0.1',0));port=sock.getsockname()[1]
    before={n:database_snapshot(ROOT/'data'/n) for n in DATABASES}
    prepare(path,port)
    process=subprocess.Popen([sys.executable,__file__,'serve','--directory',str(path)],cwd=ROOT,
        stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    events=[];tokens={}
    try:
        with httpx.Client(base_url=f'http://127.0.0.1:{port}',timeout=10,trust_env=False,follow_redirects=False) as client:
            for _ in range(80):
                if process.poll() is not None: raise RuntimeError('api_process_failed')
                try:
                    if client.get('/v1/health').status_code==200: break
                except httpx.TransportError: pass
                time.sleep(.15)
            else: raise RuntimeError('api_start_timeout')
            def call(method,url,body=None,role='admin',key=None,revision=None,expected=200):
                headers={'Authorization':'Bearer '+tokens[role]} if role in tokens else {}
                if key: headers['Idempotency-Key']=key
                if revision is not None: headers['If-Match']='"'+revision+'"'
                r=client.request(method,url,json=body,headers=headers)
                events.append(dict(method=method,path=url,status=r.status_code))
                if r.status_code!=expected: raise RuntimeError('demo_unexpected_response')
                return r.json().get('data') if r.headers.get('content-type','').startswith('application/json') else r.content
            schema=client.get('/openapi.json').json()
            call('GET','/v1/me',expected=401)
            for entry in json.loads((path/'fixture-login.json').read_text())['grants']:
                challenge=call('POST','/v1/auth/login',{})
                login=call('POST','/v1/auth/callback',dict(state=challenge['state'],code=entry['code']))
                tokens[entry['role']]=login['access_token']
            me=call('GET','/v1/me',role='researcher')
            call('PUT','/v1/me/profile',dict(display_name='Isolated Research',locale='zh-CN',theme='dark',timezone='Asia/Singapore'),
                role='researcher',key='profile',revision=me['revision'])
            row=call('POST','/v1/configurations',dict(kind='country',value=dict(code='SG',name='Singapore')),key='country',expected=201)
            call('PUT','/v1/configurations/'+row['id'],dict(kind='country',value=dict(code='SG',name='Singapore',enabled=False)),
                key='country-disable',revision=row['revision'])
            call('GET','/v1/configurations/'+row['id']+'/history')
            call('GET','/v1/configurations/'+row['id']+'/activation')
            call('POST','/v1/configurations',dict(kind='country',value=dict(code='MY',name='Blocked')),
                role='readonly',key='no-access',expected=403)
            leads=call('GET','/v1/leads?country_code=SG&limit=100',role='researcher')
            call('GET','/v1/map/places?provider=osm',role='researcher')
            job=call('POST','/v1/exports',dict(mode='review',query=dict(country_code='SG',provider='sg_acra',limit=100)),
                role='researcher',key='review-export',expected=202)
            if job['value']['status']!='completed': raise RuntimeError('review_export_failed')
            csv=call('GET','/v1/exports/'+job['id']+'/download',role='researcher')
            sales=call('POST','/v1/exports',dict(mode='sales',query=dict(country_code='SG',provider='sg_acra',limit=100)),
                role='sales',key='sales-export',expected=202)
            proposal=call('POST','/v1/authorization-requests',dict(scope=dict(country_code='SG',region='sg_west_tile8',
                industries=['ready_mix_concrete_manufacturer'],providers=['sg_acra'],purposes=['registry_identity']),
                valid_from=datetime.now(timezone.utc).isoformat(),valid_until=(datetime.now(timezone.utc)+timedelta(days=1)).isoformat(),
                maximum_requests=18,maximum_daily_requests=18,maximum_cost_microusd=0,minimum_interval_seconds=86400,
                source_version='discovery_then_lock',license_reference='Isolated workflow only; no live approval'),
                role='researcher',key='request',expected=201)
            approved=call('POST','/v1/authorization-requests/'+proposal['id']+'/decision',
                dict(action='approve',reason='Isolated non-executable approval'),key='approve',revision=proposal['revision'])
            call('POST','/v1/authorization-requests/'+proposal['id']+'/decision',
                dict(action='revoke',reason='Withdraw isolated workflow approval'),key='revoke',revision=approved['revision'])
            call('GET','/v1/worker/plans');call('GET','/v1/worker/history');call('GET','/v1/worker/budget')
            audit=call('GET','/v1/audit')
            employee=next(r for r in call('GET','/v1/employees')['items'] if r['value']['subject']=='researcher')
            body={k:v for k,v in employee['value'].items() if k!='preferences'};body['enabled']=False
            call('PUT','/v1/employees/'+employee['id'],body,key='disable',revision=employee['revision'])
            call('GET','/v1/me',role='researcher',expected=401)
            summary=dict(synthetic_identity=True,external_http_requests=0,local_process_started=True,
                loopback_operations=events,openapi_paths=len(schema['paths']),
                historical_candidates_read=len(leads['items']),review_export_records=job['value']['receipt']['exported_records'],
                review_csv_bytes=len(csv),sales_export_records=sales['value']['receipt']['exported_records'],
                audit_events=len(audit['items']),formal_databases_unchanged=True,
                workflow_approval_executable=approved['value']['executable'],directory=str(path))
    finally:
        process.terminate()
        try: process.wait(timeout=10)
        except subprocess.TimeoutExpired: process.kill();process.wait()
    after={n:database_snapshot(ROOT/'data'/n) for n in DATABASES}
    if before!=after: raise RuntimeError('formal_database_changed')
    output=ROOT/'data/diagnostics'/('m3_1_isolated_e2e_'+path.name.removeprefix('m3_1_demo_')+'.json')
    with output.open('x',encoding='utf-8') as stream: json.dump(summary,stream,indent=2)
    return dict({k:v for k,v in summary.items() if k!='loopback_operations'},evidence_file=str(output))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command',choices=['prepare','serve','demo'])
    parser.add_argument('--directory',type=Path);parser.add_argument('--port',type=int,default=8765)
    args=parser.parse_args()
    if args.command=='demo': print(json.dumps(demo(),indent=2));return
    if args.directory is None: parser.error('--directory required')
    if args.command=='prepare': print(json.dumps(prepare(args.directory,args.port)));return
    app,settings=application(args.directory)
    import uvicorn
    uvicorn.run(app,host=settings.host,port=settings.port,access_log=False,log_level='warning',
        proxy_headers=False,server_header=False,limit_concurrency=32)


if __name__=='__main__':
    try: main()
    except Exception:
        print(json.dumps(dict(error_code='isolated_management_demo_failed',external_http_requests=0)))
        raise SystemExit(2)
