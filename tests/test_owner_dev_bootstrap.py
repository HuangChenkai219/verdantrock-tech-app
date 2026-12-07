"""The normal Windows launcher may provision only the registered local workspace."""
from datetime import datetime, timedelta, timezone
import importlib
import json
from pathlib import Path
import sqlite3
import sys
from uuid import uuid4

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import d4_workspaces as ws
import windows_dev
from verdantrock_leads.management.contracts import EmployeeWrite
from verdantrock_leads.management.identity import FixtureIdentityAdapter, VerifiedIdentity
from verdantrock_leads.management.service import ManagementService


@pytest.fixture
def workspace(tmp_path, monkeypatch):
    root = tmp_path / 'project'
    monkeypatch.setattr(ws, 'ROOT', root)
    directory = root / 'data' / 'test_tmp' / ('d1_3_' + str(uuid4()))
    directory.mkdir(parents=True)
    (directory / 'settings.json').write_text(json.dumps(dict(
        isolated_root=str(directory), database=str(directory / 'leads.sqlite3'),
        osm_database=str(directory / 'osm_leads.sqlite3'), worker_database=str(directory / 'worker.sqlite3'),
        config_dir=str(root / 'config'), mode='development', host='127.0.0.1', port=18765)), encoding='utf-8')
    flags = {flag: flag in windows_dev.LOCAL_FLAGS for flag in ws.FLAGS}
    ws.atomic_json(directory / 'd13-manifest.json',
                   dict(flags, directory=str(directory), development_only=True, real_network_enabled=False))
    service = ManagementService.create(directory / 'management.sqlite3', isolated_root=directory)
    employees = {}
    for role in ('admin', 'researcher'):
        employees[role] = service.bootstrap_employee(EmployeeWrite(
            issuer=FixtureIdentityAdapter.issuer, subject=directory.name + '-' + role,
            display_name=role, role=role, countries=['SG']))['id']
    tokens = {role: service.verified_session(VerifiedIdentity(
        FixtureIdentityAdapter.issuer, directory.name + '-' + role)) for role in employees}
    ws.atomic_json(directory / 'd14b-employees.json', employees)
    ws.atomic_json(directory / 'desktop-connection.json', dict(
        flags, port=18765, development_only=True, token=tokens['admin']['access_token'],
        expires_at=tokens['admin']['expires_at']))
    marker = dict(profile='DEV_LOCAL', workspace_id=directory.name[5:])
    ws.atomic_json(directory / windows_dev.LOCAL_MARKER, marker)
    ws.atomic_json(ws.base_path() / 'windows-dev-local.json', marker)
    return directory, service, employees, tokens


def bindings(service):
    with service.connect() as con:
        return con.execute(
            "SELECT id, value FROM objects WHERE kind='owner_identity' ORDER BY id"
        ).fetchall()


def dev_owner(monkeypatch, sid='a' * 64):
    assert importlib.util.find_spec('dev_local_owner') is not None, 'DEV_LOCAL Owner login is missing'
    module = importlib.import_module('dev_local_owner')
    monkeypatch.setattr(module, 'current_windows_sid_sha256', lambda: sid)
    return module.DevLocalOwner


def _bound_review_registry(directory, service, worker_authority):
    from verdantrock_leads.b2b_sources.acra.rights_revisions import RightsRegistry

    return RightsRegistry(service,dict(workspace_id=directory.name[5:],candidate_authority=str(uuid4()),
        candidate=str(directory/'acra-c-pilot-candidates.sqlite3'),protocol=str(directory/'acra-c-pilot-protocol.sqlite3'),
        worker_authority=worker_authority))


def test_safe_start_uses_existing_owner_and_only_exposes_read_only_api(workspace, monkeypatch):
    from fastapi.testclient import TestClient
    from dev_safe_start import create_safe_api

    directory, _, employees, _ = workspace
    owner = dev_owner(monkeypatch)(directory)
    config = ws.read_json(directory / 'desktop-connection.json')
    config.update(owner.session(config))
    before = (directory / 'management.sqlite3').read_bytes()
    app = create_safe_api(directory, config)
    with TestClient(app) as client:
        assert client.get('/v1/health').json()['data']['worker_state'] == 'WORKER_DISABLED'
        assert client.get('/v1/session').status_code == 401
        headers = {'Authorization': 'Bearer ' + config['token']}
        assert client.get('/v1/session', headers=headers).json()['data']['employee_id'] == employees['admin']
        profile = client.get('/v1/me', headers=headers).json()['data']
        assert profile['id'] == employees['admin'] and profile['value']['issuer'].endswith('/windows-owner/v1')
        assert 'subject' not in profile['value']
        assert client.get('/v1/owner/desktop-status', headers=headers).json()['data']['enrolled'] is True
        missing = client.get('/v1/worker/plans', headers=headers)
        assert missing.status_code == 404
        assert missing.json()['error']['code'] == 'safe_start_route_unavailable'
        assert client.post('/v1/worker/plans', headers=headers).status_code == 403
        assert client.post('/v1/auth/logout', headers=headers).status_code == 403
    assert (directory / 'management.sqlite3').read_bytes() == before


def test_safe_start_refuses_missing_or_expired_owner_without_provision(workspace, monkeypatch):
    from dev_safe_start import create_safe_api

    directory, _, _, _ = workspace
    owner = dev_owner(monkeypatch)(directory)
    config = ws.read_json(directory / 'desktop-connection.json')
    with pytest.raises(ws.WorkspaceError, match='existing_owner_session_required'):
        create_safe_api(directory, config)
    config.update(owner.session(config))
    config['expires_at'] = '2000-01-01T00:00:00+00:00'
    with pytest.raises(ws.WorkspaceError, match='existing_owner_session_required'):
        create_safe_api(directory, config)


def test_normal_workbench_summary_uses_owner_scope_and_reports_unavailable_metrics_as_unknown(workspace, monkeypatch):
    from fastapi.testclient import TestClient
    from dev_safe_start import create_safe_api
    from verdantrock_crm.repository import CrmRepository
    from verdantrock_leads.worker.service import WorkerService

    directory, service, _, _ = workspace
    owner = dev_owner(monkeypatch)(directory)
    config = ws.read_json(directory / 'desktop-connection.json')
    config.update(owner.session(config))
    worker = WorkerService.create(directory / 'worker.sqlite3')
    CrmRepository.create(directory/'crm.sqlite3',isolated_root=directory)
    rights = _bound_review_registry(directory,service,worker.authority_id)
    app = create_safe_api(directory, config, candidate_stores={'rights_registry': rights}, operational=True)
    endpoint = '/v1/experience/summary'
    headers = {'Authorization': 'Bearer ' + config['token']}
    with TestClient(app) as client:
        assert client.get(endpoint, params={'country_code': 'SG'}).status_code == 401
        assert client.get(endpoint, params={'country_code': 'MY'}, headers=headers).status_code == 403
        result = client.get(endpoint, params={'country_code': 'SG'}, headers=headers)
        assert result.status_code == 200
        summary = result.json()['data']
        assert summary['candidate_count'] is None and summary['pending_review'] is None
        assert summary['active_runs'] == 0 and summary['needs_reconciliation'] == 0
        assert summary['daily_acra_budget']['used'] == 0
        assert summary['formal_leads'] == 0 and summary['converted_leads'] == 0
        assert summary['recent_runs'] == [] and summary['network_requests'] == 0
        assert client.post(endpoint, headers=headers).status_code == 403


def test_normal_host_unlinks_fixture_lead_with_version_and_receipt(workspace, monkeypatch):
    from fastapi.testclient import TestClient
    import dev_safe_start
    from verdantrock_crm.repository import CrmRepository
    from verdantrock_leads.api.auth import Principal
    from verdantrock_leads.lead_collection.contracts import stable_id
    from verdantrock_leads.lead_collection.formal_leads import DestinationReview
    from verdantrock_leads.worker.service import WorkerService

    directory, management, employees, _ = workspace
    owner = dev_owner(monkeypatch)(directory)
    config = ws.read_json(directory / 'desktop-connection.json')
    config.update(owner.session(config))
    worker = WorkerService.create(directory / 'worker.sqlite3')
    CrmRepository.create(directory / 'crm.sqlite3', isolated_root=directory)
    rights = _bound_review_registry(directory, management, worker.authority_id)
    actor = Principal(employee_id=employees['admin'], role='admin', countries=['SG'])
    uen, dataset = '202600001A', 'd_c0650f23e94c42e7a20921f4c5b75c24'
    enterprise = stable_id('registered_entity', 'SG-ACRA', uen)
    fixture = dict(enterprise_id=enterprise, country_code='SG', uen=uen, name='Isolated Fixture Enterprise',
                   dataset_ids=[dataset], source_revision='test-fixture', synthetic=True, identity_confirmed=True,
                   commercial_relevance=True, identity_conflict=False)
    batch_uen='202600002A'
    batch_entity=stable_id('registered_entity','SG-ACRA',batch_uen)
    batch_fixture=dict(fixture,enterprise_id=batch_entity,uen=batch_uen,automatic_commercial_relevance=True)
    sources={enterprise:fixture,batch_entity:batch_fixture}
    install = dev_safe_start.install_formal_leads

    def install_fixture(app, *, service, **kwargs):
        assert service.management.path == directory / 'management.sqlite3'
        service.synthetic = True
        service.source = sources.get
        service.source_many = lambda identities: {identity:sources.get(identity) for identity in identities}
        service.admission_cohort = lambda: {batch_entity:batch_fixture}
        if kwargs['allow_admission']:
            service.review_destination(actor, str(uuid4()), DestinationReview(
                dataset_id=dataset, review_reference='isolated fixture rights',
                expires_at=datetime.now(timezone.utc) + timedelta(days=1),
                lead_fields=['name', 'registration_id'], crm_fields=['name', 'registration_id']))
        install(app, service=service, **kwargs)

    monkeypatch.setattr(dev_safe_start, 'install_formal_leads', install_fixture)
    stores = {'rights_registry': rights}
    auth = {'Authorization': 'Bearer ' + config['token']}

    def versioned(revision):
        return auth | {'If-Match': revision, 'Idempotency-Key': str(uuid4())}

    app = dev_safe_start.create_safe_api(directory, config, candidate_stores=stores, operational=True)
    with TestClient(app) as client:
        admission = f'/v1/formal-leads/{enterprise}/admission'
        etag = client.get(admission, headers=auth).headers['ETag']
        admitted = client.post(f'/v1/formal-leads/{enterprise}/admit', headers=versioned(etag),
                               json={'confirmed': True})
        assert admitted.status_code == 201
        lead = admitted.json()['data']['id']
        batch_path='/v1/formal-leads/batch-admission'
        batch_preview=client.get(batch_path,headers=auth)
        assert batch_preview.json()['data']['eligible']==1
        batch_headers=versioned(batch_preview.headers['ETag'])
        batch=client.post(batch_path,headers=batch_headers,json={'confirmed':True})
        assert batch.status_code==201 and batch.json()['data']['admitted']==1
        batch_operation=batch_headers['Idempotency-Key']
        assert client.get(batch_path+'/operations/'+batch_operation,headers=auth).json()['data']==batch.json()['data']
        followups = f'/v1/formal-leads/{lead}/followups'
        revision = client.get(followups, headers=auth).headers['ETag']
        note = {'stage': 'qualifying', 'priority': 'high', 'outcome': 'internal_review',
                'next_followup_on': (datetime.now(timezone.utc).date() + timedelta(days=2)).isoformat()}
        saved = client.post(followups, headers=versioned(revision), json=note)
        assert saved.status_code == 201
        link = client.post('/v1/crm/lead-links', headers=versioned('"0"'),
                           json={'lead_id': lead, 'confirmed': True, 'reason': 'Isolated fixture association'})
        assert link.is_success
        link = link.json()['data']
        customer = link['value']['customer_id']
        path = f"/v1/crm/lead-links/{link['id']}/unlink"
        payload = {'reason': 'Isolated fixture relationship correction'}
        headers = versioned('"' + link['revision'] + '"')
        bad_actor = headers | {'Authorization': 'Bearer WRONG_ISOLATED_OWNER'}
        assert client.post(path, headers=bad_actor, json=payload).status_code == 401
        stale = client.post(path, headers=versioned('"0"'), json=payload)
        assert stale.status_code == 409 and stale.json()['error']['code'] == 'revision_conflict'
        undo = client.post(path, headers=headers, json=payload)
        assert undo.status_code == 200
        receipt = undo.json()['data']
        assert receipt['id'] == link['id'] and receipt['value']['active'] is False
        assert client.post(path, headers=headers, json=payload).json()['data'] == receipt
        history = client.get('/v1/crm/lead-links', params={'lead_id': lead}, headers=auth).json()['data']
        assert len(history['items']) == 1 and not history['items'][0]['value']['active']
        assert client.get(f'/v1/crm/customers/{customer}', headers=auth).status_code == 200
        assert client.get(f'/v1/formal-leads/{lead}', headers=auth).json()['data']['state'] == 'prospect'
        retained = client.get(followups, headers=auth).json()['data']['items']
        assert len(retained) == 1 and retained[0]['id'] == saved.json()['data']['id']
        assert retained[0]['outcome'] == 'internal_review'

    safe_app = dev_safe_start.create_safe_api(directory, config, candidate_stores=stores)
    with TestClient(safe_app) as client:
        blocked = client.post(path, headers=headers, json=payload)
        assert blocked.status_code == 403 and blocked.json()['error']['code'] == 'dev_local_safe_start_read_only'
        forbidden=client.post(batch_path,headers=batch_headers,json={'confirmed':True})
        assert forbidden.status_code==403 and forbidden.json()['error']['code']=='dev_local_safe_start_read_only'


def test_safe_launcher_serves_session_without_spawning_worker(workspace, monkeypatch):
    import socket
    from verdantrock_leads.worker.service import WorkerService

    directory, _, employees, _ = workspace
    owner = dev_owner(monkeypatch)(directory)
    with socket.socket() as sock:
        sock.bind(('127.0.0.1', 0))
        port = sock.getsockname()[1]
    for name in ('settings.json', 'desktop-connection.json'):
        data = ws.read_json(directory / name)
        ws.atomic_json(directory / name, data | {'port': port})
    config = ws.read_json(directory / 'desktop-connection.json')
    config.update(owner.session(config))
    ws.atomic_json(directory / 'desktop-connection.json', config)
    for name in ('worker.sqlite3', 'leads.sqlite3', 'crm.sqlite3', 'material.sqlite3'):
        with sqlite3.connect(directory / name) as con:
            con.execute('CREATE TABLE history(id TEXT PRIMARY KEY, state TEXT)')
            con.executemany('INSERT INTO history VALUES(?, ?)', [('1','queued'), ('2','queued'),
                           ('3','needs_reconciliation'), ('usage-1','reserved')])
    before = {p.name: p.read_bytes() for p in directory.glob('*.sqlite3')}
    launched = []

    def no_worker(*args, **kwargs):
        pytest.fail('safe start attempted to spawn a process or assemble WorkerService')

    def desktop(path, executable, *, safe_start, follow_window):
        assert path == directory and safe_start is True and follow_window is False
        health = windows_dev.get_local_api(port, '/v1/health')['data']
        assert health['worker_state'] == 'WORKER_DISABLED' and health['scheduler_enabled'] is False
        assert health['acra_scheduler_host'] is False and health['acra_worker_mode']=='scoped_on_demand'
        session = windows_dev.get_local_api(port, '/v1/session', token=config['token'])['data']
        assert session['employee_id'] == employees['admin']
        with pytest.raises(ws.WorkspaceError, match='workspace_busy'):
            with ws.file_lock(directory / 'd4-run.lock'):
                pytest.fail('normal supervisor could run concurrently')
        launched.append(True)

    monkeypatch.setattr(sys, 'argv', ['windows_dev.py'])
    monkeypatch.setattr(windows_dev, 'check_artifact', lambda: {})
    monkeypatch.setattr(windows_dev, 'existing_dev_window', lambda *args: None)
    monkeypatch.setattr(windows_dev, 'show_window', desktop)
    monkeypatch.setattr(windows_dev.subprocess, 'Popen', no_worker)
    monkeypatch.setattr(WorkerService, '__init__', no_worker)
    assert windows_dev.main() == 0
    assert launched == [True]
    assert ws.port_available(port)
    assert {p.name: p.read_bytes() for p in directory.glob('*.sqlite3')} == before


@pytest.mark.parametrize('args,profile',[
    ([], 'SAFE_START'), (['--safe-start'],'SAFE_START'), (['--normal'],'DEV_LOCAL_NORMAL'),
    (['--worker-enabled'],None), (['--normal','--prepare-only'],None),
])
def test_acra_listener_accepts_only_exact_scoped_launcher_arguments(monkeypatch,args,profile):
    import psutil
    from types import SimpleNamespace
    import dev_acra_c_readiness as readiness

    listener=SimpleNamespace(status=psutil.CONN_LISTEN,laddr=('127.0.0.1',51000),pid=147)
    process=SimpleNamespace(pid=147,create_time=lambda:120.0,cmdline=lambda:[
        'python.exe',str(readiness.ROOT/'scripts'/'windows_dev.py'),*args])
    monkeypatch.setattr(psutil,'net_connections',lambda *,kind:[listener])
    monkeypatch.setattr(psutil,'Process',lambda pid:process)
    if profile:
        assert readiness.safe_listener(51000)==(147,120.0,profile)
    else:
        with pytest.raises(ValueError,match='acra_readiness_listener_unverified'):
            readiness.safe_listener(51000)


def test_owner_login_startup_registry_writes_exact_value_and_protects_conflict():
    from contextlib import nullcontext
    from types import SimpleNamespace
    from dev_windows_login_startup import _VALUE, _write

    values={}
    def query(key,name):
        if name not in key:
            raise FileNotFoundError
        return key[name]

    api=SimpleNamespace(REG_SZ=1,HKEY_CURRENT_USER=2,KEY_QUERY_VALUE=4,KEY_SET_VALUE=8,
        CreateKeyEx=lambda *_:nullcontext(values),QueryValueEx=query,
        SetValueEx=lambda key,name,_reserved,kind,value:key.update({name:(value,kind)}),
        DeleteValue=lambda key,name:key.pop(name))
    command=r'"C:\Project path\pythonw.exe" -I -X utf8 "C:\Project path\windows_dev.py" --normal'
    _write(True,'off',api,command)
    assert values=={_VALUE:(command,api.REG_SZ)}
    with pytest.raises(ValueError,match='windows_login_startup_changed'):
        _write(False,'off',api,command)
    _write(False,'on',api,command)
    assert not values
    values[_VALUE]=('preexisting command',api.REG_SZ)
    with pytest.raises(ValueError,match='windows_login_startup_changed'):
        _write(True,'off',api,command)
    assert values[_VALUE][0]=='preexisting command'


@pytest.mark.parametrize(('integrity','code'),[
    (4096,'windows_login_startup_low_integrity'),
    (8192,'windows_login_startup_registry_access_denied'),
])
def test_login_startup_checks_integrity_and_access_before_owner_prompt(monkeypatch, tmp_path, integrity, code):
    from types import SimpleNamespace
    import winreg
    import dev_windows_login_startup as startup

    monkeypatch.setattr(startup, 'DevLocalOwner', lambda *_a, **_k: SimpleNamespace(require_existing=lambda _: True))
    monkeypatch.setattr(startup, 'safe_listener', lambda _: (996,1.0,'DEV_LOCAL_NORMAL'))
    monkeypatch.setattr(startup, 'get_local_api', lambda *_: {'data':{'startup_profile':'DEV_LOCAL_NORMAL'}})
    monkeypatch.setattr(startup, 'login_startup_status', lambda: 'off')
    monkeypatch.setattr(startup, 'current_integrity_rid', lambda: integrity)

    def denied(*_):
        assert integrity==8192
        raise PermissionError(13,'denied')

    monkeypatch.setattr(winreg, 'OpenKey', denied)
    with pytest.raises(ValueError,match=code):
        startup.review_login_startup(tmp_path,{'port':51000},True,lambda *_: pytest.fail('unexpected Owner prompt'))


def test_normal_launcher_reports_actual_scheduler_host_without_dispatch(workspace,monkeypatch):
    import socket
    import dev_acra_automation as automation
    import dev_acra_c_review as review_module
    from verdantrock_crm.repository import CrmRepository

    directory,management,_,_=workspace
    owner=dev_owner(monkeypatch)(directory)
    CrmRepository.create(directory/'crm.sqlite3',isolated_root=directory)
    with socket.socket() as sock:
        sock.bind(('127.0.0.1',0))
        port=sock.getsockname()[1]
    for name in ('settings.json','desktop-connection.json'):
        data=ws.read_json(directory/name)
        ws.atomic_json(directory/name,data|{'port':port})
    configuration=ws.read_json(directory/'desktop-connection.json')
    configuration.update(owner.session(configuration))
    ws.atomic_json(directory/'desktop-connection.json',configuration)
    observed=[]

    def desktop(*args,**kwargs):
        result=windows_dev.get_local_api(port,'/v1/health')['data']
        observed.append(result)

    def no_dispatch(*args,**kwargs):
        pytest.fail('the idle host accessed the scheduler dispatch path')

    monkeypatch.setattr(sys,'argv',['windows_dev.py','--normal'])
    monkeypatch.setattr(windows_dev,'check_artifact',lambda:{})
    monkeypatch.setattr(automation,'check_artifact',lambda:{})
    monkeypatch.setattr(windows_dev,'existing_dev_window',lambda *args:None)
    monkeypatch.setattr(automation,'existing_dev_window',lambda *args:None)
    monkeypatch.setattr(automation,'background_enabled',lambda *args:False)
    monkeypatch.setattr(automation,'wide_background_enabled',lambda *args:False)
    monkeypatch.setattr(automation,'scheduled_tick',no_dispatch)
    monkeypatch.setattr(windows_dev,'show_window',desktop)
    registry=_bound_review_registry(directory,management,str(uuid4()))
    monkeypatch.setattr(review_module,'actual_stores',lambda *args:{'rights_registry':registry})

    assert windows_dev.main()==0
    assert len(observed)==1 and observed[0]['startup_profile']=='DEV_LOCAL_NORMAL'
    assert observed[0]['acra_scheduler_host'] is True
    assert observed[0]['worker_state']=='WORKER_DISABLED' and observed[0]['acra_worker_mode']=='scoped_on_demand'
    assert observed[0]['real_network_enabled'] is False
    assert ws.port_available(port)


def test_safe_desktop_uses_existing_connection_and_waits_for_exit(workspace, monkeypatch):
    from types import SimpleNamespace

    directory, _, _, _ = workspace
    observed = []
    executable = directory / 'desktop.exe'

    def popen(args, *, env, **kwargs):
        assert args == [str(executable)]
        assert env['VERDANTROCK_D13_CONFIG'] == str(directory / 'desktop-connection.json')
        assert Path(env['WEBVIEW2_USER_DATA_FOLDER']).name.startswith('dev-local-safe-webview-')
        return SimpleNamespace(pid=123, wait=lambda: observed.append('closed') or 0)

    monkeypatch.setattr(windows_dev, 'existing_dev_window', lambda *args: None)
    monkeypatch.setattr(windows_dev.subprocess, 'Popen', popen)
    monkeypatch.setattr(windows_dev, 'wait_for_window', lambda *args, **kwargs: observed.append('visible'))
    assert windows_dev.show_window(directory, executable, safe_start=True) == 123
    assert observed == ['visible', 'closed']


def test_acra_pilot_confirmation_records_three_decisions_atomically(workspace, monkeypatch):
    from dev_acra_c_pilot import preview, confirm
    from verdantrock_leads.lead_collection.contracts import fingerprint
    from verdantrock_leads.worker.service import WorkerService

    directory, service, employees, _ = workspace
    WorkerService.create(directory / 'worker.sqlite3')
    owner = dev_owner(monkeypatch)(directory)
    config = ws.read_json(directory / 'desktop-connection.json')
    config.update(owner.session(config))
    draft = preview(owner, config, str(uuid4()))
    with pytest.raises(ws.WorkspaceError, match='acra_pilot_confirmation_mismatch'):
        confirm(owner, config, draft, 'invalid')
    result = confirm(owner, config, draft, fingerprint(draft))
    assert confirm(owner, config, draft, fingerprint(draft)) == result
    assert result['owner_employee_id'] == employees['admin']
    assert len(result['decisions']) == 3 and result['send_enabled'] is False
    with service.connect() as con:
        assert con.execute("SELECT count(*) FROM objects WHERE kind='acra_c_pilot_decision'").fetchone()[0] == 3
        assert con.execute("SELECT count(*) FROM audit WHERE action LIKE 'acra_c_pilot_decision_%'").fetchone()[0] == 3
        assert con.execute("SELECT count(*) FROM objects WHERE kind='owner_identity'").fetchone()[0] == 1


def test_acra_pilot_rejects_scope_drift_and_rolls_back_partial_bundle(workspace, monkeypatch):
    from dev_acra_c_pilot import preview, confirm
    from verdantrock_leads.api.auth import ApiError
    from verdantrock_leads.lead_collection.contracts import fingerprint
    from verdantrock_leads.worker.service import WorkerService

    directory, service, _, _ = workspace
    WorkerService.create(directory / 'worker.sqlite3')
    owner = dev_owner(monkeypatch)(directory)
    config = ws.read_json(directory / 'desktop-connection.json')
    config.update(owner.session(config))
    draft = preview(owner, config, str(uuid4()))
    modified = draft | {'columns': draft['columns'] + ['postal_code']}
    with pytest.raises(ws.WorkspaceError, match='scope_changed_or_expired'):
        confirm(owner, config, modified, fingerprint(modified))
    insert = owner.service._insert

    def fail_third(con, kind, actor, value, natural):
        if kind == 'acra_c_pilot_decision' and value['action'] == 'execution':
            raise ApiError('operation_conflict',409)
        return insert(con, kind, actor, value, natural)

    monkeypatch.setattr(owner.service, '_insert', fail_third)
    with pytest.raises(ApiError, match='operation_conflict'):
        confirm(owner, config, draft, fingerprint(draft))
    with service.connect() as con:
        assert con.execute("SELECT count(*) FROM objects WHERE kind='acra_c_pilot_decision'").fetchone()[0] == 0
        assert con.execute("SELECT count(*) FROM commands WHERE operation_id=?", (draft['operation_id'],)).fetchone()[0] == 0


def test_acra_readiness_stages_only_a_disabled_plan_and_audits_owner_scope(workspace, monkeypatch):
    import dev_acra_c_readiness as readiness
    from dev_acra_c_pilot import confirm, show_review
    from verdantrock_leads.lead_collection.contracts import fingerprint
    from verdantrock_leads.worker.contracts import WorkerError
    from verdantrock_leads.worker.service import WorkerService

    directory, management, employees, _ = workspace
    monkeypatch.setattr(readiness, 'OWNER_ID', employees['admin'])
    worker = WorkerService.create(directory/'worker.sqlite3')
    owner = dev_owner(monkeypatch)(directory)
    connection = ws.read_json(directory/'desktop-connection.json')
    connection.update(owner.session(connection))
    draft, stores = readiness.prepare(owner, connection)
    assert readiness.prepare(owner, connection) == (draft, stores)
    assert draft['pilot']=='OSS-01.5.2.3' and draft['authorization_id'] is None
    assert draft['execution_id'] and draft['live_version'] is None and draft['schema_sha256'] is None
    assert not worker.plan(draft['plan_id'])['enabled']
    with pytest.raises(WorkerError, match='authorization_scope'):
        worker.set_enabled(draft['plan_id'], True)
    with pytest.raises(WorkerError, match='authorization_scope'):
        worker.bind_authorization(draft['plan_id'], 'old-grant')
    with pytest.raises(WorkerError, match='plan_paused'):
        worker.trigger(draft['plan_id'], draft['operation_id'])
    assert worker.history()==[] and worker.authorizations()==[]
    assert worker.tick()==[] and worker.budget()['requests']==0
    assert not show_review(draft,record_review=True,dialog=lambda *args:7)
    assert readiness.audit_receipt(owner,draft)['status']=='PENDING_OWNER'
    receipt=confirm(owner,connection,draft,fingerprint(draft))
    assert confirm(owner,connection,draft,fingerprint(draft))==receipt
    audit=readiness.audit_receipt(owner,draft)
    assert audit['status']=='OWNER_SCOPE_APPROVED' and len({d['audit_id'] for d in audit['decisions']})==3
    gate=readiness.execution_gate(draft,audit)
    assert gate['execution_authorization']=='NOT_ISSUED' and gate['live_confirmation']=='NOT_CONFIRMED'
    assert gate['version_state']=='PENDING_FIRST_OFFICIAL_METADATA' and not gate['can_execute']
    assert not gate['final_execute_button_enabled'] and not gate['real_network_enabled']
    with management.connect() as con:
        assert con.execute("SELECT count(*) FROM objects WHERE kind='owner_identity'").fetchone()[0]==1
        assert con.execute("SELECT count(*) FROM sessions WHERE revoked=0").fetchone()[0]==1


def test_acra_readiness_refuses_existing_unowned_database(workspace, monkeypatch):
    import dev_acra_c_readiness as readiness
    from verdantrock_leads.worker.service import WorkerService

    directory, _, employees, _ = workspace
    monkeypatch.setattr(readiness, 'OWNER_ID', employees['admin'])
    worker=WorkerService.create(directory/'worker.sqlite3')
    owner=dev_owner(monkeypatch)(directory)
    connection=ws.read_json(directory/'desktop-connection.json')
    connection.update(owner.session(connection))
    candidate=directory/readiness.PILOT_CANDIDATE_DB
    candidate.write_bytes(b'previous user file')
    with pytest.raises(ValueError,match='acra_readiness_unowned_stores'):
        readiness.prepare(owner,connection)
    assert candidate.read_bytes()==b'previous user file' and worker.plans()==[]


def test_acra_readiness_busy_lock_requires_same_safe_start_listener(workspace, monkeypatch):
    import dev_acra_c_readiness as readiness

    directory, _, employees, _ = workspace
    monkeypatch.setattr(readiness, 'OWNER_ID', employees['admin'])
    connection = ws.read_json(directory/'desktop-connection.json')
    health = dict(startup_profile='SAFE_START',worker_state='WORKER_DISABLED',
                  scheduler_enabled=False,real_network_enabled=False)
    monkeypatch.setattr(readiness,'get_local_api',lambda _port,path,**_kw:{'data':health if path.endswith('/health')
                        else {'employee_id':employees['admin']}})
    monkeypatch.setattr(readiness,'safe_listener',lambda _: (231,10.0,'SAFE_START'))
    with ws.file_lock(directory/'d4-run.lock'):
        with readiness.idle_or_safe_start(directory,connection):
            pass
        health['scheduler_enabled']=True
        with pytest.raises(ValueError,match='acra_readiness_safe_start_required'):
            with readiness.idle_or_safe_start(directory,connection):
                pytest.fail('scheduler-enabled supervisor allowed readiness write')
        health['scheduler_enabled']=False
        health['startup_profile']='DEV_LOCAL_NORMAL'
        with pytest.raises(ValueError,match='acra_readiness_safe_start_required'):
            with readiness.idle_or_safe_start(directory,connection):
                pytest.fail('listener mode mismatch accepted')
        health['startup_profile']='SAFE_START'
        listeners=iter(((231,10.0,'SAFE_START'),(232,11.0,'SAFE_START')))
        monkeypatch.setattr(readiness,'safe_listener',lambda _:next(listeners))
        with pytest.raises(ValueError,match='acra_readiness_safe_start_required'):
            with readiness.idle_or_safe_start(directory,connection):
                pytest.fail('changed listener allowed readiness write')


@pytest.fixture
def scoped_acra_pilot(workspace, monkeypatch):
    from dev_acra_c_pilot import preview
    from test_m2_1_provider import acra_environment
    from verdantrock_leads.worker import acra_pilot
    from verdantrock_leads.worker.acra_provider import ProviderRegistry

    directory, management, employees, _ = workspace
    monkeypatch.setattr(acra_pilot, 'current_windows_sid_sha256', lambda: 'a' * 64)
    owner = dev_owner(monkeypatch)(directory)
    connection = ws.read_json(directory / 'desktop-connection.json')
    connection.update(owner.session(connection))
    for env in acra_environment(directory, protocol=acra_pilot.PILOT_PROTOCOL_DB,
                                candidates=acra_pilot.PILOT_CANDIDATE_DB):
        service, plan = env['service'], env['plan']
        old = service.trigger(plan['plan_id'], str(uuid4()))
        grant = env['grant'].model_copy(update=dict(authorization_id='m2_fixture_'+str(uuid4()), maximum_runs=1,
                                                   maximum_requests=6, maximum_requests_per_day=6))
        service.install_authorization(grant)
        service.bind_authorization(plan['plan_id'], grant.authorization_id)
        draft = preview(owner, connection, str(uuid4()), plan_id=plan['plan_id'])
        run = service.trigger(plan['plan_id'], draft['operation_id'])
        assert run['execution_id'] == draft['execution_id']
        approval = acra_pilot.PilotAuthority(management, employees['admin'], draft['operation_id'])
        service.provider_registry = ProviderRegistry.for_acra_c_pilot(
            env['store'], env['engine'], env['legacy'], env['config'], approval, offline=env['transport'])
        env['adapter'] = service.provider_registry.adapter
        yield env, owner, connection, draft, run, old


def test_scoped_acra_pilot_consumes_owner_decisions_and_stages_candidate(scoped_acra_pilot):
    from dev_acra_c_pilot import confirm, show_review
    from test_m2_1_provider import count
    from verdantrock_leads.b2b_sources.acra.db import ACRACandidate
    from verdantrock_leads.lead_collection.contracts import fingerprint
    from verdantrock_leads.worker.contracts import WorkerError
    from verdantrock_leads.worker.runtime import Worker
    from sqlalchemy import select
    from sqlalchemy.orm import Session

    env, owner, connection, draft, run, old = scoped_acra_pilot
    service = env['service']
    worker = Worker(service)

    def dialog(choice, expected_style):
        def show(_window, message, _title, style):
            assert draft['execution_id'] in message and draft['dataset_id'] in message
            assert all(field in message for field in draft['columns'])
            assert 'WORKER_DISABLED' in message and style == expected_style
            return choice
        return show

    assert not show_review(draft, record_review=False, dialog=dialog(6, 0x40))
    assert not show_review(draft, record_review=True, dialog=dialog(7, 0x124))
    assert show_review(draft, record_review=True, dialog=dialog(6, 0x124))
    receipt = confirm(owner, connection, draft, fingerprint(draft))
    assert confirm(owner, connection, draft, fingerprint(draft)) == receipt
    with pytest.raises(WorkerError, match='real_network_disabled'):
        worker.serve(max_seconds=.1)
    with pytest.raises(WorkerError, match='real_network_disabled'):
        worker.run_once()
    with pytest.raises(WorkerError, match='real_network_disabled'):
        service.tick()
    with pytest.raises(WorkerError, match='real_network_disabled'):
        service.claim('untargeted')
    with pytest.raises(WorkerError, match='real_network_disabled'):
        service.provider_registry.validate(env['spec'].model_copy(update={'provider':'osm'}),service.path)
    with pytest.raises(WorkerError, match='authorization_scope'):
        worker.run_once(execution_id=old['execution_id'])
    assert worker.run_once(execution_id=run['execution_id'])
    final = service.run(run['execution_id'])
    assert final['status'] == 'completed', final
    assert final['receipt']['synthetic'] is True
    assert final['receipt']['actual_requests'] == 5
    assert final['receipt']['processed_records'] == 1
    assert service.run(old['execution_id']) == old
    assert service.budget()['requests'] == len(env['transport'].calls) == 5
    assert not worker.run_once(execution_id=run['execution_id'])
    assert len(env['transport'].calls) == 5 and count(env) == 1
    with env['store'].connect() as con:
        saved = con.execute('SELECT plan_json FROM version_batches WHERE execution_id=?', (run['execution_id'],)).fetchone()
    assert json.loads(saved['plan_json'])['tasks'][0]['body'] == dict(columnNames=draft['columns'], filters=draft['filters'])
    with Session(env['engine']) as session:
        candidate = session.scalar(select(ACRACandidate))
        assert candidate.company_id is None
        rights = json.loads(candidate.rights_json)
        assert rights['crm_storage'] == rights['csv_export'] == 'denied'
        assert candidate.review_id
        assessment = json.loads(candidate.assessment_json)
        assert assessment['candidate_observation_rights']['source_fields'] == draft['columns']


@pytest.mark.parametrize('poll_ready', [True, False])
def test_scoped_acra_pilot_enforces_two_polls(scoped_acra_pilot, poll_ready):
    from dev_acra_c_pilot import confirm
    from test_m2_1_provider import count, wire
    from verdantrock_leads.lead_collection.contracts import fingerprint
    from verdantrock_leads.worker.runtime import Worker

    env, owner, connection, draft, run, old = scoped_acra_pilot
    samples = wire()
    waiting = (201, b'{"code":0,"data":{"status":"PENDING"}}')
    samples.insert(2, waiting)
    if not poll_ready:
        samples[3] = waiting
    env['transport'].replace(samples)
    confirm(owner, connection, draft, fingerprint(draft))
    worker = Worker(env['service'])
    assert worker.run_once(execution_id=run['execution_id'])
    assert env['service'].run(run['execution_id'])['status'] == ('completed' if poll_ready else 'waiting')
    assert len(env['transport'].calls) == (6 if poll_ready else 4)
    assert count(env) == int(poll_ready)
    assert not worker.run_once(execution_id=run['execution_id'])
    assert env['service'].run(old['execution_id']) == old


@pytest.mark.parametrize('condition,reason', [
    ('no_approval','authorization_missing'), ('missing_decision','authorization_missing'),
    ('revoked_session','authorization_expired'), ('expired','authorization_expired'),
    ('rights','source_rights'), ('scope','authorization_scope'), ('dataset','authorization_scope'),
    ('budget','request_budget'), ('live_disabled','real_network_disabled'),
])
def test_scoped_acra_pilot_rejects_before_claim_or_send(scoped_acra_pilot, condition, reason):
    from dev_acra_c_pilot import confirm
    from test_m2_1_provider import count
    from verdantrock_leads.lead_collection.contracts import fingerprint
    from verdantrock_leads.worker.acra_pilot import PILOT_DECISION_COMMAND, decision_parts
    from verdantrock_leads.worker.contracts import WorkerError
    from verdantrock_leads.worker.runtime import Worker

    env, owner, connection, draft, run, old = scoped_acra_pilot
    transport = env['adapter'].transport
    if condition != 'no_approval':
        receipt = confirm(owner, connection, draft, fingerprint(draft))
        with owner.service.connect(write=True) as con:
            if condition == 'missing_decision':
                receipt['decisions'].pop()
            elif condition == 'revoked_session':
                con.execute('UPDATE sessions SET revoked=1')
            elif condition == 'expired':
                draft['expires_at'] = '2000-01-01T00:00:00+00:00'
            elif condition == 'rights':
                draft['observation_rights']['source_fields'].pop()
            elif condition == 'dataset':
                draft['dataset_id'] = 'wrong'
            elif condition == 'scope':
                draft['worker_scope_hash'] = '0' * 64
            elif condition == 'live_disabled':
                transport.offline = None
            if condition in {'expired','rights','dataset','scope'}:
                receipt['scope_sha256'] = fingerprint(draft)
                for entry in receipt['decisions']:
                    value = owner.service.get(entry['id'], con=con)['value']
                    value.update(scope_sha256=receipt['scope_sha256'], data=decision_parts(draft)[entry['action']])
                    con.execute('UPDATE objects SET value=? WHERE id=?', (json.dumps(value), entry['id']))
            digest = fingerprint(dict(action=PILOT_DECISION_COMMAND,target=None,
                                      payload={'scope_sha256':receipt['scope_sha256']},revision=None))
            con.execute('UPDATE commands SET result=?,digest=? WHERE operation_id=?',
                        (json.dumps(receipt), digest, draft['operation_id']))
    service = env['service']
    if condition == 'budget':
        with service.store.connect(write=True) as con:
            raw = con.execute('SELECT grant_json FROM worker_authorizations WHERE id=?', (run['authorization_id'],)).fetchone()[0]
            grant = json.loads(raw) | {'maximum_requests': 7}
            con.execute('UPDATE worker_authorizations SET grant_json=? WHERE id=?', (json.dumps(grant),run['authorization_id']))
    with pytest.raises(WorkerError, match=reason):
        Worker(service).run_once(execution_id=run['execution_id'])
    assert service.run(run['execution_id']) == run
    assert service.run(old['execution_id']) == old
    assert service.budget()['requests'] == len(env['transport'].calls) == count(env) == 0


def test_bootstrap_reuses_admin_history_and_reopen_reuses_sid_session(workspace, monkeypatch):
    directory, service, employees, tokens = workspace
    owner_type = dev_owner(monkeypatch)
    first = owner_type(directory).session(ws.read_json(directory / 'desktop-connection.json'))
    principal = service.authenticate(first['token'])
    assert (principal.employee_id, principal.role) == (employees['admin'], 'admin')
    assert len(service.list('employee')['items']) == 2
    assert service.get(employees['researcher'])['value']['enabled'] is False
    assert all(service.authenticate(v['access_token']) is None for v in tokens.values())
    assert len(bindings(service)) == 1
    assert 'a' * 64 not in bindings(service)[0]['value']
    with service.connect() as con:
        assert con.execute('SELECT count(*) FROM challenges').fetchone()[0] == 0
        assert con.execute("SELECT count(*) FROM audit WHERE action='dev_local_owner_enrolled'").fetchone()[0] == 1
    assert owner_type(directory).session(first) == first
    backups = list((ws.base_path() / 'dev-local-owner-backups' / directory.name[5:]).glob('*.sqlite3'))
    assert len(backups) == 1
    with sqlite3.connect(backups[0]) as backup:
        assert backup.execute("SELECT count(*) FROM objects WHERE kind='owner_identity'").fetchone()[0] == 0


def test_another_windows_user_cannot_take_over_or_change_session(workspace, monkeypatch):
    directory, service, _, _ = workspace
    first = dev_owner(monkeypatch)(directory).session({})
    before = service.path.read_bytes()
    with pytest.raises(ws.WorkspaceError, match='dev_local_owner_windows_user_mismatch'):
        dev_owner(monkeypatch, 'b' * 64)(directory).session(first)
    assert service.path.read_bytes() == before
    assert service.authenticate(first['token']) is not None


def test_owner_host_workspace_rejected_before_identity_write(workspace, monkeypatch):
    directory, service, _, _ = workspace
    (directory / 'owner-host.json').write_bytes(b'foreign host')
    before = service.path.read_bytes()
    with pytest.raises(windows_dev.LaunchError, match='workspace_is_not_dev_local'):
        dev_owner(monkeypatch)(directory)
    assert service.path.read_bytes() == before


def test_expired_bearer_rotates_without_new_owner_or_challenge(workspace, monkeypatch):
    directory, service, _, _ = workspace
    owner_type = dev_owner(monkeypatch)
    first = owner_type(directory).session({})
    expiry = (datetime.now(timezone.utc) - timedelta(seconds=1)).isoformat()
    with service.connect(True) as con:
        con.execute('UPDATE sessions SET expires_at=? WHERE revoked=0', (expiry,))
    assert owner_type(directory).reusable(first) is False
    second = owner_type(directory).session(first)
    assert second['token'] != first['token']
    assert service.authenticate(first['token']) is None
    assert service.authenticate(second['token']) is not None
    assert len(bindings(service)) == 1
    with service.connect() as con:
        assert con.execute('SELECT count(*) FROM challenges').fetchone()[0] == 0


def test_standard_workspace_manager_cannot_issue_fixture_admin_for_enrolled_dev_local(workspace, monkeypatch):
    directory, service, employees, _ = workspace
    session = dev_owner(monkeypatch)(directory).session({})
    with pytest.raises(ws.WorkspaceError, match='fixture_identity_unavailable'):
        ws.refresh_session(directory, 'admin')
    assert service.authenticate(session['token']).employee_id == employees['admin']


def test_launcher_supplies_sid_session_only_to_the_selected_workspace(workspace, monkeypatch):
    directory, service, employees, _ = workspace
    owner = dev_owner(monkeypatch)(directory)
    manager_refresh = ws.refresh_session

    def manager(identity, role, operation):
        assert (identity, role) == (directory.name[5:], 'admin')
        with pytest.raises(windows_dev.LaunchError, match='dev_local_owner_workspace_mismatch'):
            ws.refresh_session(directory.with_name('d1_3_' + str(uuid4())), role)
        return ws.refresh_session(directory, role)

    monkeypatch.setattr(ws, 'start', manager)
    result = windows_dev.start_owner_workspace(directory, owner)
    assert service.authenticate(result['token']).employee_id == employees['admin']
    assert ws.refresh_session is manager_refresh


def test_owner_api_to_original_synthetic_worker_without_per_task_approval(workspace, monkeypatch):
    import d24_environment as dev_collection
    from fastapi.testclient import TestClient
    from verdantrock_leads.api.app import create_app
    from verdantrock_leads.api.contracts import ApiSettings
    from verdantrock_leads.config import load_config
    from verdantrock_leads.multi_source.odbl_store import ODbLStore
    from verdantrock_leads.multi_source.service import migrate
    from verdantrock_leads.worker.runtime import Worker
    from verdantrock_leads.worker.service import WorkerService

    directory, management, employees, tokens = workspace
    settings = ws.read_json(directory / 'settings.json')
    config_dir = Path(__file__).resolve().parents[1] / 'config'
    config = load_config(config_dir)
    config.app.database_url = 'sqlite:///' + Path(settings['database']).as_posix()
    migrate(config)
    ODbLStore(Path(settings['osm_database']))
    WorkerService.create(Path(settings['worker_database']))
    monkeypatch.setattr(dev_collection, 'DELAY', 0)
    dev_collection.prepare(directory)
    session = dev_owner(monkeypatch)(directory).session({})
    app = create_app(ApiSettings(**(settings | {'config_dir': config_dir})), management=management,
                     identity_adapter=FixtureIdentityAdapter())
    service, scope = app.state.dev_local_collection = dev_collection.compose(directory)
    actor = scope(management.authenticate(session['token']))
    headers = {'Authorization': 'Bearer ' + session['token']}
    endpoint = '/v1/collection-control'
    with TestClient(app) as client:
        identity = client.get('/v1/session', headers=headers).json()['data']
        assert identity['employee_id'] == employees['admin'] and identity['role'] == 'admin'
        assert client.get('/v1/session', headers={
            'Authorization': 'Bearer ' + tokens['admin']['access_token']}).status_code == 401
        assert client.post('/v1/owner/control', headers=headers, json={}).status_code == 503
        me = client.get('/v1/me', headers=headers)
        assert me.status_code == 200
        profile = client.put('/v1/me/profile', headers=headers | {
            'Idempotency-Key': 'local-profile', 'If-Match': me.headers['ETag']},
            json={'display_name': 'Development Owner'})
        assert profile.status_code == 200 and management.get(employees['admin'])['value']['display_name'] == 'Development Owner'
        catalog = client.get(endpoint + '/catalog', headers=headers).json()['data']
        assert catalog['execution_mode'] == 'synthetic_only' and catalog['capabilities']['create_task']
        definition = dict(name='Local development smoke', targets=[dict(country_code='SG', regions=[])],
            industry_id=catalog['industries'][0]['id'], keyword_ids=[], provider_ids=['fixture'],
            target_new_valid=1, max_requests=0, daily_max_requests=0, max_cost_microusd=0,
            daily_max_cost_microusd=0, schedule=dict(enabled=False, timezone='UTC', local_times=['09:00:00']))
        denied = client.post(endpoint + '/tasks', headers=headers | {'Idempotency-Key': 'real-rejected'},
            json=definition | {'provider_ids': ['sg_acra']})
        assert denied.json()['error']['code'] == 'real_network_disabled'
        response = client.post(endpoint + '/tasks', headers=headers | {'Idempotency-Key': 'offline-task'},
            json=definition)
        task = response.json()['data']['resource']

        def act(name, revision):
            result = client.post(endpoint + '/tasks/' + task['task_id'] + '/actions/' + name,
                headers=headers | {'Idempotency-Key': 'offline-' + name, 'If-Match': f'"{revision}"'},
                json={'reason': 'Local development smoke'})
            assert result.status_code == 200
            return result.json()['data']['resource']

        paused = act('pause', task['revision'])
        assert paused['status'] == 'paused'
        resumed = act('continue', paused['revision'])
        assert resumed['children'][0]['run_id'] == task['children'][0]['run_id']
        assert Worker(service.worker).run_once()
        completed = service.task(actor, task['task_id'])
        assert completed['counts']['synthetic_generated'] == 3 and completed['counts']['real_net_new'] == 0
        restarted = act('start', completed['revision'])
        stopped = act('stop', restarted['revision'])
        assert stopped['status'] == 'stopped'
    with service.worker.store.connect() as con:
        assert con.execute('SELECT count(*) FROM provider_usage').fetchone()[0] == 0


def test_daily_grant_renews_expiry_but_respects_manual_revocation(workspace, monkeypatch):
    import d24_environment as dev_collection
    from verdantrock_leads.worker.service import WorkerService

    directory, management, _, _ = workspace
    WorkerService.create(directory / 'worker.sqlite3')
    now = [datetime(2026, 11, 20, tzinfo=timezone.utc)]
    real_services = dev_collection.services

    def dated_services(path):
        worker, service = real_services(path)
        worker.clock = lambda: now[0]
        return worker, service

    monkeypatch.setattr(dev_collection, 'services', dated_services)
    service, _ = dev_collection.prepare(directory, renew_offline=True)
    actor = dev_collection.fixture_operator(management, directory)
    original = service.catalog(actor)['grants'][0]
    now[0] += timedelta(days=8)
    service, _ = dev_collection.prepare(directory, renew_offline=True)
    renewed, expired = service.catalog(actor)['grants']
    assert expired['grant_id'] == original['grant_id'] and expired['active'] is False
    assert renewed['active'] and renewed['definition']['max_requests'] == renewed['definition']['max_cost_microusd'] == 0
    service.revoke_grant(actor, 'revoke-test', renewed['grant_id'], renewed['revision'], 'Stop local grants')
    now[0] += timedelta(days=8)
    service, _ = dev_collection.prepare(directory, renew_offline=True)
    grants = service.catalog(actor)['grants']
    assert len(grants) == 2 and grants[0]['revoked'] is True
