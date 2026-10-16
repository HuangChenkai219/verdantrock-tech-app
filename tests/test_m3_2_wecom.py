"""WeCom preparation uses inert corporate responses, never real SSO or network."""
import secrets
from urllib.parse import parse_qs,urlsplit

import pytest
from fastapi.testclient import TestClient
from test_m3_1_management import managed,api,stores,data


@pytest.fixture
def wecom(managed):
    from verdantrock_leads.management.wecom import WecomSettings,WecomFlow,OfflineWecomGateway
    from verdantrock_leads.management.contracts import EmployeeWrite
    from verdantrock_leads.api import create_app
    settings=WecomSettings(corp_id='ww_isolated_company',agent_id='1000002',
        redirect_uri='https://login.example.invalid/v1/auth/wecom/callback')
    gateway=OfflineWecomGateway();flow=WecomFlow(managed['management'],settings,gateway)
    employee=managed['management'].bootstrap_employee(EmployeeWrite(issuer=settings.issuer,subject='member_001',
        display_name='SAME DISPLAY NAME',role='researcher',countries=['SG']))
    client=TestClient(create_app(managed['settings'],management=managed['management'],wecom_flow=flow))
    return managed,client,flow,gateway,employee


def start_login(c,gateway,*,userid='member_001',member=None,identity=None):
    start=data(c.post('/v1/auth/wecom/start',json={}))
    query=parse_qs(urlsplit(start['authorization_url']).query)
    assert 'code_challenge' not in query and 'scope' not in query
    code=secrets.token_urlsafe(40)
    gateway.register(code,identity or dict(errcode=0,userid=userid),
        member or dict(errcode=0,userid=userid,status=1))
    return dict(state=query['state'][0],code=code),start


def test_wecom_existing_uuid_rbac_browser_binding_replay_and_logout(wecom):
    m,c,flow,gateway,employee=wecom
    body,start=start_login(c,gateway)
    assert start['synthetic'] and not start['production_auth_configured']
    outsider=TestClient(c.app)
    assert outsider.post('/v1/auth/wecom/callback',json=body).status_code==401
    login=data(c.post('/v1/auth/wecom/callback',json=body))
    headers={'Authorization':'Bearer '+login['access_token']}
    me=data(c.get('/v1/me',headers=headers))
    assert me['id']==employee['id'] and me['role']=='researcher'
    assert c.get('/v1/employees',headers=headers).status_code==403
    assert c.post('/v1/auth/wecom/callback',json=body).status_code==401
    assert body['code'].encode() not in m['management'].path.read_bytes()
    assert login['access_token'].encode() not in m['management'].path.read_bytes()
    data(c.post('/v1/auth/logout',json={},headers=dict(headers,**{'Idempotency-Key':'wecom-logout','If-Match':'"'+me['revision']+'"'})))
    assert c.get('/v1/me',headers=headers).status_code==401


@pytest.mark.parametrize('bad',['external','unknown_member','disabled_member','wrong_user','member_error','unknown_status'])
def test_wecom_no_auto_provisioning_or_unverified_members(wecom,bad):
    m,c,flow,gateway,employee=wecom
    options={
        'external':dict(identity=dict(errcode=0,openid='external-person')),
        'unknown_member':dict(userid='not-provisioned'),
        'disabled_member':dict(member=dict(errcode=0,userid='member_001',status=2)),
        'wrong_user':dict(member=dict(errcode=0,userid='different',status=1)),
        'member_error':dict(member=dict(errcode=60011,errmsg='never persist raw provider error')),
        'unknown_status':dict(member=dict(errcode=0,userid='member_001')),
    }
    before=m['management'].list('employee')['items']
    body,_=start_login(c,gateway,**options[bad])
    response=c.post('/v1/auth/wecom/callback',json=body)
    assert response.status_code==401 and 'never persist' not in response.text
    assert m['management'].list('employee')['items']==before


def test_wecom_member_invalidation_revokes_sessions_persistently(wecom):
    m,c,flow,gateway,employee=wecom
    body,_=start_login(c,gateway);login=data(c.post('/v1/auth/wecom/callback',json=body))
    headers={'Authorization':'Bearer '+login['access_token']}
    assert c.get('/v1/me',headers=headers).status_code==200
    gateway.members['member_001']=dict(errcode=0,userid='member_001',status=2)
    assert c.get('/v1/me',headers=headers).status_code==401
    gateway.members['member_001']=dict(errcode=0,userid='member_001',status=1)
    assert c.get('/v1/me',headers=headers).status_code==401
    assert m['management'].authenticate(login['access_token']) is None


def test_wecom_mapping_is_corp_and_user_not_name_and_production_closed(wecom):
    from verdantrock_leads.management.wecom import WecomSettings,WecomFlow,OfflineWecomGateway
    from verdantrock_leads.api import create_app
    from verdantrock_leads.api.contracts import ApiSettings
    from verdantrock_leads.api.auth import ApiError
    m,c,flow,gateway,employee=wecom
    other=WecomSettings(corp_id='ww_other_company',agent_id='1000002',redirect_uri=flow.config.redirect_uri)
    assert other.issuer!=flow.config.issuer
    other_flow=WecomFlow(m['management'],other,OfflineWecomGateway())
    prod=TestClient(create_app(ApiSettings(),management=m['management'],wecom_flow=flow))
    assert prod.post('/v1/auth/wecom/start',json={}).status_code==503
    with pytest.raises(ApiError):WecomFlow(m['management'],other,object())
    with pytest.raises(ValueError):WecomSettings(corp_id='ww_other',agent_id='1',redirect_uri='http://localhost/callback')


def test_wecom_code_reuse_new_state_and_restart_fail_closed(wecom):
    from verdantrock_leads.management.wecom import WecomFlow
    m,c,flow,gateway,employee=wecom
    body,_=start_login(c,gateway);data(c.post('/v1/auth/wecom/callback',json=body))
    second,_=start_login(c,gateway);second['code']=body['code']
    assert c.post('/v1/auth/wecom/callback',json=second).status_code==401
    restarted=WecomFlow(m['management'],flow.config,gateway)
    assert restarted.pending=={}


@pytest.mark.parametrize('change',[dict(enabled=False),dict(role='readonly')])
def test_wecom_local_account_and_permissions_revoke_existing_access(wecom,change):
    from test_m3_1_management import employee_input
    from test_m3_api import headers
    m,c,flow,gateway,employee=wecom
    body,_=start_login(c,gateway);token=data(c.post('/v1/auth/wecom/callback',json=body))['access_token']
    response=m['client'].put('/v1/employees/'+employee['id'],json=employee_input(employee,**change),
        headers=headers(m,key='update-wecom-member',revision=employee['revision']))
    data(response)
    assert c.get('/v1/me',headers={'Authorization':'Bearer '+token}).status_code==401


def test_wecom_browser_get_callback_and_secure_response_policy(wecom):
    m,c,flow,gateway,employee=wecom
    body,_=start_login(c,gateway)
    response=c.get('/v1/auth/wecom/callback',params=body)
    assert response.status_code==200 and response.headers['Cache-Control']=='no-store'
    assert response.headers['Referrer-Policy']=='no-referrer'
    assert c.get('/v1/auth/wecom/callback',params=body).status_code==401
