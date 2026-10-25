"""Owned lifecycle regression; no real process or security gate is bypassed."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import d4_workspaces as ws
from test_d4_workspaces import managed


def test_cleanup_failure_still_checks_every_owned_child(monkeypatch):
    assert hasattr(ws,'finish_children'),'all child cleanup must be attempted'
    attempts=[]
    class Log:
        closed=False
        def close(self):self.closed=True
    api_log=Log();worker_log=Log()
    def finish(process,mode,identity,run_id):
        attempts.append(mode)
        if mode=='api':raise ws.WorkspaceError('owned_shutdown_incomplete')
    monkeypatch.setattr(ws,'finish_child',finish)
    result=ws.finish_children([('api',object(),api_log),('worker',object(),worker_log)],'id','nonce')
    assert attempts==['api','worker'] and api_log.closed and worker_log.closed
    assert result==['api']  # Cannot emit an owned_children_stopped receipt.


def test_startup_budget_accounts_for_child_validation_and_two_child_shutdown():
    assert hasattr(ws,'CHILD_START_TIMEOUT')
    assert ws.CHILD_START_TIMEOUT>=60
    assert ws.MANAGER_START_TIMEOUT>ws.CHILD_START_TIMEOUT
    assert ws.MANAGER_STOP_TIMEOUT>=2*(6+3)


def test_orphan_internal_worker_is_not_ignored_before_restart(monkeypatch):
    import psutil,json,tempfile
    from uuid import uuid4
    root=Path.cwd()/'.pytest-tmp'
    with tempfile.TemporaryDirectory(dir=root) as tmp:
        identity=str(uuid4());directory=Path(tmp)/('d1_3_'+identity);directory.mkdir()
        (directory/'settings.json').write_text(json.dumps({'port':18765}))
        monkeypatch.setattr(ws,'port_available',lambda port:True)
        class Orphan:
            pid=987654
            info={'cmdline':['python',str(ws.SCRIPT),'--internal-worker','--id',identity,'--run',str(uuid4())]}
        monkeypatch.setattr(psutil,'process_iter',lambda attrs:[Orphan()])
        assert ws.foreign_running(directory)


def test_incomplete_shutdown_is_never_displayed_as_stopped(managed,monkeypatch):
    directory,_=managed
    monkeypatch.setattr(ws,'read_run',lambda path:{'state':'stop_incomplete'})
    monkeypatch.setattr(ws,'process_owned',lambda run,path:False)
    summary=ws.summary(directory,{'name':'Existing'})
    assert summary['state']=='unavailable' and summary['reason']=='owned_shutdown_incomplete'
    assert summary['worker_state']=='cleanup_unverified'
