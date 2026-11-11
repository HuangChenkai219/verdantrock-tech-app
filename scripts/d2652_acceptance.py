"""D26.5.2 opt-in, deterministic offline acceptance using the original Worker."""
from datetime import datetime, timedelta, timezone
import json
import sys
import threading
import time
from uuid import uuid4

import psutil
import uvicorn
from starlette.responses import JSONResponse

import d4_workspaces as ws
from d1_3_desktop import prepare
from d2651_acceptance import permits
from verdantrock_leads.worker.runtime import Worker

ROOT=ws.ROOT


class FixtureControl:
    """Controls only test time and step arrival. Service checks remain authoritative."""
    def __init__(self, directory):
        self.directory=directory
        self.lock=threading.Lock()
        self.last_tick=None

    def clock(self):
        return datetime.fromisoformat(ws.read_json(self.directory/'fixture-clock.json')['now'])

    def record(self, event, **values):
        with self.lock:
            with (self.directory/'fixture-events.jsonl').open('a',encoding='utf-8') as output:
                output.write(json.dumps(dict(event=event, at=datetime.now(timezone.utc).isoformat(),
                    clock=self.clock().isoformat(), **values),ensure_ascii=False)+'\n')

    def delay(self, context, seconds):
        row=context.service.run(context.execution_id)
        step=row['checkpoint'].get('step',0)+1
        self.record('step_arrival',run_id=context.execution_id,provider=row['spec']['provider'],
                    checkpoint=row['checkpoint'],step=step,worker_status=row['status'])
        while True:
            context.check()
            allowed=ws.read_json(self.directory/'fixture-permits.json')
            if row['spec']['provider']=='fixture_b' or allowed.get(context.execution_id,0)>=step:break
            context.stop.wait(.05)
        with context.service.store.connect() as con:
            usage=con.execute('SELECT id FROM provider_usage WHERE run_id=?',(context.execution_id,)).fetchone()
        if not usage:
            ticket=context.reserve_request('fixture_request',0)
            self.record('synthetic_handed_off',run_id=context.execution_id,usage_id=ticket)
            pending=ws.read_json(self.directory/'fixture-permits.json').get('pending_run')
            if pending==context.execution_id:
                self.record('synthetic_response_unknown',run_id=context.execution_id,usage_id=ticket)
                # Hold an already handed-off test request until the ordinary
                # control guard responds. Never release or repeat its Usage.
                while not context.stop.wait(.05):
                    context.check()
                context.check()
            context.service.ledger(context.execution_id,context.token).finish(ticket,'ok')
            context.service.acknowledge_request(context.execution_id,context.token,ticket,row['checkpoint'],0)

    def before_poll(self, service):
        plans=service.plans()
        state=dict(now=self.clock().isoformat(),emergency=service.emergency_state(),
                   due=[dict(plan_id=p['plan_id'],due=p['next_run_at']) for p in plans
                        if p['enabled'] and p['next_run_at']<=self.clock().isoformat()])
        if state!=self.last_tick:
            self.record('scheduler_poll',**state)
            self.last_tick=state


class AcceptanceWorker(Worker):
    def __init__(self,service,*,fixture_control,**options):
        super().__init__(service,**options)
        self.fixture_control=fixture_control

    def execute(self,context):
        if context.run['spec']['handler']!='offline_fixture':raise RuntimeError('synthetic_only')
        # The original runtime owns steps, checkpoints, leases and terminal state.
        context.delay=lambda seconds:self.fixture_control.delay(context,seconds)
        return super().execute(context)


def install_outbound_guard(control):
    def guard(event,args):
        if event=='socket.connect':
            address=args[1]
            if not isinstance(address,tuple) or address[0] not in {'127.0.0.1','::1'}:
                control.record('blocked_external_socket',address=str(address)[:100])
                raise PermissionError('D2652 external network prohibited')
        if event=='socket.getaddrinfo' and args[0] not in {'127.0.0.1','::1','localhost',None}:
            control.record('blocked_external_dns',host=str(args[0])[:100])
            raise PermissionError('D2652 external DNS prohibited')
    sys.addaudithook(guard)


def validate_workspace(directory):
    original=ws.read_json(ws.base_path()/'windows-dev-local.json')['workspace_id']
    if (directory==ws.workspace_path(original) or directory!=ws.workspace_path(directory.name[5:])
            or ws.read_json(directory/'d2652-profile.json')!={'synthetic':True,'mode':'inflight'}):
        raise ValueError('acceptance_workspace_scope_mismatch')


def setup(worker,management,actor):
    from verdantrock_leads.management.contracts import ConfigurationWrite
    from verdantrock_leads.worker.autonomy import CollectionControlService
    from verdantrock_leads.worker.autonomy_contracts import OfflineGrant,TaskDefinition
    control=CollectionControlService(worker,management,config_dir=ROOT/'config',
        fixture_step_delay_seconds=0,fixture_providers=['fixture','fixture_b'])
    worker.set_source_policy('fixture_b',approved=True,license_version='fixture-v1')
    rows=management.configuration(actor,'d2652-config',[
        ConfigurationWrite(kind='country',value=dict(code='SG',name='SG synthetic')),
        ConfigurationWrite(kind='industry',value=dict(key='ready_mix_concrete_manufacturer',name='D2652 industry')),
        ConfigurationWrite(kind='region',value=dict(country_code='SG',key='d2652',name='D2652 synthetic district',level='district')),
    ])['items']
    control.issue_grant(actor,'d2652-grant',OfflineGrant(employee_id=actor.employee_id,countries=['SG'],
        provider_ids=['fixture','fixture_b'],valid_from=worker.clock()-timedelta(minutes=1),
        valid_until=worker.clock()+timedelta(hours=4),max_requests=100,daily_max_requests=100,
        max_cost_microusd=0,daily_max_cost_microusd=0,maximum_runs=40,reason='D2652 isolated synthetic acceptance'))
    definition=dict(name='D2652 A same Run',targets=[dict(country_code='SG',regions=[rows[2]['id']])],
        industry_id=rows[1]['id'],provider_ids=['fixture'],target_new_valid=3,max_requests=10,daily_max_requests=10,
        max_cost_microusd=0,daily_max_cost_microusd=0,
        schedule=dict(enabled=False,timezone='UTC',local_times=['09:00:00']))
    first=control.create_task(actor,'d2652-same-run',TaskDefinition(**definition))['resource']
    automatic=control.create_task(actor,'d2652-auto',TaskDefinition(**(definition|dict(name='D2652 automatic slot',provider_ids=['fixture_b'],
        schedule=dict(enabled=True,timezone='UTC',local_times=['09:00:00'])))))['resource']
    return dict(task_id=first['task_id'],run_id=first['children'][0]['run_id'],automatic_task=automatic['task_id'],definition=definition)


def start(directory):
    from verdantrock_leads.api.app import create_app
    from verdantrock_leads.api.contracts import ApiSettings
    from verdantrock_leads.management.service import ManagementService
    validate_workspace(directory)
    config=ws.read_json(directory/'desktop-connection.json')
    settings=ApiSettings.model_validate(ws.read_json(directory/'settings.json'))
    if (settings.mode!='development' or settings.isolated_root!=directory or settings.worker_database!=directory/'worker.sqlite3'
            or settings.database!=directory/'leads.sqlite3' or settings.osm_database!=directory/'osm_leads.sqlite3'
            or settings.port!=config['port'] or settings.test_ingress):
        raise ValueError('acceptance_database_scope_mismatch')
    control=FixtureControl(directory)
    install_outbound_guard(control)
    management=ManagementService(directory/'management.sqlite3',isolated_root=directory)
    app=create_app(settings,management=management)
    worker=app.state.worker
    worker.clock=control.clock
    worker.collection_only=True
    if not (directory/'d2652-seed.json').exists():
        ws.atomic_json(directory/'d2652-seed.json',setup(worker,management,management.authenticate(config['token'])))

    @app.middleware('http')
    async def boundary(request,call_next):
        allowed=permits('controls',request.method,request.url.path)
        if request.method=='PUT' or request.url.path=='/v1/worker/plans' and request.method=='POST':
            allowed=False
        if not allowed:
            return JSONResponse(dict(api_version='lead-http.v1',request_id=str(uuid4()),error=dict(code='acceptance_scope_only',fields=[])),status_code=403)
        response=await call_next(request)
        if request.method!='GET':
            control.record('http_control',method=request.method,path=request.url.path,status=response.status_code,
                operation_id=request.headers.get('idempotency-key'),if_match=request.headers.get('if-match'))
        return response

    stop=threading.Event()
    server=uvicorn.Server(uvicorn.Config(app,host='127.0.0.1',port=config['port'],access_log=False,proxy_headers=False))
    threads=[threading.Thread(target=server.run,daemon=True)]
    for index in range(2):
        runner=AcceptanceWorker(worker,fixture_control=control,worker_id=f'd2652-fixture-{index}',stop_event=stop,
            before_poll=lambda:control.before_poll(worker))
        threads.append(threading.Thread(target=runner.serve,kwargs={'poll_seconds':.2},daemon=True))
    for thread in threads:thread.start()
    control.record('runtime_started',pid=psutil.Process().pid,worker_ids=['d2652-fixture-0','d2652-fixture-1'],external_network=False)
    return server,threads,stop


def launch(show_window,get_local_api):
    marker=ws.base_path()/'d2652-inflight.json'
    with ws.file_lock(ws.base_path()/'d2652-inflight.lock'):
        directory=None
        if marker.exists():
            previous=ws.read_json(marker);directory=ws.workspace_path(previous['workspace'])
            validate_workspace(directory)
            try:
                process=psutil.Process(previous['pid'])
                alive=process.create_time()==previous['born'] and process.is_running()
            except psutil.NoSuchProcess:alive=False
            if alive:
                if not {'--acceptance','inflight'}<=set(process.cmdline()):raise ValueError('acceptance_process_ownership_mismatch')
                config=ws.read_json(directory/'desktop-connection.json')
                if not ws.child_listening(process,config['port']):raise ValueError('acceptance_listener_ownership_mismatch')
                config.update(ws.refresh_session(directory,'admin'));ws.atomic_json(directory/'desktop-connection.json',config)
                get_local_api(config['port'],'/v1/session',token=config['token'])
                print(f'D2652 reused workspace {directory.name}, desktop {show_window(directory)}',flush=True)
                return
        if directory is None:
            directory=prepare(configuration_writes=True,fresh_business=True,fresh_osm=True)
            ws.atomic_json(directory/'d2652-profile.json',dict(synthetic=True,mode='inflight'))
            ws.atomic_json(directory/'fixture-clock.json',dict(now='2030-01-02T08:59:50+00:00'))
            ws.atomic_json(directory/'fixture-permits.json',{})
        validate_workspace(directory)
        config=ws.read_json(directory/'desktop-connection.json')
        ws.atomic_json(directory/'desktop-connection.json',dict(port=config['port'],development_only=True,
            control_writes=True,**ws.refresh_session(directory,'admin')))
        (directory/'d2652.stop').unlink(missing_ok=True)
        ws.atomic_json(marker,dict(workspace=directory.name[5:],pid=psutil.Process().pid,born=psutil.Process().create_time()))
        server,threads,stop=start(directory)
        deadline=time.monotonic()+30
        while not server.started and threads[0].is_alive() and time.monotonic()<deadline:time.sleep(.1)
        if not server.started:raise RuntimeError('acceptance_api_start_failed')
        get_local_api(config['port'],'/v1/session',token=ws.read_json(directory/'desktop-connection.json')['token'])
        print(f'D2652 ready workspace {directory.name}, desktop {show_window(directory)}',flush=True)
    try:
        while threads[0].is_alive() and not (directory/'d2652.stop').exists():time.sleep(.25)
    finally:
        stop.set();server.should_exit=True
        for thread in threads:thread.join(10)
