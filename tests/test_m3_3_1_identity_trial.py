"""Identity-only rehearsal: no company configuration or live authorization."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime,timedelta,timezone
import json
from urllib.parse import parse_qs,urlsplit

import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr

from verdantrock_leads.api.auth import ApiError
from verdantrock_leads.management.contracts import EmployeeWrite
from verdantrock_leads.management.service import ManagementService
from verdantrock_leads.management.wecom import WecomSettings
from verdantrock_leads.management.wecom_gateway import ServerWecomGateway,OfflineWecomTransport,RequestsWecomTransport


@pytest.fixture
def trial(tmp_path):
    from verdantrock_leads.management.wecom_trial import IdentityTrial,create_rehearsal_app
    config=WecomSettings(corp_id='ww_isolated_company',agent_id='1000002',
        redirect_uri='https://localhost/v1/auth/wecom/callback')
    m=ManagementService.create(tmp_path/'identity.sqlite3',isolated_root=tmp_path)
    e=m.bootstrap_employee(EmployeeWrite(issuer=config.issuer,subject='researcher_001',
        display_name='ISOLATED',role='researcher',countries=['SG']))
    gate=IdentityTrial.prepare_rehearsal(m,config,e['id'])
    wire=OfflineWecomTransport();g=ServerWecomGateway(config,lambda:SecretStr('ISOLATED'),wire,attempt_guard=gate)
    app=create_rehearsal_app(m,config,g,gate)
    captured={};start=app.state.flow.start
    def capture():
        result=start();captured.update(parse_qs(urlsplit(result[0]['authorization_url']).query));return result
    app.state.flow.start=capture
    return m,e,gate,wire,g,app,TestClient(app,base_url='https://localhost'),captured


def login(trial,userid='researcher_001',status=1):
    m,e,gate,wire,g,app,c,captured=trial
    assert c.get('/v1/auth/wecom/start').status_code==200
    code='ISOLATED-CODE-DO-NOT-LOG'
    wire.register_login(code,dict(errcode=0,userid=userid),dict(errcode=0,userid=userid,status=status))
    return c.get('/v1/auth/wecom/callback',params=dict(state=captured['state'][0],code=code))


def test_browser_cookie_login_original_uuid_roles_logout_and_five_attempts(trial):
    m,e,gate,wire,g,app,c,captured=trial
    response=login(trial)
    assert response.status_code==200 and 'access_token' not in response.text
    cookie=response.headers['set-cookie']
    assert 'Secure' in cookie and 'HttpOnly' in cookie and 'SameSite=lax' in cookie
    assert c.get('/v1/me').json()['id']==e['id']
    assert c.get('/v1/identity/admin-probe').status_code==403
    assert len(wire.calls)==5 and gate.summary()['requests']==5
    assert c.post('/v1/auth/logout',headers={'Origin':'https://localhost'}).status_code==200
    assert c.get('/v1/me').status_code==401 and len(wire.calls)==5
    assert gate.summary()['status']=='completed'
    with m.connect() as con:
        text=json.dumps([dict(r) for r in con.execute('SELECT * FROM audit')])
    assert 'ISOLATED-CODE' not in text and 'access_token' not in text
    assert b'ISOLATED-CODE' not in m.path.read_bytes()


def test_attempt_cap_is_persistent_and_new_prepare_cannot_reset(trial):
    from verdantrock_leads.management.wecom_trial import IdentityTrial
    m,e,gate,wire,g,app,c,_=trial
    login(trial);c.get('/v1/me');c.get('/v1/me')
    with pytest.raises(ApiError):g.member(app.state.flow.config,'researcher_001')
    assert len(wire.calls)==5
    reopened=IdentityTrial(m,gate.identity)
    assert reopened.summary()['requests']==5
    with pytest.raises(ApiError):IdentityTrial.prepare_rehearsal(m,app.state.flow.config,e['id'])


def test_uncertain_reservation_survives_process_reopen_and_blocks(trial):
    from verdantrock_leads.management.wecom_trial import IdentityTrial
    m,_,gate,wire,g,app,c,_=trial
    gate.reserve('gettoken')
    reopened=IdentityTrial(m,gate.identity)
    with pytest.raises(ApiError):reopened.reserve('gettoken')
    assert reopened.summary()['status']=='needs_reconciliation' and not wire.calls


def test_atomic_cap_prevents_two_workers_claiming_while_request_unsettled(trial):
    gate=trial[2]
    def reserve():
        try:return gate.reserve('gettoken')
        except ApiError:return None
    with ThreadPoolExecutor(max_workers=2) as pool: results=list(pool.map(lambda _:reserve(),range(2)))
    assert sum(x is not None for x in results)==1 and gate.summary()['requests']==1


@pytest.mark.parametrize('userid,status',[('outsider',1),('researcher_001',2),('researcher_001',5)])
def test_non_trial_or_inactive_member_never_gets_session(trial,userid,status):
    assert login(trial,userid,status).status_code==401
    m=trial[0]
    with m.connect() as con:assert con.execute('SELECT count(*) FROM sessions').fetchone()[0]==0


@pytest.mark.parametrize('path',['/v1/employees','/v1/worker/plans','/v1/leads','/docs','/openapi.json'])
def test_no_business_bootstrap_or_documentation_routes(trial,path):
    assert trial[6].get(path).status_code==404


def test_https_exact_origin_query_bounds_csrf_and_one_browser_start(trial):
    _,_,gate,wire,_,app,c,_=trial
    assert TestClient(app,base_url='http://localhost').get('/health').status_code==403
    assert c.get('/health',headers={'Host':'attacker.invalid'}).status_code==403
    assert c.get('/health',headers={'X-Forwarded-Proto':'http'}).status_code==403
    assert c.get('/v1/auth/wecom/start').status_code==200
    assert c.get('/v1/auth/wecom/start').status_code==409
    assert c.get('/v1/auth/wecom/callback?code=one&code=two&state=x').status_code==422
    assert c.post('/v1/auth/logout',headers={'Origin':'https://attacker.invalid'}).status_code==403
    assert not wire.calls


def test_live_transport_and_mutated_scope_cannot_enter_rehearsal(trial):
    from verdantrock_leads.management.wecom_trial import create_rehearsal_app
    m,e,gate,wire,g,app,_,_=trial;config=app.state.flow.config
    real=ServerWecomGateway(config,lambda:SecretStr('NEVER-READ'),RequestsWecomTransport(),attempt_guard=gate)
    with pytest.raises(ApiError):create_rehearsal_app(m,config,real,gate)
    with pytest.raises(ApiError):create_rehearsal_app(m,config.model_copy(update={'agent_id':'7'}),g,gate)
    assert gate.summary()['requests']==0


def test_expired_trial_blocks_before_mock_wire(trial,monkeypatch):
    import verdantrock_leads.management.wecom_trial as module
    m,_,gate,wire,g,_,_,_=trial
    future=(datetime.now(timezone.utc)+timedelta(hours=2)).isoformat()
    monkeypatch.setattr(module,'stamp',lambda:future)
    with pytest.raises(ApiError):g.member(g._config,'researcher_001')
    assert not wire.calls


def test_preflight_reports_company_unknowns_without_reading_secret(monkeypatch):
    from verdantrock_leads.management.wecom_trial import environment_readiness
    monkeypatch.setenv('VERDANTROCK_WECOM_APP_SECRET','SENSITIVE-DO-NOT-READ')
    result=environment_readiness()
    assert result['real_http_requests']==0 and result['live_execution_ready'] is False
    assert result['secret_value_read'] is False
    assert all(i['status']=='unknown' for i in result['company_checks'])
    assert 'SENSITIVE' not in json.dumps(result)


def test_interrupted_wire_is_not_replayed_or_reported_as_http_response(trial,monkeypatch):
    from verdantrock_leads.management.wecom_trial import IdentityTrial
    m,_,gate,wire,g,_,_,_=trial
    def interrupted(*args,**kwargs):raise SystemExit()
    monkeypatch.setattr(wire,'get',interrupted)
    with pytest.raises(SystemExit):g.member(g._config,'researcher_001')
    summary=IdentityTrial(m,gate.identity).summary()
    assert summary['requests']==1 and summary['status']=='needs_reconciliation'
    with pytest.raises(ApiError):g.member(g._config,'researcher_001')
    assert g.receipts[0]['http_status'] is None


def test_server_error_stops_without_refresh_or_second_attempt(trial,monkeypatch):
    from verdantrock_leads.management.wecom_gateway import IdentityGatewayError
    m,_,gate,wire,g,_,_,_=trial
    def denied(*args,**kwargs):raise IdentityGatewayError('http_error',http_status=403)
    monkeypatch.setattr(wire,'get',denied)
    with pytest.raises(ApiError):g.member(g._config,'researcher_001')
    with pytest.raises(ApiError):g.member(g._config,'researcher_001')
    assert gate.summary()['requests']==1 and gate.summary()['status']=='blocked'
