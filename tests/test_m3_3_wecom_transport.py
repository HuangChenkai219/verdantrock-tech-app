"""The requests wire is intercepted in memory; no live sockets or credentials."""
import http.client
import io,json,logging

import pytest
import requests
from pydantic import SecretStr

from verdantrock_leads.management.wecom_gateway import (RequestsWecomTransport,
    IdentityGatewayError,EnvironmentWecomSecret,ENDPOINTS)


class Raw(io.BytesIO):
    def stream(self,size,decode_content=False):
        assert decode_content is False
        while chunk:=self.read(size):yield chunk


def intercept(monkeypatch,*,body=b'{"errcode":0,"userid":"member"}',status=200,headers=None,error=None):
    wire=RequestsWecomTransport();calls=[]
    # Test seam only. The real session's send is replaced with an inert function;
    # no network environment flag, proxy, CA or TLS setting is altered.
    monkeypatch.setattr(wire,'check_ready',lambda:None)
    def send(request,**kwargs):
        calls.append(dict(method=request.method,kwargs=kwargs,url=request.url))
        logging.getLogger('urllib3.connectionpool').debug('sensitive request %s',request.url)
        if error:raise error
        response=requests.Response();response.status_code=status;response.url=request.url
        response.headers.update({'Content-Type':'application/json',**(headers or {})})
        response.raw=Raw(body)
        return response
    monkeypatch.setattr(wire._session,'send',send)
    return wire,calls


def test_wire_is_pinned_tls_no_retry_redirect_and_suppresses_url_logging(monkeypatch,caplog):
    caplog.set_level(logging.DEBUG,logger='urllib3.connectionpool')
    wire,calls=intercept(monkeypatch)
    value=wire.get('getuserinfo',dict(access_token='ISOLATED_TOKEN',code='ISOLATED_CODE'))
    assert value.value['userid']=='member' and value.http_status==200 and len(calls)==1
    call=calls[0]
    assert call['method']=='GET' and call['url'].startswith(ENDPOINTS['getuserinfo']+'?')
    assert call['kwargs']['allow_redirects'] is False and call['kwargs']['verify'] is True
    assert call['kwargs']['timeout']==(5,10) and call['kwargs']['stream'] is True
    assert wire._session.adapters['https://'].max_retries.total==0
    assert 'ISOLATED_TOKEN' not in caplog.text and 'ISOLATED_CODE' not in caplog.text
    wire.close()


@pytest.mark.parametrize('options,category',[
    (dict(status=302,headers={'Location':'https://untrusted.invalid'}),'http_error'),
    (dict(headers={'Content-Encoding':'gzip'}),'encoding_rejected'),
    (dict(headers={'Content-Type':'text/html'}),'content_type_rejected'),
    (dict(headers={'Content-Length':'999999'}),'response_limit'),
    (dict(body=b'x'*32769),'response_limit'),
    (dict(body=b'not-json'),'invalid_json'),
    (dict(body=b'{"errcode":0,"errcode":1}'),'invalid_json'),
    (dict(body=b'{"errcode":NaN}'),'invalid_json'),
    (dict(body=b'[]'),'invalid_json'),
    (dict(error=requests.ConnectTimeout('DO-NOT-LOG-SENSITIVE-URL')),'connect_timeout'),
])
def test_wire_failures_are_bounded_and_never_retry(monkeypatch,options,category):
    wire,calls=intercept(monkeypatch,**options)
    with pytest.raises(IdentityGatewayError) as got:wire.get('getuserinfo',dict(access_token='ISOLATED',code='ISOLATED'))
    assert got.value.category==category and len(calls)==1
    assert 'DO-NOT-LOG' not in str(got.value)
    wire.close()


def test_unknown_endpoint_and_unapproved_params_never_send(monkeypatch):
    wire,calls=intercept(monkeypatch)
    with pytest.raises(IdentityGatewayError):wire.get('https://arbitrary.invalid',{})
    with pytest.raises(IdentityGatewayError):wire.get('member',dict(access_token='X',userid='member',url='extra'))
    assert calls==[]


def test_environment_ban_and_http_debug_are_refused_before_send(monkeypatch):
    import verdantrock_leads.management.wecom_gateway as module
    wire=RequestsWecomTransport()
    monkeypatch.setattr(module,'network_permission',lambda:'prohibited')
    with pytest.raises(IdentityGatewayError,match='identity_gateway_failed') as got:wire.check_ready()
    assert got.value.category=='network_environment_prohibited'
    monkeypatch.setattr(module,'network_permission',lambda:'unconfirmed')
    monkeypatch.setattr(http.client.HTTPConnection,'debuglevel',1)
    with pytest.raises(IdentityGatewayError) as got:wire.check_ready()
    assert got.value.category=='unsafe_http_debug'
    wire.close()


def test_server_secret_is_lazy_redacted_and_never_a_root_env_loader(monkeypatch):
    from verdantrock_leads.api.auth import ApiError
    provider=EnvironmentWecomSecret()
    monkeypatch.delenv(provider.variable,raising=False)
    with pytest.raises(ApiError,match='identity_secret_unconfigured'):provider()
    monkeypatch.setenv(provider.variable,'ISOLATED-SERVER-SECRET')
    secret=provider()
    assert type(secret) is SecretStr and secret.get_secret_value()=='ISOLATED-SERVER-SECRET'
    assert 'ISOLATED-SERVER-SECRET' not in repr(provider) and 'ISOLATED-SERVER-SECRET' not in repr(secret)


def test_shared_requests_session_is_serialized_between_staff_threads(monkeypatch):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Lock
    import time
    wire,calls=intercept(monkeypatch);original=wire._session.send
    lock=Lock();active=[0];maximum=[0]
    def send(*args,**kwargs):
        with lock:active[0]+=1;maximum[0]=max(maximum[0],active[0])
        try:
            time.sleep(.02)
            return original(*args,**kwargs)
        finally:
            with lock:active[0]-=1
    monkeypatch.setattr(wire._session,'send',send)
    with ThreadPoolExecutor(max_workers=4) as pool:
        list(pool.map(lambda _:wire.get('member',dict(access_token='ISOLATED',userid='member')),range(4)))
    assert maximum[0]==1 and len(calls)==4


def test_wire_result_representation_cannot_expose_tokens():
    from verdantrock_leads.management.wecom_gateway import IdentityWireResult
    result=IdentityWireResult(dict(access_token='ISOLATED-HIDDEN-TOKEN'),20)
    assert 'ISOLATED-HIDDEN-TOKEN' not in repr(result)
