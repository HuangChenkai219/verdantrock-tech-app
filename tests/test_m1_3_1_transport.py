"""Mock HTTP and isolated usage authority; never accesses an external endpoint."""
from datetime import datetime,timedelta,timezone
import io
from pathlib import Path
import sqlite3
from uuid import uuid4

import pytest
import requests

from test_m1_application import stores
from verdantrock_leads.multi_source.usage import UsageLedger


class Response:
    def __init__(self,body=b'abc',status=200,headers=None):
        self.raw=io.BytesIO(body);self.status_code=status
        self.headers={'Content-Length':str(len(body)),**(headers or {})};self.closed=False
    def close(self):self.closed=True


class Sender:
    def __init__(self,*responses):self.responses=list(responses);self.calls=[]
    def request(self,method,url,**kwargs):
        self.calls.append((method,url,kwargs))
        response=self.responses.pop(0)
        if isinstance(response,BaseException):raise response
        return response


def setup(tmp_path,**caps):
    from verdantrock_leads.multi_source.overture_controlled.budget import Campaign,Approval,Caps
    path=tmp_path/'authority.sqlite3';ledger=UsageLedger(path)
    with ledger.connect() as c:
        c.execute('CREATE TABLE provider_runs (id TEXT PRIMARY KEY,provider TEXT,started_at TEXT,ended_at TEXT,status TEXT,parameters_json TEXT,statistics_json TEXT,error_code TEXT)')
    approval=Approval(authorization_id='m1_3_1_'+str(uuid4()),actor='Fixture approver',
        reference='ISOLATED APPROVAL FIXTURE ONLY',approved_at=datetime.now(timezone.utc)-timedelta(seconds=1),
        expires_at=datetime.now(timezone.utc)+timedelta(hours=1),scope_hash=Campaign.scope_hash(),
        allow_canonical_audit_writes=True,approve_http_entity_body_metric=True,synthetic=True)
    campaign=Campaign.prepare(path,approval,caps=Caps(**caps),daily_limit=1000)
    campaign.claim('prepared')
    return campaign


def http(campaign,sender):
    from verdantrock_leads.multi_source.overture_controlled.http import ControlledHTTP
    return ControlledHTTP(campaign,sender=sender)


def test_each_attempt_reserves_existing_usage_and_never_redirects_or_retries(tmp_path):
    c=setup(tmp_path,max_requests=2);s=Sender(Response(),Response(status=302))
    h=http(c,s)
    assert h.get('stac', 'https://stac.overturemaps.org/catalog.json')==b'abc'
    with pytest.raises(Exception,match='http_error'):h.get('stac','https://stac.overturemaps.org/catalog.json')
    assert len(s.calls)==2 and all(x[2]['verify'] is True and x[2]['allow_redirects'] is False for x in s.calls)
    assert c.snapshot()['requests']==2 and c.snapshot()['state']['bytes_received']==3
    with c.ledger.connect() as con:assert con.execute('SELECT count(*) FROM provider_usage').fetchone()[0]==2


def test_request_limit_and_authorization_are_checked_before_sender(tmp_path):
    c=setup(tmp_path,max_requests=1);s=Sender(Response(),Response());h=http(c,s)
    h.get('stac','https://stac.overturemaps.org/catalog.json')
    with pytest.raises(Exception,match='request_limit'):h.get('stac','https://stac.overturemaps.org/catalog.json')
    assert len(s.calls)==1


def test_byte_limit_is_read_bound_no_one_extra_byte_probe(tmp_path):
    c=setup(tmp_path,max_bytes=5,max_response_bytes=4)
    s=Sender(Response(b'abcd'),Response(b'zz'))
    h=http(c,s);assert h.get('stac','https://stac.overturemaps.org/catalog.json')==b'abcd'
    with pytest.raises(Exception,match='byte_limit'):h.get('stac','https://stac.overturemaps.org/catalog.json')
    assert s.responses==[] and c.snapshot()['state']['bytes_received']==4
    assert c.snapshot()['state']['byte_charge']<=5


def test_unknown_transport_failure_remains_pending_and_cannot_resend(tmp_path):
    c=setup(tmp_path);s=Sender(requests.ConnectionError('SECRET proxy user:password URL'))
    h=http(c,s)
    with pytest.raises(Exception,match='needs_reconciliation'):h.get('stac','https://stac.overturemaps.org/catalog.json')
    with pytest.raises(Exception):h.get('stac','https://stac.overturemaps.org/catalog.json')
    assert len(s.calls)==1 and c.snapshot()['needs_reconciliation']
    assert 'SECRET' not in str(c.snapshot()) and 'password' not in str(c.snapshot())


@pytest.mark.parametrize('url',[
    'http://stac.overturemaps.org/catalog.json','https://evil.invalid/file',
    'https://stac.overturemaps.org/catalog.json?token=secret',
    'https://user:pass@stac.overturemaps.org/catalog.json',
    'https://overturemaps-us-west-2.s3.amazonaws.com/release/other/theme=places/type=place/x.parquet'])
def test_domain_and_exact_asset_allowlist_before_reservation(tmp_path,url):
    c=setup(tmp_path);s=Sender();h=http(c,s)
    with pytest.raises(Exception,match='url_denied'):h.get('stac',url)
    assert c.snapshot()['requests']==0 and not s.calls


def test_repeated_prepare_different_authorization_does_not_reset_campaign(tmp_path):
    from verdantrock_leads.multi_source.overture_controlled.budget import Campaign,Approval
    c=setup(tmp_path)
    approval=Approval.model_validate(c.parameters()['approval'])
    approval.authorization_id='m1_3_1_'+str(uuid4())
    with pytest.raises(Exception,match='campaign_exists'):Campaign.prepare(c.ledger.path,approval,daily_limit=1000)
    assert c.snapshot()['requests']==0


def test_no_native_s3_session_retries_or_proxy_secret_logging(stores,monkeypatch,caplog):
    import pyarrow.fs

    from test_sg_overture import formal_worker
    from verdantrock_leads.multi_source.overture_controlled.http import ControlledHTTP, live_session
    from verdantrock_leads.worker.runtime import Worker

    with pytest.raises(Exception,match='worker_execution_required'):
        live_session()
    with pytest.raises(Exception,match='worker_execution_required'):
        ControlledHTTP._for_worker(object())
    monkeypatch.setattr(pyarrow.fs,'S3FileSystem',lambda *args,**kw:pytest.fail('native S3 forbidden'))
    monkeypatch.setenv('HTTPS_PROXY','https://proxy-user:fixture-password@localhost:9000')
    sessions=[]
    make_session=requests.Session

    def session():
        result=make_session()
        sessions.append(result)
        return result

    monkeypatch.setattr(requests,'Session',session)
    sender=Sender(requests.exceptions.ProxyError('proxy-user:fixture-password'))
    worker,execution,_=formal_worker(stores,sender,1024)
    assert Worker(worker).run_once(execution_id=execution)
    assert len(sender.calls)==len(sessions)==1
    s=sessions[0]
    assert not s.trust_env and set(s.adapters)=={'https://'}
    retry=s.adapters['https://'].max_retries
    assert retry.total==retry.connect==retry.read==retry.redirect==retry.status==0
    run=worker.run(execution)
    assert run['status']=='needs_reconciliation' and run['receipt']['actual_requests']==1
    assert Worker(worker).run_once(execution_id=execution) is False
    with worker.store.connect() as con:
        audit=str([tuple(row) for row in con.execute('SELECT checkpoint_json FROM worker_steps WHERE run_id=?',(execution,))])
        assert con.execute('SELECT status FROM provider_usage WHERE run_id=?',(execution,)).fetchone()[0]=='UNKNOWN'
    assert 'network_diagnostic' in audit
    assert all(secret not in audit+caplog.text for secret in ('proxy-user','fixture-password'))


def test_copied_authority_is_rejected(tmp_path):
    from verdantrock_leads.multi_source.overture_controlled.budget import Campaign
    c=setup(tmp_path);copy=tmp_path/'copy.sqlite3'
    with c.ledger.connect() as src,sqlite3.connect(copy) as target:src.backup(target)
    with pytest.raises(Exception,match='authority_mismatch'):Campaign(copy)


def test_chunked_unknown_length_exact_ceiling_stops_without_extra_read(tmp_path):
    c=setup(tmp_path,max_bytes=4,max_response_bytes=4)
    response=Response(b'abcdef');response.headers.pop('Content-Length')
    s=Sender(response)
    with pytest.raises(Exception,match='byte_limit'):http(c,s).get('stac','https://stac.overturemaps.org/catalog.json')
    assert response.raw.tell()==4 and c.snapshot()['state']['bytes_received']==4


@pytest.mark.parametrize('encoding',['gzip','br'])
def test_compressed_entity_is_rejected_without_decoding_or_reading(tmp_path,encoding):
    c=setup(tmp_path);r=Response(headers={'Content-Encoding':encoding})
    with pytest.raises(Exception,match='response_format'):http(c,Sender(r)).get('stac','https://stac.overturemaps.org/catalog.json')
    assert r.raw.tell()==0


def test_two_process_handles_cannot_claim_or_reserve_the_same_work(tmp_path):
    from concurrent.futures import ThreadPoolExecutor
    from verdantrock_leads.multi_source.overture_controlled.budget import Campaign
    c=setup(tmp_path);other=Campaign(c.ledger.path)
    with pytest.raises(Exception,match='execution_claimed'):other.claim('prepared')
    def reserve(campaign):
        try:campaign.reserve('stac',url_key='test');return 'reserved'
        except Exception:return 'blocked'
    with ThreadPoolExecutor(max_workers=2) as pool:values=list(pool.map(reserve,[c,other]))
    assert sorted(values)==['blocked','reserved'] and c.snapshot()['requests']==1


def test_expired_scope_and_historical_authorizations_rejected(tmp_path):
    from verdantrock_leads.multi_source.overture_controlled.budget import Campaign,Approval
    c=setup(tmp_path);old=Approval.model_validate(c.parameters()['approval'])
    with pytest.raises(ValueError):Approval.model_validate(old.model_copy(update={'authorization_id':'acra_old_approval'}).model_dump())
    with pytest.raises(Exception,match='approval_required'):
        Campaign.check_approval(old.model_copy(update={'scope_hash':'wrong'}))
    with pytest.raises(Exception,match='approval_expired'):
        Campaign.check_approval(old.model_copy(update={'expires_at':datetime.now(timezone.utc)-timedelta(seconds=1)}))
    with pytest.raises(Exception,match='byte_metric_unapproved'):
        Campaign.check_approval(old.model_copy(update={'approve_http_entity_body_metric':False}))
    with pytest.raises(Exception,match='approval_required'):
        Campaign.check_approval(old.model_copy(update={'daily_http_limit':24}))


def test_lower_daily_quota_is_shared_in_existing_ledger(tmp_path):
    c=setup(tmp_path)
    with c.ledger.connect() as con:
        import json
        params=json.loads(con.execute('SELECT parameters_json FROM provider_runs').fetchone()[0])
        params['daily_limit']=1
        con.execute('UPDATE provider_runs SET parameters_json=?',(json.dumps(params),))
    s=Sender(Response(),Response());h=http(c,s)
    h.get('stac','https://stac.overturemaps.org/catalog.json')
    with pytest.raises(Exception,match='daily_quota'):h.get('stac','https://stac.overturemaps.org/catalog.json')
    assert len(s.calls)==1 and c.snapshot()['requests']==1


def test_reservation_recorder_failure_rolls_back_usage_insert(tmp_path):
    from verdantrock_leads.multi_source.config import Limits
    def fail(con,ticket):raise RuntimeError('fixture')
    ledger=UsageLedger(tmp_path/'atomic.sqlite3',reservation_recorder=fail)
    with pytest.raises(RuntimeError):ledger.reserve('overture','fixture','stac','http',0,Limits())
    with ledger.connect() as con:assert con.execute('SELECT count(*) FROM provider_usage').fetchone()[0]==0
