"""Opt-in Windows acceptance composition. The daily DEV_LOCAL pointer is never selected for writes."""
from datetime import datetime, timedelta, timezone
import hashlib
import re
import secrets
import threading
import time
from types import SimpleNamespace
from uuid import uuid4

import psutil

import d4_workspaces as ws
from d1_3_desktop import prepare

ROOT = ws.ROOT
EVIDENCE_SHA256 = '1267c1fd5d703275ba8c663c2ec79a2f5e81a4377adf3cd2cd98d4e3db1ae75f'
ID = r'[a-f0-9-]{36}'


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def evidence_store():
    path = ws.safe_path(ROOT / '.pytest-tmp/d265-target/test_original_unknown_run_and_0/worker.sqlite3')
    if not path.is_file() or digest(path) != EVIDENCE_SHA256:
        raise ValueError('prior_synthetic_evidence_unavailable')
    return path


def permits(mode, method, path):
    if method == 'GET':
        return True
    if mode != 'controls':
        return False
    if method == 'PUT':
        return bool(re.fullmatch('/v1/worker/plans/'+ID, path))
    return method == 'POST' and (path in {'/v1/worker/plans', '/v1/collection-control/tasks',
        '/v1/collection-control/emergency'} or bool(re.fullmatch(
        '/v1/worker/plans/'+ID+'/(enable|pause|trigger)|/v1/collection-control/tasks/'+ID+
        '/actions/(start|auto_enable|auto_disable|pause|continue|stop)', path)))


def validate_workspace(mode, directory):
    original = ws.read_json(ws.base_path()/'windows-dev-local.json')['workspace_id']
    if (directory == ws.workspace_path(original)
            or ws.workspace_path(directory.name[5:]) != directory
            or ws.read_json(directory/'d2651-profile.json') != {'synthetic':True, 'mode':mode}):
        raise ValueError('acceptance_workspace_scope_mismatch')


def setup_controls(worker, management, actor):
    from verdantrock_leads.management.contracts import ConfigurationWrite
    from verdantrock_leads.worker.autonomy import CollectionControlService
    from verdantrock_leads.worker.autonomy_contracts import OfflineGrant, TaskDefinition

    control = CollectionControlService(worker, management, config_dir=ROOT/'config', fixture_step_delay_seconds=10)
    def seed(kind, **value):
        return management.configuration(actor, 'd2651-'+kind, [ConfigurationWrite(kind=kind, value=value)])
    industry = seed('industry', key='ready_mix_concrete_manufacturer', name='D26.5.1 synthetic industry', priority=1)
    seed('country', code='SG', name='D26.5.1 synthetic Singapore')
    region = seed('region', country_code='SG', key='d2651_synthetic', name='D26.5.1 synthetic district', level='district')
    now = datetime.now(timezone.utc)
    control.issue_grant(actor, 'd2651-fixture-only', OfflineGrant(employee_id=actor.employee_id, countries=['SG'],
        provider_ids=['fixture'], valid_from=now-timedelta(minutes=1), valid_until=now+timedelta(hours=4),
        max_requests=0, daily_max_requests=0, max_cost_microusd=0, daily_max_cost_microusd=0,
        maximum_runs=20, reason='D26.5.1 synthetic offline acceptance'))
    return control.create_task(actor, 'd2651-control-task', TaskDefinition(name='D26.5.1 native synthetic task',
        targets=[dict(country_code='SG', regions=[region['id']])], industry_id=industry['id'], provider_ids=['fixture'],
        target_new_valid=3, max_requests=0, daily_max_requests=0, max_cost_microusd=0, daily_max_cost_microusd=0,
        schedule=dict(enabled=False, timezone='Asia/Singapore', local_times=['00:00:00'])))


def start(mode, directory):
    import uvicorn
    from starlette.responses import JSONResponse
    from verdantrock_leads.api.app import create_app
    from verdantrock_leads.api.auth import DevelopmentIdentity, Principal
    from verdantrock_leads.api.contracts import ApiSettings
    from verdantrock_leads.management.service import ManagementService
    from verdantrock_leads.worker.runtime import Worker

    validate_workspace(mode, directory)
    config = ws.read_json(directory/'desktop-connection.json')
    settings = ApiSettings.model_validate(ws.read_json(directory/'settings.json'))
    expected = dict(isolated_root=directory, database=directory/'leads.sqlite3',
                    osm_database=directory/'osm_leads.sqlite3', worker_database=directory/'worker.sqlite3',
                    config_dir=ROOT/'config')
    if (settings.mode != 'development' or settings.port != config['port'] or settings.test_ingress
            or any(ws.safe_path(getattr(settings, key)) != path for key, path in expected.items())):
        raise ValueError('acceptance_database_scope_mismatch')
    if mode == 'evidence':
        original = evidence_store()
        # The API only reads the original synthetic SQLite file. The empty lead
        # stores live alongside the evidence, in the isolated test root.
        # ApiSettings requires all three database paths within one isolated root.
        root = original.parent
        from verdantrock_leads.config import load_config
        from verdantrock_leads.multi_source.odbl_store import ODbLStore
        from verdantrock_leads.multi_source.service import migrate
        lead, osm = (ws.safe_path(root/name) for name in ('d2651-empty-leads.sqlite3', 'd2651-empty-osm.sqlite3'))
        if not lead.exists():
            local = load_config(ROOT/'config'); local.app.database_url = 'sqlite:///'+lead.as_posix(); migrate(local)
        if not osm.exists():
            ODbLStore(osm)
        settings = ApiSettings.model_validate(settings.model_dump() | dict(isolated_root=root,
            database=lead, osm_database=osm, worker_database=original))
        identities = [DevelopmentIdentity(token_sha256=hashlib.sha256(config['token'].encode()).hexdigest(),
            principal=Principal(employee_id='d2651-evidence-admin-fixture', role='admin', countries=['SG']),
            expires_at=config['expires_at'])]
        app = create_app(settings, identities=identities)
    else:
        management = ManagementService(directory/'management.sqlite3', isolated_root=directory)
        app = create_app(settings, management=management)
        if not (directory/'d2651-seed.json').exists():
            actor = management.authenticate(config['token'])
            task = setup_controls(app.state.worker, management, actor)
            ws.atomic_json(directory/'d2651-seed.json', {'task_id':task['resource_id']})

    @app.middleware('http')
    async def fixture_boundary(request, call_next):
        allowed = permits(mode, request.method, request.url.path)
        if allowed and (request.method == 'PUT' or request.url.path == '/v1/worker/plans' and request.method == 'POST'):
            try:
                body = await request.json()
                allowed = body.get('provider') == 'fixture' and body.get('handler') == 'offline_fixture'
            except (ValueError, AttributeError):
                allowed = False
        if not allowed:
            return JSONResponse(dict(api_version='lead-http.v1', request_id=str(uuid4()),
                                     error=dict(code='acceptance_scope_only', fields=[])), status_code=403)
        return await call_next(request)

    stop = threading.Event()
    server = uvicorn.Server(uvicorn.Config(app, host='127.0.0.1', port=config['port'], access_log=False,
                                          proxy_headers=False, server_header=False))
    server_thread = threading.Thread(target=server.run, daemon=True)
    worker_thread = None
    server_thread.start()
    if mode == 'controls':
        worker_thread = threading.Thread(target=Worker(app.state.worker, stop_event=stop).serve,
                                         kwargs={'poll_seconds':.3}, daemon=True)
        worker_thread.start()
    return server, server_thread, stop, worker_thread


def launch(mode, show_window, get_local_api):
    marker = ws.base_path()/f'd2651-{mode}.json'
    with ws.file_lock(ws.base_path()/f'd2651-{mode}.lock'):
        directory = None
        if marker.exists():
            previous = ws.read_json(marker)
            directory = ws.workspace_path(previous['workspace'])
            validate_workspace(mode, directory)
            try:
                process = psutil.Process(previous['pid'])
                live = process.create_time() == previous['born'] and process.is_running()
            except psutil.NoSuchProcess:
                live = False
            if live:
                if not {'--acceptance', mode} <= set(process.cmdline()):
                    raise ValueError('acceptance_process_ownership_mismatch')
                config = ws.read_json(directory/'desktop-connection.json')
                if not ws.child_listening(process, config['port']):
                    raise ValueError('acceptance_listener_ownership_mismatch')
                if mode == 'controls':
                    config.update(ws.refresh_session(directory, 'admin'))
                    ws.atomic_json(directory/'desktop-connection.json', config)
                get_local_api(config['port'], '/v1/session', token=config['token'])
                print(f'Acceptance {mode} · {directory.name} · window {show_window(directory)} · reopened', flush=True)
                return
        if mode == 'evidence':
            evidence_store()
        if directory is None:
            directory = prepare(configuration_writes=True, fresh_business=True, fresh_osm=True)
            ws.atomic_json(directory/'d2651-profile.json', {'synthetic':True, 'mode':mode})
        validate_workspace(mode, directory)
        (directory/'d2651.stop').unlink(missing_ok=True)
        config = ws.read_json(directory/'desktop-connection.json')
        session = (ws.refresh_session(directory, 'admin') if mode=='controls' else
                   dict(token=secrets.token_urlsafe(32),expires_at=(datetime.now(timezone.utc)+timedelta(hours=8)).isoformat()))
        ws.atomic_json(directory/'desktop-connection.json', dict(port=config['port'], **session,
            development_only=True, control_writes=mode=='controls'))
        ws.atomic_json(marker, dict(workspace=directory.name[5:], pid=psutil.Process().pid, born=psutil.Process().create_time()))
        server, server_thread, stop, worker_thread = start(mode, directory)
        try:
            deadline = time.monotonic()+30
            while not server.started and server_thread.is_alive() and time.monotonic()<deadline:
                time.sleep(.1)
            if not server.started:
                raise ValueError('acceptance_api_start_failed')
            config = ws.read_json(directory/'desktop-connection.json')
            if not ws.child_listening(SimpleNamespace(pid=psutil.Process().pid),config['port']):
                raise ValueError('acceptance_listener_ownership_mismatch')
            get_local_api(config['port'], '/v1/session', token=config['token'])
            print(f'Acceptance {mode} · {directory.name} · window {show_window(directory)} · ready', flush=True)
        except BaseException:
            stop.set(); server.should_exit = True
            raise
    try:
        while server_thread.is_alive() and not (directory/'d2651.stop').exists():
            time.sleep(.25)
    finally:
        stop.set(); server.should_exit = True
        server_thread.join(10)
        if worker_thread is not None:
            worker_thread.join(10)
