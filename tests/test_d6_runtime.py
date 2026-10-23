"""Process ownership tests use explicit fake OS inspection, never kill a process."""
from datetime import datetime,timezone,timedelta
import json
from pathlib import Path
import sys
from types import SimpleNamespace
from uuid import uuid4

import pytest
from test_m3_api import api, headers
from test_m1_application import stores


def test_owned_ancestor_stops_at_verified_supervisor_and_rejects_reused_pid():
    from verdantrock_leads.worker.process_ownership import has_ancestor
    class Process:
        def __init__(self,pid,born,parent=None):self.pid=pid;self.born=born;self.up=parent
        def create_time(self):return self.born
        def parent(self):
            if self.up=='exited_launcher':raise RuntimeError('Unrelated launch parent already exited')
            return self.up
    supervisor=Process(101,20,'exited_launcher');child=Process(103,21,supervisor)
    assert has_ancestor(child,101,20)
    assert not has_ancestor(child,101,19)  # PID reuse does not establish ownership.
    assert not has_ancestor(Process(104,21),101,20)


@pytest.fixture
def runtime(tmp_path,monkeypatch):
    from verdantrock_leads.api import runtime_status as module
    project=tmp_path/'project';directory=project/'data/test_tmp'/('d1_3_'+str(uuid4()));directory.mkdir(parents=True)
    monkeypatch.setattr(module,'ROOT',project)
    run_id=str(uuid4());now=datetime.now(timezone.utc)
    run=dict(pid=101,create_time=now.timestamp()-20,run_id=run_id,state='running',heartbeat=now.isoformat(),children={'api':102,'worker':103})
    supervisor_created=run['create_time']
    (directory/'d4-run.json').write_text(json.dumps(run),encoding='utf-8')
    class Process:
        def __init__(self,pid,mode):self.pid=pid;self.mode=mode
        def create_time(self):return supervisor_created+(0 if self.mode=='supervise' else 1)
        def cmdline(self):return ['python.exe','-B',str(module.KNOWN_SCRIPT),'--internal-'+self.mode,'--id',directory.name[5:],'--run',run_id]
        def cwd(self):return str(project)
        def is_running(self):return True
        def status(self):return 'running'
        def parent(self):return processes[101] if self.pid!=101 else None
    processes={101:Process(101,'supervise'),102:Process(102,'api'),103:Process(103,'worker')}
    monkeypatch.setitem(sys.modules,'psutil',SimpleNamespace(Process=lambda pid:processes[pid],STATUS_ZOMBIE='zombie'))
    settings=SimpleNamespace(mode='development',isolated_root=directory)
    return module,settings,run,processes


def save(settings,run):
    (settings.isolated_root/'d4-run.json').write_text(json.dumps(run),encoding='utf-8')


def test_health_requires_live_supervisor_children_and_fresh_heartbeat(runtime):
    module,settings,run,processes=runtime
    result=module.process_status(settings)
    assert result['state']=='healthy' and result['verified'] and result['heartbeat_fresh']
    assert result['api_alive'] and result['worker_alive'] and result['supervisor_alive']
    assert result['run_id']==run['run_id']
    assert 'pid' not in result and 'cmdline' not in str(result)
    assert result['business_health']=='not_assessed' and not result['real_network_enabled']
    run['heartbeat']=(datetime.now(timezone.utc)-timedelta(seconds=30)).isoformat();save(settings,run)
    result=module.process_status(settings)
    assert result['state']=='stale' and not result['heartbeat_fresh']


@pytest.mark.parametrize('break_ownership',['creation_time','foreign_script','other_run','other_root','child_ancestry','duplicate_child','duplicate_flag'])
def test_untrusted_process_metadata_never_claims_health(runtime,monkeypatch,break_ownership):
    module,settings,run,processes=runtime
    if break_ownership=='creation_time':run['create_time']+=10;save(settings,run)
    if break_ownership in {'foreign_script','other_run','duplicate_flag'}:
        original=processes[103].cmdline()
        if break_ownership=='foreign_script':original[2]='C:/unrelated.py'
        elif break_ownership=='other_run':original[-1]=str(uuid4())
        else:original.extend(['--id',settings.isolated_root.name[5:]])
        monkeypatch.setattr(processes[103],'cmdline',lambda:original)
    if break_ownership=='other_root':monkeypatch.setattr(processes[101],'cwd',lambda:'C:/unrelated')
    if break_ownership=='child_ancestry':monkeypatch.setattr(processes[103],'parent',lambda:None)
    if break_ownership=='duplicate_child':run['children']['worker']=run['children']['api'];save(settings,run)
    result=module.process_status(settings)
    assert result['state']=='ownership_invalid' and not result['verified']


def test_missing_dependency_missing_metadata_future_heartbeat_and_dead_child_are_unknown(runtime,monkeypatch):
    module,settings,run,processes=runtime
    original=sys.modules['psutil'];monkeypatch.setitem(sys.modules,'psutil',None)
    result=module.process_status(settings)
    assert result['state']=='unknown' and result['reason']=='process_inspection_unavailable'
    monkeypatch.setitem(sys.modules,'psutil',original)
    run['heartbeat']=(datetime.now(timezone.utc)+timedelta(hours=1)).isoformat();save(settings,run)
    assert module.process_status(settings)['state']=='unknown'
    run['heartbeat']=datetime.now(timezone.utc).isoformat();save(settings,run)
    monkeypatch.setattr(processes[103],'is_running',lambda:False)
    assert module.process_status(settings)['state']!='healthy'
    (settings.isolated_root/'d4-run.json').unlink()
    assert module.process_status(settings)['reason']=='run_metadata_missing'


def test_hardlinked_or_oversized_runtime_metadata_is_never_trusted(runtime,tmp_path):
    import os
    module,settings,run,processes=runtime
    path=settings.isolated_root/'d4-run.json';linked=tmp_path/'linked-run.json'
    os.link(path,linked)
    assert module.process_status(settings)['state']=='ownership_invalid'
    linked.unlink();path.write_text('x'*65537,encoding='utf-8')
    assert module.process_status(settings)['state']=='ownership_invalid'


def test_runtime_route_tasks_read_and_no_arbitrary_paths_or_stop_command(api):
    client=api['client'];url='/v1/worker/process-status'
    assert client.get(url).status_code==401
    assert client.get(url,headers=headers(api,'sales')).status_code==403
    result=client.get(url,headers=headers(api,'researcher'))
    assert result.status_code==200 and result.json()['data']['state']=='unknown'
    assert client.get(url+'?path=C:/secret',headers=headers(api)).status_code==422
    assert client.post(url,json={'stop':True},headers=headers(api)).status_code==405


def test_supervisor_refreshes_running_heartbeat_without_changing_child_lifecycle(tmp_path,monkeypatch):
    sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
    import d4_workspaces as ws
    directory=tmp_path/('d1_3_'+str(uuid4()));directory.mkdir();run_id=str(uuid4())
    run_path=directory/'d4-runs'/run_id;run_path.mkdir(parents=True)
    (directory/'settings.json').write_text('{"port":18765}',encoding='utf-8')
    monkeypatch.setattr(ws,'workspace_path',lambda identity:directory)
    monkeypatch.setattr(ws,'validate_workspace',lambda directory:None)
    monkeypatch.setattr(ws,'foreign_running',lambda directory:False)
    monkeypatch.setattr(ws,'child_listening',lambda *args:True)
    monkeypatch.setattr(ws,'finish_child',lambda *args:None)
    monkeypatch.setitem(sys.modules,'psutil',SimpleNamespace(Process=lambda:SimpleNamespace(create_time=lambda:1)))
    clock=[0.0];base=datetime.now(timezone.utc);writes=[];children=[]
    monkeypatch.setattr(ws.time,'monotonic',lambda:clock[0])
    monkeypatch.setattr(ws,'now',lambda:(base+timedelta(seconds=clock[0])).isoformat())
    def sleep(seconds):
        clock[0]+=seconds
        if clock[0]>4.5:(run_path/'stop').touch()
    monkeypatch.setattr(ws.time,'sleep',sleep)
    def launch(*args,**kwargs):
        child=SimpleNamespace(pid=200+len(children),poll=lambda:None);children.append(child);return child
    monkeypatch.setattr(ws.subprocess,'Popen',launch)
    original=ws.atomic_json
    def record(path,value):
        if path.name=='d4-run.json':writes.append(json.loads(json.dumps(value)))
        original(path,value)
    monkeypatch.setattr(ws,'atomic_json',record)
    ws.supervise(directory.name[5:],run_id)
    heartbeats=[r['heartbeat'] for r in writes if r['state']=='running' and r.get('heartbeat')]
    assert len(set(heartbeats))>=3
    assert len(children)==2 and writes[-1]['state']=='stopped'
