"""Owned, loopback-only D1.3 development supervisor; never modifies formal stores."""
from pathlib import Path
from datetime import datetime, timedelta, timezone
import argparse
import hashlib
import json
import os
import re
import socket
import subprocess
import sys
import threading
import time
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT/'src'), str(ROOT/'scripts')]
import m3_offline_tests  # Denies non-loopback DNS/socket and all requests transports.


def check_directory(directory):
    directory=Path(directory).resolve()
    if directory.parent != (ROOT/'data/test_tmp').resolve() or not directory.name.startswith('d1_3_'):
        raise ValueError('isolated_directory_required')
    return directory


def formal_hashes():
    return {n:hashlib.sha256((ROOT/'data'/n).read_bytes()).hexdigest() for n in ('leads.sqlite3','osm_leads.sqlite3','acra_tasks.sqlite3')}


def prepare(*,review_writes=False,export_writes=False):
    from m3_prepare_local import prepare as prepare_copies
    from verdantrock_leads.worker.service import WorkerService
    from verdantrock_leads.worker.contracts import TaskSpec, DailySchedule, StandingAuthorization
    from verdantrock_leads.worker.runtime import ExecutionContext
    from verdantrock_leads.lead_collection.contracts import CollectionScope, PlanLimits
    before=formal_hashes()
    directory=ROOT/'data/test_tmp'/('d1_3_'+str(uuid4()))
    with socket.socket() as sock:
        sock.bind(('127.0.0.1',0));port=sock.getsockname()[1]
    prepare_copies(directory,port=port)
    now=datetime.now(timezone.utc)
    service=WorkerService(directory/'worker.sqlite3')
    spec=TaskSpec(scope=CollectionScope(country_code='SG',region='sg_west_tile8',
        industries=['ready_mix_concrete_manufacturer'],purposes=['registry_identity'],providers=['fixture']),
        provider='fixture',handler='offline_fixture',schedule=DailySchedule(timezone='Asia/Singapore',
        local_time='09:00:00',anchor_date=(now+timedelta(days=1)).date()),
        limits=PlanLimits(max_requests=0),fixture_steps=3)
    def grant(plan):
        g=service.install_authorization(StandingAuthorization(scope_hash=plan['scope_hash'],authority_id=service.authority_id,
            valid_from=now-timedelta(minutes=5),valid_until=now+timedelta(hours=4),minimum_interval_seconds=1,
            maximum_runs=4,maximum_requests=1,maximum_cost_microusd=0,maximum_requests_per_run=1,maximum_requests_per_day=1,
            license_version='fixture-v1',actor='D1.3 ISOLATED FIXTURE',reference='Synthetic offline fixture; no external network authority'))
        service.bind_authorization(plan['plan_id'],g['authorization_id'])
    completed=service.create_plan(spec,enabled=True);grant(completed);service.trigger(completed['plan_id'],'d13_fixture_complete')
    blocked=service.create_plan(spec.model_copy(update={'fixture_steps':2}),enabled=True)
    service.trigger(blocked['plan_id'],'d13_fixture_blocked')
    # Public M2 APIs reproduce a conservative unknown-request checkpoint only in the new synthetic ledger.
    reconcile=service.create_plan(spec.model_copy(update={'fixture_steps':4,'limits':PlanLimits(max_requests=1)}),enabled=True)
    grant(reconcile)
    # Drain the two already-queued fixtures in the separate Worker process, not here.
    sessions=json.loads((directory/'dev-sessions.json').read_text())
    if export_writes:
        from verdantrock_leads.management.service import ManagementService
        from verdantrock_leads.management.identity import FixtureIdentityAdapter,VerifiedIdentity
        from verdantrock_leads.management.contracts import EmployeeWrite
        import secrets
        management=ManagementService.create(directory/'management.sqlite3',isolated_root=directory)
        adapter=FixtureIdentityAdapter();employees={};expiries=[]
        for role in ('researcher','admin','readonly','sales'):
            employee=management.bootstrap_employee(EmployeeWrite(issuer=adapter.issuer,subject=directory.name+'-'+role,
                display_name='ISOLATED D1.4-B '+role,role=role,countries=['SG']))
            challenge=management.challenge();code=secrets.token_urlsafe(32)
            adapter.register(code,VerifiedIdentity(adapter.issuer,employee['value']['subject']))
            session=management.login(challenge['state'],code,adapter)
            sessions['tokens'][role]=session['access_token'];expiries.append(session['expires_at']);employees[role]=employee['id']
        sessions['expires_at']=min(expiries)
        (directory/'dev-sessions.json').write_text(json.dumps(sessions),encoding='utf-8')
        (directory/'d14b-employees.json').write_text(json.dumps(employees),encoding='utf-8')
    if review_writes:
        identities=json.loads((directory/'identities.json').read_text(encoding='utf-8'))
        for identity in identities:
            identity['principal']['employee_id']='dev-d14a-'+directory.name[5:]+'-'+identity['principal']['role']
        (directory/'identities.json').write_text(json.dumps(identities),encoding='utf-8')
    for role in ('researcher','admin','readonly','sales'):
        target=directory if role=='researcher' else directory/role
        # Bridge accepts only the exact isolated root config name; alternate roles use sibling d1_3_* directories.
        if role!='researcher':
            target=directory.parent/(directory.name+'_'+role);target.mkdir()
        config=dict(port=port,token=sessions['tokens'][role],expires_at=sessions['expires_at'],development_only=True)
        if review_writes:config['review_writes']=True
        if export_writes:config['export_writes']=True
        (target/'desktop-connection.json').write_text(json.dumps(config),encoding='utf-8')
    config=json.loads((directory/'desktop-connection.json').read_text())
    for suffix,change in [('missing',{'token':''}),('invalid',{'token':'x'*40})]:
        target=directory.parent/(directory.name+'_'+suffix);target.mkdir()
        (target/'desktop-connection.json').write_text(json.dumps(config|change),encoding='utf-8')
    manifest=dict(directory=str(directory),port=port,formal_before=before,external_http_requests=0,
        fixture_plans={'completed':completed['plan_id'],'blocked':blocked['plan_id'],'reconciliation':reconcile['plan_id']},
        development_only=True,real_network_enabled=False,review_writes=review_writes,export_writes=export_writes)
    (directory/'d13-manifest.json').write_text(json.dumps(manifest,indent=2),encoding='utf-8')
    assert formal_hashes()==before
    return directory


def api_child(directory, *, locked=False):
    import asyncio
    import uvicorn
    from starlette.responses import JSONResponse
    from verdantrock_leads.api.app import create_app
    from verdantrock_leads.api.contracts import ApiSettings
    from verdantrock_leads.api.auth import DevelopmentIdentity
    settings=(ApiSettings(port=json.loads((directory/'desktop-connection.json').read_text())['port']) if locked else ApiSettings.model_validate_json((directory/'settings.json').read_text()))
    ids=[] if locked else [DevelopmentIdentity.model_validate(v) for v in json.loads((directory/'identities.json').read_text())]
    export_writes=not locked and json.loads((directory/'desktop-connection.json').read_text()).get('export_writes',False)
    management=None
    if export_writes:
        from verdantrock_leads.management.service import ManagementService
        management=ManagementService(directory/'management.sqlite3',isolated_root=directory)
    from verdantrock_leads.management.identity import FixtureIdentityAdapter
    app=create_app(settings,identities=ids,management=management,identity_adapter=FixtureIdentityAdapter() if management else None)
    review_writes=not locked and json.loads((directory/'desktop-connection.json').read_text()).get('review_writes',False)
    @app.middleware('http')
    async def read_only(request,call_next):
        if request.method!='GET':
            permitted=review_writes and request.method=='POST' and re.fullmatch(r'/v1/reviews/registrations/[0-9a-f-]{36}',request.url.path)
            if permitted:
                try:permitted=(await request.json()).get('dimension') in {'industry','production','factory'}
                except (ValueError,AttributeError):permitted=False
            if export_writes and request.method=='POST' and request.url.path=='/v1/exports':permitted=True
            if not permitted:
                return JSONResponse({'api_version':'lead-http.v1','error':{'code':'d14a_write_not_allowed' if review_writes else 'd13_read_only','fields':[]},'request_id':str(uuid4())},status_code=403)
        response=await call_next(request)
        if request.method=='POST':
            # Transport-only local fault fixture, never accepted from the renderer or business DTO.
            operation=request.headers.get('idempotency-key','')
            is_export=request.url.path=='/v1/exports'
            with (directory/('export-transport.jsonl' if is_export else 'review-transport.jsonl')).open('a',encoding='utf-8') as log:
                log.write(json.dumps({'operation_id':operation,'status':response.status_code})+'\n')
            faults=directory/('d14b-faults.json' if is_export else 'd14a-faults.json')
            if faults.is_file() and response.status_code in {200,202}:
                config=json.loads(faults.read_text(encoding='utf-8'))
                mode=config.pop(operation,None)
                if mode is None:mode=config.pop('next_success',None)
                if mode=='delay_after_commit':
                    faults.write_text(json.dumps(config),encoding='utf-8')
                    await asyncio.sleep(5)
        return response
    server=uvicorn.Server(uvicorn.Config(app,host='127.0.0.1',port=settings.port,access_log=False,
        log_level='error',proxy_headers=False,server_header=False))
    def stop():
        while not (directory/'api.stop').exists():time.sleep(.2)
        server.should_exit=True
    threading.Thread(target=stop,daemon=True).start();server.run()


def worker_child(directory):
    from verdantrock_leads.worker.service import WorkerService
    from verdantrock_leads.worker.runtime import Worker,ExecutionContext
    manifest=json.loads((directory/'d13-manifest.json').read_text())
    service=WorkerService(directory/'worker.sqlite3')
    worker=Worker(service,lease_seconds=3,heartbeat_seconds=.5)
    # Exactly the two synthetic, no-network fixture runs prepared by this supervisor.
    worker.run_once();worker.run_once()
    plan_id=manifest['fixture_plans']['reconciliation']
    service.trigger(plan_id,'d13_fixture_unknown');run=service.claim('d13_fixture_pending',lease_seconds=1)
    if run:
        context=ExecutionContext(service,run)
        context.reserve_request('fixture_request',0)
        time.sleep(1.2);service.recover()
    stop=threading.Event()
    def watch():
        while not (directory/'worker.stop').exists():time.sleep(.2)
        stop.set()
    threading.Thread(target=watch,daemon=True).start()
    # No provider registry exists. Only unconsumed fixture work could run; no real HTTP handler can execute.
    result=Worker(service,stop_event=stop).serve(poll_seconds=.3)
    (directory/'worker-receipt.json').write_text(json.dumps(result|{'external_http_requests':0,'synthetic':True}),encoding='utf-8')


def supervise(directory):
    directory=check_directory(directory)
    before=json.loads((directory/'d13-manifest.json').read_text())['formal_before']
    children=[]
    try:
        for name in ('api','worker'):
            log=(directory/(name+'.log')).open('w',encoding='utf-8')
            process=subprocess.Popen([sys.executable,'-B',str(Path(__file__).resolve()),name,'--directory',str(directory)],
                cwd=ROOT,stdout=log,stderr=log)
            children.append((name,process,log))
        (directory/'owned-processes.json').write_text(json.dumps({'supervisor_pid':os.getpid(),
            'children':{name:p.pid for name,p,_ in children},'created_at':datetime.now(timezone.utc).isoformat(),
            'ownership_id':directory.name,'external_http_requests':0},indent=2),encoding='utf-8')
        while not (directory/'stop').exists():
            if any(p.poll() is not None for _,p,_ in children):raise RuntimeError('owned_child_exited')
            time.sleep(.3)
    finally:
        for name,_,_ in children:(directory/(name+'.stop')).touch()
        for _,p,log in children:
            try:p.wait(timeout=12)
            except subprocess.TimeoutExpired:p.terminate();p.wait(timeout=5)
            log.close()
        (directory/'supervisor-receipt.json').write_text(json.dumps({'owned_children_stopped':True,
            'formal_databases_unchanged':formal_hashes()==before,'external_http_requests':0}),encoding='utf-8')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command',choices=['prepare','serve','api','locked','worker','stop'])
    parser.add_argument('--directory',type=Path)
    parser.add_argument('--review-writes',action='store_true',help='Only isolated D1.4-A registration review; never sales or scheduling')
    parser.add_argument('--export-writes',action='store_true',help='Isolated managed export only; no employee/configuration/scheduling writes')
    args=parser.parse_args()
    if args.command=='prepare':print(json.dumps({'directory':str(prepare(review_writes=args.review_writes,export_writes=args.export_writes))}))
    else:
        directory=check_directory(args.directory)
        if args.command=='serve':supervise(directory)
        elif args.command=='api':api_child(directory)
        elif args.command=='locked':api_child(directory,locked=True)
        elif args.command=='worker':worker_child(directory)
        else:(directory/'stop').touch()
