"""Persistent desktop workspace trust boundaries; all fixtures are isolated."""
import hashlib
import json
from pathlib import Path
import sqlite3
import sys
from uuid import uuid4

import pytest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import d4_workspaces as ws


def write(path,value):
    path.write_text(json.dumps(value),encoding='utf-8')


@pytest.fixture
def managed(tmp_path,monkeypatch):
    root=tmp_path/'project';base=root/'data/test_tmp';base.mkdir(parents=True)
    monkeypatch.setattr(ws,'ROOT',root)
    from verdantrock_leads.worker.service import WorkerService
    from verdantrock_leads.management.service import ManagementService
    from verdantrock_leads.management.identity import FixtureIdentityAdapter
    from verdantrock_leads.management.contracts import EmployeeWrite
    from verdantrock_crm.repository import CrmRepository
    from verdantrock_material.repository import MaterialRepository
    directory=base/('d1_3_'+str(uuid4()));directory.mkdir()
    for name,version in [('leads.sqlite3','0007'),('osm_leads.sqlite3','osm0001')]:
        with sqlite3.connect(directory/name) as con:
            con.executescript('CREATE TABLE alembic_version(version_num TEXT); CREATE TABLE business(value TEXT); INSERT INTO business VALUES(\'preserved\');')
            con.execute('INSERT INTO alembic_version VALUES(?)',(version,))
    WorkerService.create(directory/'worker.sqlite3')
    management=ManagementService.create(directory/'management.sqlite3',isolated_root=directory)
    employee=management.bootstrap_employee(EmployeeWrite(issuer=FixtureIdentityAdapter.issuer,subject=directory.name+'-researcher',display_name='Fixture',role='researcher',countries=['SG']))
    write(directory/'d14b-employees.json',{'researcher':employee['id']})
    CrmRepository.create(directory/'crm.sqlite3',isolated_root=directory)
    MaterialRepository.create(directory/'material.sqlite3',isolated_root=directory)
    write(directory/'settings.json',{'mode':'development','isolated_root':str(directory),'database':str(directory/'leads.sqlite3'),'osm_database':str(directory/'osm_leads.sqlite3'),'worker_database':str(directory/'worker.sqlite3'),'config_dir':str(root/'config'),'host':'127.0.0.1','port':18765})
    write(directory/'desktop-connection.json',{'port':18765,'token':'expired-'+'x'*40,'expires_at':'2020-01-01T00:00:00+00:00','development_only':True,'crm_writes':True,'material_writes':True,'export_writes':True})
    write(directory/'d13-manifest.json',{'directory':str(directory),'development_only':True,'real_network_enabled':False,'crm_writes':True,'material_writes':True,'export_writes':True,'port':18765})
    return directory,management


def test_discover_is_readonly_and_explicit_adopt_preserves_data(managed):
    directory,_=managed
    before={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in directory.glob('*.sqlite3')}
    assert ws.list_workspaces()['items'][0]['state']=='adoptable'
    result=ws.adopt(directory.name[5:],'My CRM',str(uuid4()))
    assert result['name']=='My CRM'
    assert ws.list_workspaces()['items'][0]['state']=='ready'
    assert before=={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in directory.glob('*.sqlite3')}


def test_new_fixture_login_preserves_old_sessions_and_business_stores(managed):
    directory,management=managed
    with management.connect(True) as con:
        employee=json.loads((directory/'d14b-employees.json').read_text())['researcher']
        con.execute('INSERT INTO sessions VALUES(?,?,?,0)',('old',employee,'2020-01-01T00:00:00+00:00'))
    before={p.name:p.read_bytes() for p in directory.glob('*.sqlite3') if p.name!='management.sqlite3'}
    result=ws.refresh_session(directory,'researcher')
    assert management.authenticate(result['token']).employee_id==employee
    with management.connect() as con:
        assert tuple(con.execute("SELECT expires_at,revoked FROM sessions WHERE token_hash='old'").fetchone())==('2020-01-01T00:00:00+00:00',0)
        assert con.execute("SELECT count(*) FROM audit WHERE action='login'").fetchone()[0]==1
    assert before=={p.name:p.read_bytes() for p in directory.glob('*.sqlite3') if p.name!='management.sqlite3'}


def test_disabled_or_changed_fixture_role_never_regranted(managed):
    directory,management=managed
    with management.connect(True) as con:
        row=con.execute("SELECT id,value FROM objects WHERE kind='employee'").fetchone()
        value=json.loads(row['value']);value['enabled']=False
        con.execute('UPDATE objects SET value=? WHERE id=?',(json.dumps(value),row['id']))
    with pytest.raises(ws.WorkspaceError,match='fixture_identity_unavailable'):
        ws.refresh_session(directory,'researcher')


@pytest.mark.parametrize('identity',['../escape','../d1_3_'+str(uuid4()),'not-a-uuid',str(uuid4()).upper()])
def test_reject_untrusted_ids(managed,identity):
    with pytest.raises(ws.WorkspaceError):ws.workspace_path(identity)


def test_reject_hardlink_and_corruption_and_newer_version(managed):
    directory,_=managed
    with sqlite3.connect(directory/'leads.sqlite3') as con:con.execute("UPDATE alembic_version SET version_num='future'")
    with pytest.raises(ws.WorkspaceError,match='unsupported_schema'):ws.validate_workspace(directory)
    (directory/'leads.sqlite3').write_bytes(b'not sqlite')
    with pytest.raises(ws.WorkspaceError,match='database_invalid'):ws.validate_workspace(directory)


def test_idempotent_adopt_rename_and_name_limits(managed):
    directory,_=managed;identity=directory.name[5:];operation=str(uuid4())
    first=ws.adopt(identity,'Original',operation)
    assert ws.adopt(identity,'Original',operation)==first
    with pytest.raises(ws.WorkspaceError,match='operation_conflict'):ws.adopt(identity,'Other',operation)
    assert ws.rename(identity,'Renamed',str(uuid4()))['name']=='Renamed'
    with pytest.raises(ws.WorkspaceError,match='invalid_name'):ws.rename(identity,'x'*81,str(uuid4()))
    with pytest.raises(ws.WorkspaceError,match='invalid_name'):ws.rename(identity,'a\nb',str(uuid4()))


def test_path_links_sibling_configs_and_manifest_escape(managed):
    directory,_=managed
    sibling=directory.parent/(directory.name+'_admin');sibling.mkdir();write(sibling/'desktop-connection.json',{})
    assert len(ws.list_workspaces()['items'])==1
    manifest=json.loads((directory/'d13-manifest.json').read_text());manifest['directory']=str(directory.parent)
    write(directory/'d13-manifest.json',manifest)
    with pytest.raises(ws.WorkspaceError,match='manifest_invalid'):ws.validate_workspace(directory)


def test_foreign_process_is_never_owned(managed):
    import os
    directory,_=managed
    assert not ws.process_owned({'pid':os.getpid(),'create_time':0,'run_id':str(uuid4())},directory)


def test_workspace_lock_rejects_duplicate_owner(managed):
    directory,_=managed
    with ws.file_lock(directory/'d4-run.lock'):
        with pytest.raises(ws.WorkspaceError,match='workspace_busy'):
            with ws.file_lock(directory/'d4-run.lock'):pass


def test_hardlinked_store_is_never_opened(managed,tmp_path):
    import os
    directory,_=managed
    os.link(directory/'crm.sqlite3',tmp_path/'linked.sqlite3')
    with pytest.raises(ws.WorkspaceError,match='unsafe_path'):ws.validate_workspace(directory)


def test_unknown_listener_blocks_before_any_new_login(managed,monkeypatch):
    directory,management=managed;identity=directory.name[5:]
    monkeypatch.setattr(ws,'foreign_running',lambda path:False)
    ws.adopt(identity,'No takeover',str(uuid4()))
    monkeypatch.setattr(ws,'foreign_running',lambda path:True)
    with management.connect() as con:before=con.execute('SELECT count(*) FROM sessions').fetchone()[0]
    with pytest.raises(ws.WorkspaceError,match='shared_running_requires_stop'):ws.start(identity,'researcher',str(uuid4()))
    with management.connect() as con:assert con.execute('SELECT count(*) FROM sessions').fetchone()[0]==before


def test_atomic_replace_retries_windows_read_sharing_violation(managed,monkeypatch):
    directory,_=managed;original=ws.os.replace;attempts=[]
    def sharing_once(source,target):
        attempts.append(1)
        if len(attempts)==1:raise PermissionError('sharing violation')
        return original(source,target)
    monkeypatch.setattr(ws.os,'replace',sharing_once)
    ws.atomic_json(directory/'test-metadata.json',{'complete':True})
    assert ws.read_json(directory/'test-metadata.json')=={'complete':True}
    assert len(attempts)==2


def test_timeout_receipt_remains_pending_with_readonly_status(managed,monkeypatch):
    directory,_=managed;identity=directory.name[5:];operation=str(uuid4())
    monkeypatch.setattr(ws,'foreign_running',lambda path:False)
    ws.adopt(identity,'Pending',str(uuid4()))
    def timeout(store):raise ws.WorkspaceError('workspace_start_timeout')
    with pytest.raises(ws.WorkspaceError,match='workspace_start_timeout'):
        ws.mutation(operation,'start',[identity,'researcher'],timeout)
    receipt=ws.receipt(operation)
    assert receipt['state']=='pending' and receipt['status']['state']=='ready'
    assert receipt['workspace_id']==identity and receipt['action']=='start'


def test_old_unmanaged_workspace_is_unavailable_not_adoptable(managed):
    import gc
    directory,_=managed
    gc.collect() # Owning create helpers use sqlite context managers, not close().
    (directory/'management.sqlite3').unlink()
    item=ws.list_workspaces()['items'][0]
    assert item['state']=='unavailable' and item['reason']=='managed_identity_required'
    with pytest.raises(ws.WorkspaceError,match='managed_identity_required'):
        ws.adopt(directory.name[5:],'Unsupported',str(uuid4()))


def test_forced_shutdown_never_terminates_unverified_process(managed,monkeypatch):
    import psutil
    import subprocess
    directory,_=managed
    class Foreign:
        terminated=False
        def create_time(self):return 1
        def children(self,recursive):return []
        def cmdline(self):return ['python','unrelated.py']
        def terminate(self):self.terminated=True
    class Handle:
        pid=123456
        def wait(self,timeout):raise subprocess.TimeoutExpired('owned',timeout)
    foreign=Foreign();monkeypatch.setattr(psutil,'Process',lambda pid:foreign)
    with pytest.raises(ws.WorkspaceError,match='owned_shutdown_incomplete'):
        ws.finish_child(Handle(),'api',directory.name[5:],str(uuid4()))
    assert not foreign.terminated
