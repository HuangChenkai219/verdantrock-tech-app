"""Official protocol semantics with inert transport; no enterprise HTTP."""
import json,secrets
from urllib.parse import parse_qs,urlsplit

import pytest
from fastapi.testclient import TestClient
from test_m3_2_wecom import wecom,managed,api,stores,data,start_login


def gateway(config,**kwargs):
    from verdantrock_leads.management.wecom_gateway import ServerWecomGateway,OfflineWecomTransport
    from pydantic import SecretStr
    transport=OfflineWecomTransport()
    return ServerWecomGateway(config,lambda:SecretStr('ISOLATED-APP-SECRET'),transport,**kwargs),transport


def test_current_official_login_endpoint_and_parameters(wecom):
    _,c,flow,_,_=wecom
    q=data(c.post('/v1/auth/wecom/start',json={}))
    url=urlsplit(q['authorization_url']);params=parse_qs(url.query)
    assert url.netloc=='login.work.weixin.qq.com' and url.path=='/wwlogin/sso/login'
    assert params['login_type']==['CorpApp'] and params['agentid']==['1000002']
    assert set(params)=={'login_type','appid','agentid','redirect_uri','state'}
    assert q['protocol_status']=='official_protocol_verified_live_pending'


def test_gateway_token_cache_projection_case_and_bound_corp(wecom):
    from verdantrock_leads.api.auth import ApiError
    _,_,flow,_,_=wecom
    clock=[100.0];g,t=gateway(flow.config,clock=lambda:clock[0])
    code=secrets.token_urlsafe(32)
    t.register_login(code,dict(errcode=0,userid='Member_001',user_doc_ticket='DROP'),
        dict(errcode=0,userid='MEMBER_001',status=1,name='DROP',email='DROP'))
    assert g.exchange(flow.config,code)==dict(errcode=0,userid='member_001')
    assert g.member(flow.config,'member_001')==dict(errcode=0,userid='member_001',status=1)
    assert [x['operation'] for x in t.calls]==['gettoken','getuserinfo','member']
    g.member(flow.config,'member_001');assert len([x for x in t.calls if x['operation']=='gettoken'])==1
    clock[0]+=7200;g.member(flow.config,'member_001')
    assert len([x for x in t.calls if x['operation']=='gettoken'])==2
    with pytest.raises(ApiError):g.member(flow.config.model_copy(update={'corp_id':'ww_other'}),'member_001')
    assert 'ISOLATED-APP-SECRET' not in repr(g) and 'DROP' not in json.dumps(g.receipts)


def test_protocol_gateway_reuses_existing_sessions_and_audit(wecom):
    from verdantrock_leads.api import create_app
    from verdantrock_leads.management.wecom import WecomFlow
    m,_,old,_,employee=wecom;g,t=gateway(old.config)
    flow=WecomFlow(m['management'],old.config,g)
    c=TestClient(create_app(m['settings'],management=m['management'],wecom_flow=flow))
    body,_=start_login(c,t,userid='MEMBER_001')
    login=data(c.post('/v1/auth/wecom/callback',json=body))
    h={'Authorization':'Bearer '+login['access_token']}
    assert data(c.get('/v1/me',headers=h))['id']==employee['id']
    t.members['member_001']=dict(errcode=0,userid='Member_001',status=5)
    assert c.get('/v1/me',headers=h).status_code==401
    with m['management'].connect() as con:
        audits=[dict(x) for x in con.execute("SELECT * FROM audit WHERE action='identity_http'")]
    assert len(audits)==5
    text=json.dumps(audits)
    assert 'ISOLATED-APP-SECRET' not in text and body['code'] not in text and login['access_token'] not in text


@pytest.mark.parametrize('bad',[dict(errcode=0,openid='external'),dict(errcode=0,userid='x'*65),
    dict(errcode=0,userid='_invalid'),dict(errcode=0,userid='员工'),dict(errcode=40029,errmsg='SENSITIVE')])
def test_gateway_rejects_invalid_or_external_identity(wecom,bad):
    from verdantrock_leads.api.auth import ApiError
    _,_,flow,_,_=wecom;g,t=gateway(flow.config);code=secrets.token_urlsafe(32)
    t.register_login(code,bad,{})
    with pytest.raises(ApiError):g.exchange(flow.config,code)
    assert len(t.calls)==2 and 'SENSITIVE' not in json.dumps(g.receipts)


def test_case_insensitive_mapping_preserves_uuid_and_refuses_ambiguity(wecom):
    from verdantrock_leads.management.contracts import EmployeeWrite
    m,c,flow,g,employee=wecom
    body,_=start_login(c,g,userid='MEMBER_001')
    login=data(c.post('/v1/auth/wecom/callback',json=body))
    assert data(c.get('/v1/me',headers={'Authorization':'Bearer '+login['access_token']}))['id']==employee['id']
    m['management'].bootstrap_employee(EmployeeWrite(issuer=flow.config.issuer,subject='Member_001',
        display_name='OTHER UUID',role='admin',countries=['SG']))
    body,_=start_login(c,g,userid='member_001')
    assert c.post('/v1/auth/wecom/callback',json=body).status_code==401
    assert c.get('/v1/me',headers={'Authorization':'Bearer '+login['access_token']}).status_code==401


def test_identity_call_audit_cannot_persist_arbitrary_provider_text(wecom):
    from verdantrock_leads.api.auth import ApiError
    from uuid import uuid4
    m,_,_,_,_=wecom
    receipt=dict(request_id=str(uuid4()),operation='member',synthetic=True,elapsed_seconds=.1,
        http_status=200,response_bytes=10,category='SENSITIVE-RAW-ERROR',api_code=0)
    with pytest.raises(ApiError):m['management'].identity_http_audit(receipt)
    assert b'SENSITIVE-RAW-ERROR' not in m['management'].path.read_bytes()


def test_token_error_invalidates_cache_without_repeating_code(wecom):
    from verdantrock_leads.api.auth import ApiError
    _,_,flow,_,_=wecom;g,t=gateway(flow.config);code=secrets.token_urlsafe(32)
    t.register_login(code,dict(errcode=42001,errmsg='SECRET'),{})
    with pytest.raises(ApiError):g.exchange(flow.config,code)
    assert [x['operation'] for x in t.calls]==['gettoken','getuserinfo']
    assert not g.token_cached


def test_live_transport_cannot_be_injected_as_development_identity(wecom):
    from verdantrock_leads.management.wecom_gateway import ServerWecomGateway,RequestsWecomTransport
    from verdantrock_leads.management.wecom import WecomFlow
    from verdantrock_leads.api.auth import ApiError
    from pydantic import SecretStr
    m,c,flow,_,_=wecom
    g=ServerWecomGateway(flow.config,lambda:SecretStr('NOT-A-REAL-SECRET'),RequestsWecomTransport())
    with pytest.raises(ApiError,match='production_identity_unconfigured'):WecomFlow(m['management'],flow.config,g)


def test_existing_mixed_case_uuid_works_and_admin_cannot_create_alias(wecom):
    from verdantrock_leads.management.contracts import EmployeeWrite
    from test_m3_api import headers
    m,c,flow,g,_=wecom
    body=EmployeeWrite(issuer=flow.config.issuer,subject='Legacy_Member',display_name='Existing UUID',role='readonly',countries=['SG'])
    old=m['management'].bootstrap_employee(body)
    callback,_=start_login(c,g,userid='legacy_member')
    login=data(c.post('/v1/auth/wecom/callback',json=callback))
    assert data(c.get('/v1/me',headers={'Authorization':'Bearer '+login['access_token']}))['id']==old['id']
    response=m['client'].post('/v1/employees',json=body.model_copy(update={'subject':'LEGACY_MEMBER'}).model_dump(),
        headers=headers(m,key='no-case-alias'))
    assert response.status_code==409


def test_https_callback_is_exactly_bound_to_configured_origin(wecom):
    m,c,flow,g,_=wecom
    secure=TestClient(c.app,base_url='https://testserver')
    body,_=start_login(secure,g)
    response=secure.post('/v1/auth/wecom/callback',json=body)
    assert response.status_code==403 and response.json()['error']['code']=='callback_origin_mismatch'


def test_https_callback_has_secure_browser_cookie_and_one_use_state(wecom):
    from verdantrock_leads.api import create_app
    from verdantrock_leads.management.wecom import WecomFlow,OfflineWecomGateway
    m,c,flow,_,_=wecom;gateway=OfflineWecomGateway()
    config=flow.config.model_copy(update={'redirect_uri':'https://testserver/v1/auth/wecom/callback'})
    flow=WecomFlow(m['management'],config,gateway)
    c=TestClient(create_app(m['settings'],management=m['management'],wecom_flow=flow),base_url='https://testserver')
    start=c.post('/v1/auth/wecom/start',json={})
    assert 'Secure' in start.headers['set-cookie'] and 'HttpOnly' in start.headers['set-cookie']
    state=parse_qs(urlsplit(start.json()['data']['authorization_url']).query)['state'][0]
    code=secrets.token_urlsafe(40)
    gateway.register(code,dict(errcode=0,userid='member_001'),dict(errcode=0,userid='member_001',status=1))
    body=dict(state=state,code=code)
    assert c.get('/v1/auth/wecom/callback',params=body).status_code==200
    assert c.get('/v1/auth/wecom/callback',params=body).status_code==401


def test_process_interruption_retains_unknown_call_without_masking_stop(monkeypatch):
    from verdantrock_leads.management.wecom import WecomSettings
    config=WecomSettings(corp_id='ww_isolated_company',agent_id='1000002',
        redirect_uri='https://login.example.invalid/v1/auth/wecom/callback')
    g,t=gateway(config)
    def stop(*args,**kwargs):raise SystemExit()
    monkeypatch.setattr(t,'get',stop)
    with pytest.raises(SystemExit):g.exchange(config,'ISOLATED_CODE')
    assert len(g.receipts)==1 and g.receipts[0]['category']=='transport_error_unknown'
    assert g.receipts[0]['http_status'] is None
