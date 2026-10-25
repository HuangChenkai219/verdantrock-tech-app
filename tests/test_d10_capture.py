import io,time
import pytest
from scripts.d10_trial_once import proposal,read_bounded,save,QUERY_SHA


class Response:
    def __init__(self,raw=b'{}',status=200,**headers):self.data=io.BytesIO(raw);self.status=status;self.headers=headers
    def getheader(self,key,default=None):return self.headers.get(key,default)
    def read1(self,size):return self.data.read(size)


def test_exact_owner_proposal_and_exclusive_attempt(tmp_path):
    assert proposal()['query_sha256']==QUERY_SHA
    save(tmp_path/'intent.json',{'attempts':1})
    with pytest.raises(FileExistsError):save(tmp_path/'intent.json',{'attempts':2})


@pytest.mark.parametrize('response',[Response(status=302),Response(**{'Content-Encoding':'gzip'}),Response(**{'Content-Length':'1048577'}),Response(b'{}',**{'Content-Length':'3'})])
def test_failed_redirect_compressed_large_or_partial_response_stops(response):
    with pytest.raises(ValueError):read_bounded(response,time.monotonic()+1)


def test_bounded_read_and_deadline():
    assert read_bounded(Response(b'{}'),time.monotonic()+1)==b'{}'
    with pytest.raises(TimeoutError):read_bounded(Response(),time.monotonic()-1)
    with pytest.raises(ValueError):read_bounded(Response(b'x'*1048577),time.monotonic()+1)


def test_hard_timeout_kills_real_owned_child_and_fences_retry(tmp_path,monkeypatch):
    import json,subprocess
    from scripts import d10_trial_once as m
    workspace=tmp_path/'workspace';workspace.mkdir()
    (workspace/'d13-manifest.json').write_text(json.dumps(dict(d10_mode='approved_osm_package',real_network_enabled=False)))
    monkeypatch.setattr(m,'WORKSPACE',workspace);monkeypatch.setattr(m,'OUT',tmp_path/'evidence')
    calls=[]
    class Process:
        returncode=-1
        def wait(self,timeout):
            calls.append('wait')
            if len(calls)==1:raise subprocess.TimeoutExpired('owned',timeout)
        def kill(self):calls.append('kill')
    def spawn(command,**kwargs):
        assert command[0]==m.sys._base_executable
        return Process()
    monkeypatch.setattr(m.subprocess,'Popen',spawn)
    m.execute();assert calls==['wait','kill','wait']
    value=json.loads((m.OUT/'request-result.json').read_text());assert value['status']=='wall_timeout_stopped'
    with pytest.raises(FileExistsError):m.execute()
