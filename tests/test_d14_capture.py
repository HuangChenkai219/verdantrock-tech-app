from datetime import datetime,timedelta,timezone
from hashlib import sha256
from pathlib import Path
import io,json,subprocess,sys,time
import pytest


def approvals(tmp_path,monkeypatch):
    from verdantrock_leads.lead_collection import acra_capture_host as h
    from uuid import uuid4
    monkeypatch.setattr(h,'OUT',tmp_path/'capture');monkeypatch.setattr(h,'PAYLOAD',tmp_path/'private-projection')
    h.OUT.mkdir();now=datetime.now(timezone.utc)
    owner=dict(kind='owner_external_request_approval',approval_id=str(uuid4()),approved=True,
        proposal_sha256=h.PROPOSAL_SHA,request_sha256=h.REQUEST_SHA,host_sha256=h.host_sha(),
        valid_from=(now-timedelta(seconds=5)).isoformat(),valid_until=(now+timedelta(minutes=55)).isoformat(),
        reference='SYNTHETIC TEST APPROVAL; cannot authorize actual network')
    network=dict(kind='windows_host_network_permission',permission_id=str(uuid4()),owner_approval_id=owner['approval_id'],
        permitted=True,proposal_sha256=h.PROPOSAL_SHA,request_sha256=h.REQUEST_SHA,host_sha256=h.host_sha(),
        valid_from=owner['valid_from'],valid_until=owner['valid_until'],
        reference='SYNTHETIC TEST HOST PERMISSION; no real external access')
    h.save(h.OUT/'owner-approval.json',owner);h.save(h.OUT/'network-permission.json',network)
    return h,owner,network


def test_exact_proposal_and_missing_owner_cannot_create_intent(tmp_path,monkeypatch):
    from verdantrock_leads.lead_collection import acra_capture_host as h
    monkeypatch.setattr(h,'OUT',tmp_path/'capture')
    assert h.proposal()['maximum_requests']==1
    with pytest.raises(ValueError,match='owner_approval_required'):h.execute()
    assert not (h.OUT/'intent.json').exists()


@pytest.mark.parametrize('case',['expired','scope','network_missing','network_expired','host_code'])
def test_invalid_approvals_fail_before_intent(tmp_path,monkeypatch,case):
    h,owner,network=approvals(tmp_path,monkeypatch)
    if case=='expired':owner['valid_until']=(datetime.now(timezone.utc)-timedelta(seconds=1)).isoformat()
    if case=='scope':owner['request_sha256']='0'*64
    if case=='host_code':owner['host_sha256']='0'*64
    if case=='network_expired':network['valid_until']=(datetime.now(timezone.utc)-timedelta(seconds=1)).isoformat()
    for name,obj in [('owner-approval.json',owner),('network-permission.json',network)]:
        (h.OUT/name).write_text(json.dumps(obj))
    if case=='network_missing':(h.OUT/'network-permission.json').unlink()
    with pytest.raises(ValueError):h.execute()
    assert not (h.OUT/'intent.json').exists()


class Response:
    def __init__(self,body=b'{}',status=200,headers=None):self.stream=io.BytesIO(body);self.status=status;self.headers=headers or {};self.read_bytes=0
    def getheader(self,key,default=None):return self.headers.get(key,default)
    def read1(self,size):
        part=self.stream.read(size);self.read_bytes+=len(part);return part


@pytest.mark.parametrize('case',['limit','gzip','length','partial','redirect','deadline'])
def test_bounded_response_stops_without_retry(case):
    from verdantrock_leads.lead_collection import acra_capture_host as h
    r=Response(b'x'*262145);deadline=time.monotonic()+2
    if case=='gzip':r=Response(headers={'Content-Encoding':'gzip'})
    if case=='length':r=Response(headers={'Content-Length':'262145'})
    if case=='partial':r=Response(headers={'Content-Length':'3'})
    if case=='redirect':r=Response(status=302)
    if case=='deadline':deadline=time.monotonic()-1
    with pytest.raises((ValueError,TimeoutError)):h.read_bounded(r,deadline)
    assert r.read_bytes<=262144


def test_hard_deadline_really_terminates_blocked_owned_process():
    from verdantrock_leads.lead_collection.acra_capture_host import supervise
    process=subprocess.Popen([sys._base_executable,'-c','import time;time.sleep(30)'],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    started=time.monotonic();assert supervise(process,time.monotonic()+.25)=='wall_timeout_stopped'
    assert process.poll() is not None and time.monotonic()-started<4


def test_unknown_spawn_outcome_consumes_intent_and_cannot_reexecute(tmp_path,monkeypatch):
    h,_,_=approvals(tmp_path,monkeypatch);calls=[]
    def fail(*a,**kw):calls.append(1);raise OSError('untrusted message containing secrets must not log')
    monkeypatch.setattr(h.subprocess,'Popen',fail)
    result=h.execute();assert result['status']=='spawn_failed_stopped' and result['attempt_consumed']
    with pytest.raises(ValueError,match='attempt_already_consumed'):h.execute()
    assert len(calls)==1 and 'secrets' not in (h.OUT/'result.json').read_text()


def test_child_cannot_be_started_directly_without_intent(tmp_path,monkeypatch):
    from verdantrock_leads.lead_collection import acra_capture_host as h
    monkeypatch.setattr(h,'OUT',tmp_path/'absent')
    with pytest.raises(ValueError):h.child('not-a-valid-secret')


def successful_capture(tmp_path,monkeypatch,*,raw=None):
    h,owner,_=approvals(tmp_path,monkeypatch)
    from test_d13_datastore import packet
    if raw is None:raw,_=packet()
    calls=[]
    class Connection:
        def __init__(self,*a,**kw):assert a==('data.gov.sg',443);assert kw['timeout']==30
        def request(self,method,path,body,headers):calls.append((method,path,body,headers));assert 'Authorization' not in headers
        def getresponse(self):return Response(raw,headers={'Content-Length':str(len(raw))})
        def close(self):pass
    class Pipe:
        def write(self,value):self.token=value.decode()
        def close(self):pass
    class Process:
        def __init__(self):self.stdin=Pipe();self.returncode=None
        def wait(self,timeout):h.child(self.stdin.token);self.returncode=0
        def poll(self):return self.returncode
        def kill(self):pytest.fail('finished child must not be killed')
    monkeypatch.setattr(h,'HTTPS',Connection);monkeypatch.setattr(h.subprocess,'Popen',lambda *a,**kw:Process())
    result=h.execute()
    assert len(calls)==1 and calls[0][0]=='GET' and calls[0][2] is None
    assert calls[0][1]==h.proposal()['url'].split('https://data.gov.sg',1)[1]
    return h,result,raw,owner


def test_valid_response_is_pending_projection_not_business_and_hashes_are_distinct(tmp_path,monkeypatch):
    h,result,raw,owner=successful_capture(tmp_path,monkeypatch)
    assert result['status']=='received_validated_pending_processing',result
    assert result['wire_sha256']==sha256(raw).hexdigest() and result['returned_records']==1
    assert result['committed_count']==0 and result['sealed_count']==0 and not result['business_ingested']
    data,proof=h.verified_projection()
    assert proof['wire_sha256']==sha256(raw).hexdigest() and proof['projection_sha256']==sha256(data).hexdigest()
    assert proof['wire_sha256']!=proof['projection_sha256'] and proof['owner_approval_id']==owner['approval_id']
    assert not (h.OUT/'raw-response.json').exists()
    with pytest.raises(ValueError,match='attempt_already_consumed'):h.execute()
    path=h.PAYLOAD/'received-projection.json';path.write_bytes(data+b' ')
    with pytest.raises(ValueError):h.verified_projection()


def test_empty_response_is_known_zero_and_not_persisted(tmp_path,monkeypatch):
    from test_d13_datastore import packet
    raw,_=packet();value=json.loads(raw);value['result'].update(records=[],total=0)
    h,result,_,_=successful_capture(tmp_path,monkeypatch,raw=json.dumps(value).encode())
    assert result['status']=='empty_stopped' and result['returned_records']==0
    assert result['filter_validated'] is None and not result['projection_saved']
    assert not h.PAYLOAD.exists()


def test_repeated_source_identity_is_classified_without_saving(tmp_path,monkeypatch):
    from test_d13_datastore import packet
    raw,_=packet();value=json.loads(raw);value['result'].update(records=value['result']['records']*2,total=2)
    h,result,_,_=successful_capture(tmp_path,monkeypatch,raw=json.dumps(value).encode())
    assert result['status']=='response_filter_or_identity_stopped'
    assert result['duplicate_source_rows']==1 and result['returned_records']==2
    assert result['valid_candidates'] is None and not h.PAYLOAD.exists()


def test_child_watchdog_does_not_depend_on_supervisor():
    from verdantrock_leads.lead_collection.acra_capture_host import ROOT
    import os
    env=dict(os.environ,PYTHONPATH=str(ROOT/'src'))
    code='import time;from verdantrock_leads.lead_collection.acra_capture_host import start_watchdog;start_watchdog(time.monotonic()+.25);time.sleep(30)'
    process=subprocess.Popen([sys._base_executable,'-c',code],env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    try:assert process.wait(timeout=5)==124
    finally:
        if process.poll() is None:process.kill();process.wait()


@pytest.mark.parametrize('case',['wrong_nonce','owner_changed','network_changed','child_reconsume'])
def test_original_child_evidence_cannot_be_replaced_or_reconsumed(tmp_path,monkeypatch,case):
    from verdantrock_leads.lead_collection import acra_capture_host as module
    monkeypatch.setattr(module.secrets,'token_urlsafe',lambda _: 't'*64)
    h,_,_,_=successful_capture(tmp_path,monkeypatch)
    if case in {'owner_changed','network_changed'}:
        path=h.OUT/('owner-approval.json' if case=='owner_changed' else 'network-permission.json')
        value=json.loads(path.read_text());value['reference']+=' changed after original intent';path.write_text(json.dumps(value))
    token='wrong' if case=='wrong_nonce' else 't'*64
    with pytest.raises((ValueError,FileExistsError)):h.child(token)


def test_host_evidence_hardlinks_are_rejected(tmp_path):
    import os
    from verdantrock_leads.lead_collection.acra_capture_host import load
    path=tmp_path/'record.json';path.write_text('{}');alias=tmp_path/'alias.json';os.link(path,alias)
    with pytest.raises(ValueError,match='host_path_denied'):load(alias)
