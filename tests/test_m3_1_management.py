"""Isolated management, sessions and HTTP acceptance. No real IdP/provider."""
from datetime import datetime, timedelta, timezone
import hashlib
import secrets
import json

import pytest
from fastapi.testclient import TestClient

from test_m3_api import api, headers, stores, spec


@pytest.fixture
def managed(api, tmp_path):
    from verdantrock_leads.management.service import ManagementService
    from verdantrock_leads.management.identity import FixtureIdentityAdapter, VerifiedIdentity
    from verdantrock_leads.management.contracts import EmployeeWrite
    from verdantrock_leads.api import create_app
    service = ManagementService.create(tmp_path/'management.sqlite3', isolated_root=tmp_path)
    adapter = FixtureIdentityAdapter()
    identities = {}
    for role in ('admin', 'researcher', 'sales', 'readonly'):
        row = service.bootstrap_employee(EmployeeWrite(issuer=adapter.issuer, subject=role,
            display_name='ISOLATED '+role, role=role, countries=['SG']))
        identities[role] = row
    app = create_app(api['settings'], management=service, identity_adapter=adapter)
    client = TestClient(app, raise_server_exceptions=False)
    tokens = {}
    for role in identities:
        challenge = client.post('/v1/auth/login', json={}).json()['data']
        code = secrets.token_urlsafe(32)
        adapter.register(code, VerifiedIdentity(issuer=adapter.issuer, subject=role))
        r = client.post('/v1/auth/callback', json=dict(state=challenge['state'], code=code))
        assert r.status_code == 200, r.text
        tokens[role] = r.json()['data']['access_token']
    return dict(**{k:v for k,v in api.items() if k not in {'app','client','tokens'}},
        app=app, client=client, tokens=tokens, management=service, adapter=adapter, employees=identities)


def data(response, status=200):
    assert response.status_code == status, response.text
    return response.json()['data']


def employee_input(row, **changes):
    return {**{k:v for k,v in row['value'].items() if k!='preferences'},**changes}


def test_login_current_employee_and_no_client_role(managed):
    c=managed['client']
    me=data(c.get('/v1/me',headers=headers(managed,'researcher')))
    assert me['role']=='researcher' and me['enabled']
    assert c.get('/v1/me').status_code==401
    assert c.post('/v1/auth/login',json={'role':'admin'}).status_code==422
    assert c.post('/v1/auth/callback',json={'state':'x'*40,'code':'x'*40}).status_code==401
    assert c.get('/v1/employees',headers=headers(managed,'researcher')).status_code==403
    assert c.get('/v1/worker/budget',headers=headers(managed,'readonly')).status_code==403
    assert data(c.get('/v1/worker/plans',headers=headers(managed)))['items']==[]


def test_session_logout_and_employee_disable_invalidate_all(managed):
    c=managed['client']; row=managed['employees']['researcher']
    r=c.put('/v1/employees/'+row['id'],headers=headers(managed,key='disable',revision=row['revision']),
        json=employee_input(row,enabled=False))
    data(r)
    assert c.get('/v1/me',headers=headers(managed,'researcher')).status_code==401
    me=data(c.get('/v1/me',headers=headers(managed,'sales')))
    data(c.post('/v1/auth/logout',json={},headers=headers(managed,'sales',key='logout',revision=me['revision'])))
    assert c.get('/v1/me',headers=headers(managed,'sales')).status_code==401


def test_role_change_revokes_sessions_and_no_last_admin_disable(managed):
    c=managed['client']; row=managed['employees']['researcher']
    data(c.put('/v1/employees/'+row['id'],json=employee_input(row,role='readonly'),
        headers=headers(managed,key='demote',revision=row['revision'])))
    assert c.get('/v1/me',headers=headers(managed,'researcher')).status_code==401
    admin=managed['employees']['admin']
    assert c.put('/v1/employees/'+admin['id'],json=employee_input(admin,enabled=False),
        headers=headers(managed,key='last-admin',revision=admin['revision'])).status_code==409


@pytest.mark.parametrize('kind,value',[
    ('country',dict(code='SG',name='Singapore')),
    ('region',dict(country_code='SG',key='west',name='West',level='district')),
    ('industry',dict(key='concrete',name='Concrete',priority=1)),
    ('keyword',dict(country_code='SG',industry='concrete',language='en',terms=['ready mix','precast'],exclusions=['contractor'])),
    ('search_rule',dict(country_code='SG',region='west',industry='concrete',providers=['sg_acra'])),
    ('provider',dict(provider='sg_acra',country_code='SG',priority=1,enabled=True,purposes=['registry_identity'])),
    ('execution_policy',dict(country_code='SG',region='west',industry='concrete',
        schedule=dict(timezone='Asia/Singapore',local_time='09:00:00',anchor_date='2026-10-16'),
        daily_runs=1,requests_per_run=6,requests_per_day=6,budget_microusd=0)),
])
def test_typed_config_persistence_revision_and_no_live_activation(managed,kind,value):
    c=managed['client'];body=dict(kind=kind,value=value)
    first=data(c.post('/v1/configurations',json=body,headers=headers(managed,key='config-'+kind)),201)
    again=data(c.post('/v1/configurations',json=body,headers=headers(managed,key='config-'+kind)),201)
    assert first['id']==again['id'] and first['effective'] is False
    changed=data(c.put('/v1/configurations/'+first['id'],json=body,
        headers=headers(managed,key='edit-'+kind,revision=first['revision'])))
    assert changed['revision']!=first['revision']
    assert c.put('/v1/configurations/'+first['id'],json=body,
        headers=headers(managed,key='stale-'+kind,revision=first['revision'])).status_code==409
    assert len(data(c.get('/v1/configurations?kind='+kind,headers=headers(managed)))['items'])==1
    assert data(c.get('/v1/worker/plans',headers=headers(managed)))['items']==[]
    from verdantrock_leads.management.service import ManagementService
    reopened=ManagementService(managed['management'].path,isolated_root=managed['settings'].isolated_root)
    assert reopened.get(first['id'])['id']==first['id']


def test_config_permissions_unique_and_atomic_batch(managed):
    c=managed['client'];b=dict(kind='country',value=dict(code='SG',name='Singapore'))
    assert c.post('/v1/configurations',json=b,headers=headers(managed,'readonly',key='bad')).status_code==403
    assert c.post('/v1/configurations',json=b,headers=headers(managed)).status_code==428
    first=data(c.post('/v1/configurations',json=b,headers=headers(managed,key='first')),201)
    assert c.post('/v1/configurations',json=b,headers=headers(managed,key='second')).status_code==409
    r=c.post('/v1/configurations/batch',json={'items':[b,b]},headers=headers(managed,key='batch'))
    assert r.status_code==409
    assert len(data(c.get('/v1/configurations',headers=headers(managed)))['items'])==1
    industry=dict(kind='industry',value=dict(key='rollback',name='Rollback'))
    assert c.post('/v1/configurations/batch',json={'items':[industry,industry]},headers=headers(managed,key='atomic')).status_code==409
    assert data(c.get('/v1/configurations?kind=industry',headers=headers(managed)))['items']==[]
    assert c.put('/v1/configurations/'+first['id'],json={'kind':'provider','value':{'provider':'unknown','country_code':'SG'}},
        headers=headers(managed,key='invalid',revision=first['revision'])).status_code==422


def test_profile_notifications_and_cross_employee_access(managed):
    c=managed['client'];h=headers(managed,'researcher');me=data(c.get('/v1/me',headers=h))
    changed=data(c.put('/v1/me/profile',json=dict(display_name='Research',locale='zh-CN',theme='dark',timezone='Asia/Singapore'),
        headers=headers(managed,'researcher',key='profile',revision=me['revision'])))
    assert changed['value']['preferences']['theme']=='dark'
    n=managed['management'].notify(me['id'],'task_completed','00000000-0000-0000-0000-000000000001')
    notes=data(c.get('/v1/notifications',headers=h))['items']
    assert notes[0]['id']==n['id']
    assert c.post('/v1/notifications/'+n['id']+'/read',json={},headers=headers(managed,'sales',key='steal',revision=n['revision'])).status_code==404
    data(c.post('/v1/notifications/'+n['id']+'/read',json={},headers=headers(managed,'researcher',key='read',revision=n['revision'])))


def approval_body():
    return dict(scope=dict(country_code='SG',region='sg_west_tile8',industries=['ready_mix_concrete_manufacturer'],
        purposes=['registry_identity'],providers=['sg_acra']),valid_from='2026-10-16T00:00:00Z',
        valid_until='2026-10-17T00:00:00Z',maximum_requests=18,maximum_daily_requests=18,
        maximum_cost_microusd=0,minimum_interval_seconds=86400,source_version='discovery_then_lock',
        license_reference='Singapore Open Data Licence; approval still requires independent live authorization')


def test_approval_review_separation_revocation_and_no_authority_issued(managed):
    c=managed['client'];before=managed['app'].state.worker.budget()
    row=data(c.post('/v1/authorization-requests',json=approval_body(),headers=headers(managed,'researcher',key='proposal')),201)
    url='/v1/authorization-requests/'+row['id']+'/decision'
    body=dict(action='approve',reason='Isolated business review only')
    assert c.post(url,json=body,headers=headers(managed,'researcher',key='self',revision=row['revision'])).status_code==403
    approved=data(c.post(url,json=body,headers=headers(managed,key='approve',revision=row['revision'])))
    assert approved['value']['status']=='approved_non_executable' and not approved['effective']
    revoked=data(c.post(url,json=dict(action='revoke',reason='Withdraw isolated approval'),
        headers=headers(managed,key='revoke',revision=approved['revision'])))
    assert revoked['value']['status']=='revoked'
    assert managed['app'].state.worker.budget()==before
    assert data(c.get('/v1/authorization-requests/'+row['id']+'/history',headers=headers(managed)))['items']


def test_export_review_sales_owner_expiry_and_rights_recheck(managed):
    c=managed['client'];body=dict(mode='review',query=dict(country_code='SG',provider='sg_acra',limit=100))
    assert c.post('/v1/exports',json=body,headers=headers(managed,'readonly',key='no')).status_code==403
    assert c.post('/v1/exports',json={**body,'mode':'sales'},headers=headers(managed,'researcher',key='sales')).status_code==403
    row=data(c.post('/v1/exports',json=body,headers=headers(managed,'researcher',key='export')),202)
    assert row['value']['status']=='completed'
    same=data(c.post('/v1/exports',json=body,headers=headers(managed,'researcher',key='export')),202)
    assert same['id']==row['id']
    url='/v1/exports/'+row['id']+'/download'
    assert c.get(url,headers=headers(managed,'sales')).status_code==404
    csv=c.get(url,headers=headers(managed,'researcher'));assert csv.status_code==200 and 'attachment' in csv.headers['content-disposition']
    assert 'phone' not in csv.text and 'email' not in csv.text
    managed['app'].state.leads.registry.config.rights.commercial_internal='denied'
    assert c.get(url,headers=headers(managed,'researcher')).status_code==403
    assert c.get('/v1/exports/../../.env/download',headers=headers(managed)).status_code!=200


def test_production_and_legacy_auth_cannot_bypass_managed_staff(managed):
    from verdantrock_leads.api import create_app
    from verdantrock_leads.api.contracts import ApiSettings
    prod=TestClient(create_app(ApiSettings(),management=managed['management'],identity_adapter=managed['adapter']))
    assert prod.post('/v1/auth/login',json={}).status_code==503
    assert prod.get('/v1/me',headers=headers(managed)).status_code==503
    app=create_app(managed['settings'],management=managed['management'],identity_adapter=managed['adapter'],identities=managed['identities'])
    c=TestClient(app)
    legacy='Bearer '+('x'*40)
    assert c.get('/v1/me',headers={'Authorization':legacy,'X-Role':'admin'}).status_code==401


def test_session_and_challenge_secrets_not_persisted(managed):
    raw=managed['management'].path.read_bytes()
    for token in managed['tokens'].values(): assert token.encode() not in raw
    audit=data(managed['client'].get('/v1/audit',headers=headers(managed)))['items']
    assert audit and all('access_token' not in json.dumps(x) for x in audit)


def test_configuration_schema_history_and_activation_preview(managed):
    c=managed['client'];h=headers(managed)
    schema=data(c.get('/v1/configuration-schema',headers=h))
    assert 'requests_per_day' in schema['execution_policy']['properties']
    row=data(c.post('/v1/configurations',json=dict(kind='provider',value=dict(provider='google_places',
        country_code='SG',purposes=['place_discovery'],enabled=True)),headers=headers(managed,key='disabled-source')),201)
    preview=data(c.get('/v1/configurations/'+row['id']+'/activation',headers=h))
    assert not preview['effective'] and not preview['real_network_enabled']
    assert 'source_authorization_required' in preview['blocked_reasons']
    assert data(c.get('/v1/configurations/'+row['id']+'/history',headers=h))['items']
    assert data(c.get('/v1/authorizations',headers=h))['items']==[]


def test_export_expiration_csv_formula_and_sales_eligibility(managed):
    from sqlalchemy import select
    from sqlalchemy.orm import Session
    from verdantrock_leads.b2b_sources.acra.db import ACRACandidate
    c=managed['client']
    # Isolated source fixture only; never a real company nor business acceptance.
    with Session(managed['stores']['engine']) as con,con.begin():
        candidate=con.scalar(select(ACRACandidate))
        dto=json.loads(candidate.dto_json);dto['raw_company_name']='=ISOLATED()'
        dto['facts']['company_name']['value']='=ISOLATED()'
        candidate.dto_json=json.dumps(dto)
    body=dict(mode='review',query=dict(country_code='SG',provider='sg_acra',limit=100))
    row=data(c.post('/v1/exports',json=body,headers=headers(managed,key='formula')),202)
    content=c.get('/v1/exports/'+row['id']+'/download',headers=headers(managed))
    assert content.status_code==200 and "'=ISOLATED()" in content.text
    with managed['management'].connect(True) as con:
        v=dict(row['value'],expires_at='2000-01-01T00:00:00+00:00')
        con.execute('UPDATE objects SET value=? WHERE id=?',(json.dumps(v),row['id']))
    assert c.get('/v1/exports/'+row['id']+'/download',headers=headers(managed)).status_code==410
    sales=data(c.post('/v1/exports',json={**body,'mode':'sales'},headers=headers(managed,'sales',key='not-approved')),202)
    assert sales['value']['receipt']['exported_records']==0


def test_login_state_code_single_use_and_session_expiry(managed):
    from verdantrock_leads.management.identity import VerifiedIdentity
    c=managed['client'];adapter=managed['adapter'];challenge=data(c.post('/v1/auth/login',json={}))
    code=secrets.token_urlsafe(40)
    adapter.register(code,VerifiedIdentity(issuer=adapter.issuer,subject='researcher'))
    body=dict(state=challenge['state'],code=code)
    data(c.post('/v1/auth/callback',json=body))
    assert c.post('/v1/auth/callback',json=body).status_code==401
    new=data(c.post('/v1/auth/login',json={}))
    assert c.post('/v1/auth/callback',json=dict(state=new['state'],code=code)).status_code==401
    with managed['management'].connect(True) as con:
        con.execute("UPDATE sessions SET expires_at='2000-01-01T00:00:00+00:00'")
    assert c.get('/v1/me',headers=headers(managed)).status_code==401


def test_employee_create_replay_audit_and_revoke_sessions(managed):
    c=managed['client'];body=employee_input(managed['employees']['readonly'],subject='new-reader',display_name='New')
    row=data(c.post('/v1/employees',json=body,headers=headers(managed,key='employee')),201)
    assert data(c.post('/v1/employees',json=body,headers=headers(managed,key='employee')),201)['id']==row['id']
    assert c.post('/v1/employees',json={**body,'role':'admin'},headers=headers(managed,key='employee')).status_code==409
    target=managed['employees']['researcher']
    data(c.post('/v1/employees/'+target['id']+'/sessions/revoke',json={},
        headers=headers(managed,key='admin-revoke',revision=target['revision'])))
    assert c.get('/v1/me',headers=headers(managed,'researcher')).status_code==401
    history=data(c.get('/v1/employees/'+target['id']+'/history',headers=headers(managed)))
    assert any(r['action']=='employee_sessions_revoked' for r in history['items'])


def test_concurrent_config_edits_only_one_wins(managed):
    from concurrent.futures import ThreadPoolExecutor
    from verdantrock_leads.management.contracts import ConfigurationWrite
    s=managed['management'];p=s.authenticate(managed['tokens']['admin'])
    b=ConfigurationWrite(kind='country',value=dict(code='SG',name='Singapore'))
    row=s.configuration(p,'create-concurrent',[b])
    def edit(n):
        try:
            s.configuration(p,'edit-concurrent-'+str(n),[b],row['id'],row['revision']);return 200
        except Exception as e: return e.status
    with ThreadPoolExecutor(2) as pool: statuses=list(pool.map(edit,range(2)))
    assert sorted(statuses)==[200,409]


def test_invalid_config_or_scope_never_changes_worker_authority(managed):
    c=managed['client'];budget=managed['app'].state.worker.budget()
    payload=dict(kind='execution_policy',value=dict(country_code='SG',region='west',industry='concrete',
        schedule=dict(timezone='Invalid/Zone',local_time='09:00:00',anchor_date='2026-10-16'),
        daily_runs=1,requests_per_run=10,requests_per_day=1,budget_microusd=0))
    assert c.post('/v1/configurations',json=payload,headers=headers(managed,key='bad-limit')).status_code==422
    assert c.post('/v1/configurations',json=dict(kind='country',value=dict(code='US',name='Other scope')),
        headers=headers(managed,key='wrong-scope')).status_code==403
    assert managed['app'].state.worker.budget()==budget
    assert c.post('/v1/worker/plans',json={**spec(),'handler':'provider','provider':'sg_acra'},
        headers=headers(managed,key='real-provider')).status_code==403


def test_export_denied_rights_persist_failure_not_payload(managed):
    c=managed['client'];managed['app'].state.leads.registry.config.rights.commercial_internal='denied'
    row=data(c.post('/v1/exports',json=dict(mode='review',query=dict(country_code='SG',provider='sg_acra')),
        headers=headers(managed,key='no-rights')),202)
    assert row['value']['status']=='failed' and row['value']['error_code']=='rights_denied'
    assert c.get('/v1/exports/'+row['id']+'/download',headers=headers(managed)).status_code==409


def test_management_protected_paths_and_reinitialization_denied(managed,tmp_path):
    from verdantrock_leads.management.service import ManagementService
    with pytest.raises((ValueError,FileExistsError)):
        ManagementService.create(managed['management'].path,isolated_root=tmp_path)
    from pathlib import Path
    with pytest.raises(ValueError):
        ManagementService.create(Path('data/leads.sqlite3'),isolated_root=Path.cwd())


def test_managed_identity_reuses_m1_review_map_and_m2_plan_commands(managed):
    c=managed['client'];h=headers(managed)
    plan=data(c.post('/v1/worker/plans',json=spec(),headers=headers(managed,key='managed-plan')),201)
    paused=data(c.post('/v1/worker/plans/'+plan['plan_id']+'/pause',json={},
        headers=headers(managed,key='managed-pause',revision=plan['revision'])))
    assert not paused['enabled']
    assert data(c.get('/v1/worker/history',headers=h))['items']==[]
    leads=data(c.get('/v1/leads',headers=headers(managed,'researcher')))['items']
    row=leads[0];url='/v1/reviews/registrations/'+row['candidate_id']
    reviewed=data(c.post(url,json=dict(action='defer',dimension='industry',reason='Isolated managed identity review'),
        headers=headers(managed,'researcher',key='managed-review',revision=row['revision'])))
    data(c.post(url,json=dict(action='undo',dimension='industry',reason='Undo isolated managed review'),
        headers=headers(managed,'researcher',key='managed-undo',revision=reviewed['revision'])))
    places=data(c.get('/v1/map/places',headers=headers(managed,'readonly')))['items']
    assert places[0]['geometry'] is None and places[0]['map_display']=='blocked'


def test_logout_operation_key_cannot_silently_target_a_new_session(managed):
    from verdantrock_leads.management.identity import VerifiedIdentity
    c=managed['client'];role='researcher';row=managed['employees'][role]
    data(c.post('/v1/auth/logout',json={},headers=headers(managed,role,key='same-logout',revision=row['revision'])))
    state=data(c.post('/v1/auth/login',json={}))['state'];code=secrets.token_urlsafe(40)
    managed['adapter'].register(code,VerifiedIdentity(issuer=managed['adapter'].issuer,subject=role))
    login=data(c.post('/v1/auth/callback',json=dict(state=state,code=code)))
    managed['tokens'][role]=login['access_token']
    assert c.post('/v1/auth/logout',json={},headers=headers(managed,role,key='same-logout',revision=row['revision'])).status_code==409
    assert c.get('/v1/me',headers=headers(managed,role)).status_code==200
