"""No real IdP, tokens, employee directory or production initialization."""
from datetime import datetime,timedelta,timezone
import hashlib,json,secrets
from urllib.parse import urlsplit,parse_qs

import pytest
from fastapi.testclient import TestClient
from test_m3_1_management import managed,api,stores,data
from test_m3_api import headers


def flow_for(managed):
    from verdantrock_leads.management.oidc import OidcFlow,OidcSettings,OfflineOidcGateway
    gateway=OfflineOidcGateway()
    config=OidcSettings(issuer=managed['adapter'].issuer,authorization_endpoint='https://identity.example.invalid/authorize',
        token_endpoint='https://identity.example.invalid/token',client_id='isolated-client',redirect_uri='http://127.0.0.1:8765/callback')
    return OidcFlow(managed['management'],config,gateway),gateway


def claims(flow,expected_nonce,**changes):
    from verdantrock_leads.management.oidc import ValidatedIdentityToken
    now=datetime.now(timezone.utc)
    return ValidatedIdentityToken(**dict(dict(issuer=flow.config.issuer,subject='researcher',audience=[flow.config.client_id],
        nonce=expected_nonce,issued_at=now-timedelta(seconds=1),expires_at=now+timedelta(minutes=5)),**changes))


def test_pkce_identity_flow_api_reuses_sessions_and_production_stays_closed(managed):
    from verdantrock_leads.api import create_app
    from verdantrock_leads.api.contracts import ApiSettings
    flow,gateway=flow_for(managed)
    c=TestClient(create_app(managed['settings'],management=managed['management'],identity_flow=flow))
    started=data(c.post('/v1/auth/oidc/start',json={}))
    params=parse_qs(urlsplit(started['authorization_url']).query)
    assert params['code_challenge_method']==['S256'] and params['response_type']==['code']
    code=secrets.token_urlsafe(40)
    gateway.register(code,params['code_challenge'][0],claims(flow,params['nonce'][0]))
    body=dict(state=params['state'][0],code=code)
    login=data(c.post('/v1/auth/oidc/callback',json=body))
    token=login['access_token']
    assert c.get('/v1/me',headers={'Authorization':'Bearer '+token}).status_code==200
    assert c.post('/v1/auth/oidc/callback',json=body).status_code==401
    raw=managed['management'].path.read_bytes()
    assert token.encode() not in raw and code.encode() not in raw and params['nonce'][0].encode() not in raw
    production=TestClient(create_app(ApiSettings(),management=managed['management'],identity_flow=flow))
    assert production.post('/v1/auth/oidc/start',json={}).status_code==503


@pytest.mark.parametrize('bad',['issuer','audience','nonce','expired','future'])
def test_identity_claim_mismatch_is_closed(managed,bad):
    from verdantrock_leads.api.auth import ApiError
    flow,gateway=flow_for(managed);started=flow.start();params=parse_qs(urlsplit(started['authorization_url']).query)
    now=datetime.now(timezone.utc)
    changes={'issuer':dict(issuer='https://other.example.invalid'),'audience':dict(audience=['other']),
        'nonce':dict(nonce='invalid'),'expired':dict(expires_at=now-timedelta(seconds=1)),
        'future':dict(issued_at=now+timedelta(minutes=10))}[bad]
    code=secrets.token_urlsafe(40);gateway.register(code,params['code_challenge'][0],claims(flow,params['nonce'][0],**changes))
    with pytest.raises(ApiError,match='unauthenticated'):flow.complete(params['state'][0],code)
    assert not gateway.grants


def test_restart_abandons_pkce_transaction_without_unsafe_recovery(managed):
    from verdantrock_leads.api.auth import ApiError
    flow,gateway=flow_for(managed);state=parse_qs(urlsplit(flow.start()['authorization_url']).query)['state'][0]
    replacement,_=flow_for(managed)
    with pytest.raises(ApiError,match='unauthenticated'):replacement.complete(state,'unused')


def test_lifecycle_rehearsal_backup_restore_revokes_sessions_without_budget_restore(managed,tmp_path):
    from verdantrock_leads.management.lifecycle import ManagementLifecycle
    life=ManagementLifecycle(tmp_path)
    plan=life.plan(tmp_path/'future-management.sqlite3')
    assert plan['production_execution_ready'] is False and plan['schema_version']=='management0001'
    backup=life.backup(managed['management'].path,tmp_path/'backup.sqlite3',actor='isolated-admin')
    restored=life.restore(backup,tmp_path/'restored.sqlite3',actor='isolated-admin')
    from verdantrock_leads.management.service import ManagementService
    service=ManagementService(tmp_path/'restored.sqlite3',isolated_root=tmp_path)
    assert service.authenticate(managed['tokens']['admin']) is None
    assert restored['requires_authority_reconciliation'] and restored['budget_restored'] is False
    assert managed['app'].state.worker.budget()['requests']==0
    with pytest.raises((ValueError,FileExistsError)):
        life.restore(backup,tmp_path/'restored.sqlite3',actor='isolated-admin')
