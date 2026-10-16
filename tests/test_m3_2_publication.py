"""Full publication/authority/real protocol chain, isolated with inert HTTP."""
from datetime import datetime, timedelta, timezone
import secrets

import pytest
from fastapi.testclient import TestClient

from test_m2_1_provider import environment, wire
from test_m3_1_management import managed, api, stores, data, employee_input
from test_m3_api import headers


@pytest.fixture
def publication(environment):
    from verdantrock_leads.management.service import ManagementService
    from verdantrock_leads.management.contracts import EmployeeWrite, ConfigurationWrite, AuthorizationRequest, ApprovalDecision
    from verdantrock_leads.management.identity import FixtureIdentityAdapter, VerifiedIdentity
    from verdantrock_leads.management.publication import PublicationService, PublicationDraft, ConfigRef
    from verdantrock_leads.api import create_app
    from verdantrock_leads.api.contracts import ApiSettings
    from verdantrock_leads.multi_source.odbl_store import ODbLStore
    e=environment;s=e['service'];s.set_enabled(e['plan']['plan_id'],False)
    m=ManagementService.create(e['tmp']/'management.sqlite3',isolated_root=e['tmp'])
    adapter=FixtureIdentityAdapter();actors={};tokens={}
    for role in ('admin','researcher','readonly'):
        employee=m.bootstrap_employee(EmployeeWrite(issuer=adapter.issuer,subject=role,display_name='ISOLATED '+role,role=role,countries=['SG']))
        code=secrets.token_urlsafe(40);adapter.register(code,VerifiedIdentity(adapter.issuer,role))
        token=m.login(m.challenge()['state'],code,adapter)['access_token']
        actors[role]=m.authenticate(token);tokens[role]=token
    a=actors['admin'];scope=e['spec'].scope
    values=[('country',dict(code='SG',name='Singapore')),
        ('region',dict(country_code='SG',key=scope.region,name='Verified cached tile',level='district',bbox=e['adapter'].router.config.regions[scope.region].bbox)),
        ('industry',dict(key=scope.industries[0],name='Ready mix',priority=1)),
        ('search_rule',dict(country_code='SG',region=scope.region,industry=scope.industries[0],providers=['sg_acra'])),
        ('provider',dict(country_code='SG',provider='sg_acra',priority=1,purposes=['registry_identity'])),
        ('execution_policy',dict(country_code='SG',region=scope.region,industry=scope.industries[0],
            schedule=e['spec'].schedule.model_dump(mode='json'),daily_runs=1,requests_per_run=6,requests_per_day=10,budget_microusd=0))]
    records=[m.configuration(a,'config-'+kind,[ConfigurationWrite(kind=kind,value=value)]) for kind,value in values]
    now=s.clock();request=AuthorizationRequest(scope=scope,valid_from=now-timedelta(seconds=10),valid_until=now+timedelta(days=7),
        maximum_requests=20,maximum_daily_requests=10,maximum_cost_microusd=0,minimum_interval_seconds=86400,
        source_version='discover_then_lock',license_reference='ISOLATED tested source rights; no real execution authorization')
    approval=m.request_authorization(actors['researcher'],'business-request',request)
    approved=m.decision(a,'business-approve',approval['revision'],approval['id'],ApprovalDecision(action='approve',reason='Isolated source and budget review'))
    p=PublicationService(m,s,isolated_root=e['tmp'])
    draft=PublicationDraft(configurations=[ConfigRef(id=r['id'],revision=r['revision']) for r in records],
        authorization_request_id=approval['id'],selection=e['spec'].acra_selection,limits=e['spec'].limits)
    osm=e['tmp']/'map.sqlite3';ODbLStore(osm)
    settings=ApiSettings(mode='development',isolated_root=e['tmp'],database=e['adapter'].database,osm_database=osm,worker_database=s.path)
    app=create_app(settings,management=m,identity_adapter=adapter,publication=p)
    client=TestClient(app,raise_server_exceptions=False)
    result=dict(e=e,m=m,p=p,draft=draft,actors=actors,tokens=tokens,records=records,approval=approved,app=app,client=client)
    yield result


def advance(p):
    service=p['p'];r=p['actors']['researcher'];a=p['actors']['admin']
    row=service.draft(r,'draft',p['draft'])
    row=service.validate(r,'validate',row['id'],row['revision'])
    row=service.decide(a,'approve-publication',row['id'],row['revision'],'approve','Isolated publication approval')
    return service.publish(a,'publish',row['id'],row['revision'])


def test_publication_to_due_worker_api_query_and_explicit_simulation_review(publication):
    p=publication;row=advance(p);s=p['e']['service']
    assert row['value']['status']=='published' and row['value']['worker_plan_id']
    assert not s.plan(row['value']['worker_plan_id'])['enabled'] and s.budget()['requests']==0
    row=p['p'].handoff(p['actors']['admin'],'bind',row['id'],row['revision'])
    assert row['value']['handoff']['synthetic'] and not row['value']['handoff']['real_network_enabled']
    p['e']['now'][0]+=timedelta(seconds=2)
    assert len(s.tick())==1
    from verdantrock_leads.worker.runtime import Worker
    assert Worker(s).run_once()
    run=s.history()[0];assert run['status']=='completed' and run['receipt']['processed_records']==1
    assert s.tick()==[] and s.budget()['requests']==5
    assert len(p['e']['transport'].calls)==5
    assert data(p['client'].get('/v1/leads',headers=headers(p,'researcher')))['items']
    job=data(p['client'].post('/v1/exports',json=dict(mode='review',query=dict(country_code='SG',provider='sg_acra',limit=100)),
        headers=headers(p,'researcher',key='review')),202)
    assert job['value']['status']=='completed' and job['value']['receipt']['synthetic'] is True
    csv=p['client'].get('/v1/exports/'+job['id']+'/download',headers=headers(p,'researcher'))
    assert csv.status_code==200 and 'simulation_only' in csv.text
    assert data(p['client'].get('/v1/worker/runs/'+run['execution_id'],headers=headers(p)))['provider_execution']['canonical_reservations']==5


def test_stale_revision_and_permission_change_stop_publication(publication):
    from verdantrock_leads.management.contracts import ConfigurationWrite
    from verdantrock_leads.api.auth import ApiError
    p=publication;s=p['p'];a=p['actors']['admin'];r=p['actors']['researcher']
    row=s.draft(r,'draft',p['draft']);cfg=p['records'][0]
    p['m'].configuration(a,'edit-country',[ConfigurationWrite(kind='country',value=dict(code='SG',name='Changed'))],cfg['id'],cfg['revision'])
    with pytest.raises(ApiError,match='configuration_changed'):s.validate(r,'validate',row['id'],row['revision'])
    assert p['e']['service'].budget()['requests']==0


def test_publication_snapshot_immutable_and_repeated_publish_one_plan(publication):
    p=publication;row=advance(p);s=p['e']['service']
    repeated=p['p'].publish(p['actors']['admin'],'publish-again',row['id'],row['revision'])
    assert repeated['value']['worker_plan_id']==row['value']['worker_plan_id']
    assert len(s.plans())==2  # Original isolated fixture + exactly one new plan.
    from verdantrock_leads.management.contracts import ConfigurationWrite
    cfg=p['records'][0]
    p['m'].configuration(p['actors']['admin'],'new-draft-edit',[ConfigurationWrite(kind='country',value=dict(code='SG',name='New name'))],cfg['id'],cfg['revision'])
    assert p['m'].get(row['id'])['value']['snapshot']==row['value']['snapshot']


def test_revocation_blocks_next_request_and_retains_authority_history(publication):
    from verdantrock_leads.management.contracts import ApprovalDecision
    p=publication;row=advance(p);row=p['p'].handoff(p['actors']['admin'],'bind',row['id'],row['revision'])
    approval=p['m'].get(p['approval']['id']);original=p['e']['transport'].request
    def revoke(*args,**kwargs):
        value=original(*args,**kwargs)
        p['p'].revoke_request(p['actors']['admin'],'withdraw',approval['id'],approval['revision'],ApprovalDecision(action='revoke',reason='Stop isolated request in flight'))
        return value
    p['e']['transport'].request=revoke;p['e']['now'][0]+=timedelta(seconds=2)
    s=p['e']['service'];s.tick()
    from verdantrock_leads.worker.runtime import Worker
    Worker(s).run_once();run=s.history()[0]
    assert len(p['e']['transport'].calls)==1 and s.budget()['requests']==1
    assert run['status']=='needs_reconciliation' and run['error_code']=='unsafe_resume'
    assert s.authorization(row['value']['handoff']['authorization_id'])['revoked']


def test_ordinary_http_cannot_supply_authority_or_enable_live_provider(publication):
    p=publication;c=p['client']
    assert c.post('/v1/publications',json=p['draft'].model_dump(mode='json'),headers=headers(p,'readonly',key='forbid')).status_code==403
    body={**p['draft'].model_dump(mode='json'),'live':True}
    assert c.post('/v1/publications',json=body,headers=headers(p,'researcher',key='bad')).status_code==422
    row=advance(p)
    assert c.post('/v1/publications/'+row['id']+'/handoff',json={'synthetic':False},
        headers=headers(p,key='no',revision=row['revision'])).status_code==422


def test_root_commit_then_process_exit_reconciles_without_duplicate_plan(publication,monkeypatch):
    p=publication;s=p['p'];r=p['actors']['researcher'];a=p['actors']['admin']
    row=s.draft(r,'draft',p['draft']);row=s.validate(r,'check',row['id'],row['revision'])
    row=s.decide(a,'approve',row['id'],row['revision'],'approve','Isolated two-person approval')
    original=p['e']['service'].management_command
    def crash(**kwargs):
        original(**kwargs);raise SystemExit()
    monkeypatch.setattr(p['e']['service'],'management_command',crash)
    with pytest.raises(SystemExit):s.publish(a,'publish',row['id'],row['revision'])
    assert p['m'].get(row['id'])['value']['status']=='publishing'
    monkeypatch.setattr(p['e']['service'],'management_command',original)
    recovered=s.reconcile(a,row['id'])
    assert recovered['value']['status']=='published' and len(p['e']['service'].plans())==2
    assert p['e']['service'].budget()['requests']==0


def test_revoke_during_handoff_records_root_tombstone_before_bind(publication,monkeypatch):
    from verdantrock_leads.management.contracts import ApprovalDecision
    from verdantrock_leads.worker.contracts import WorkerError
    p=publication;row=advance(p);worker=p['e']['service'];original=worker.publication_authority_command
    def revoke_first(**kwargs):
        if kwargs['action']=='bind':
            p['p'].revoke_request(p['actors']['admin'],'revoke-before-bind',p['approval']['id'],p['approval']['revision'],
                ApprovalDecision(action='revoke',reason='Withdraw before isolated root bind'))
        return original(**kwargs)
    monkeypatch.setattr(worker,'publication_authority_command',revoke_first)
    with pytest.raises(WorkerError,match='authorization_revoked'):
        p['p'].handoff(p['actors']['admin'],'bind',row['id'],row['revision'])
    link=p['m'].list('authority_link')['items'][0]
    assert worker.authorization(link['value']['grant']['authorization_id'])['revoked']
    assert worker.budget()['requests']==0 and not worker.plan(row['value']['worker_plan_id'])['enabled']


def test_source_rights_and_budget_remain_hard_gates(publication):
    from verdantrock_leads.worker.runtime import Worker
    p=publication;p['draft'].limits.max_requests=4
    row=advance(p);row=p['p'].handoff(p['actors']['admin'],'bind',row['id'],row['revision'])
    s=p['e']['service'];p['e']['now'][0]+=timedelta(seconds=2);s.tick();Worker(s).run_once()
    assert s.history()[0]['error_code']=='request_budget' and s.budget()['requests']==4
    assert len(p['e']['transport'].calls)==4


def test_configuration_change_does_not_mutate_already_published_scope(publication):
    from verdantrock_leads.management.contracts import ConfigurationWrite
    p=publication;row=advance(p);s=p['e']['service'];before=s.plan(row['value']['worker_plan_id'])
    cfg=p['records'][-1];changed=dict(cfg['value'],requests_per_run=1)
    p['m'].configuration(p['actors']['admin'],'policy-revision',[ConfigurationWrite(kind='execution_policy',value=changed)],cfg['id'],cfg['revision'])
    assert s.plan(before['plan_id'])==before
    d=data(p['client'].get('/v1/publications/'+row['id']+'/diff',headers=headers(p)))
    assert len(d['items'])==1 and d['snapshot_unchanged']


def test_root_grant_commit_crash_is_observable_and_locally_reconcilable(publication,monkeypatch):
    p=publication;row=advance(p);worker=p['e']['service'];original=worker.publication_authority_command
    def crash(**kwargs):
        original(**kwargs);raise SystemExit()
    monkeypatch.setattr(worker,'publication_authority_command',crash)
    with pytest.raises(SystemExit):p['p'].handoff(p['actors']['admin'],'bind',row['id'],row['revision'])
    row=p['p'].read(p['actors']['admin'],row['id'])
    assert row['execution_gate']['state']=='needs_reconciliation'
    monkeypatch.setattr(worker,'publication_authority_command',original)
    recovered=data(p['client'].post('/v1/publications/'+row['id']+'/reconcile',json={},
        headers=headers(p,key='recover',revision=row['revision'])))
    assert recovered['value']['handoff']['status']=='bound' and worker.budget()['requests']==0
    assert len(worker.authorizations())==2


def test_multilingual_configuration_is_frozen_without_changing_acra_filter(publication):
    from verdantrock_leads.management.contracts import ConfigurationWrite
    from verdantrock_leads.management.publication import ConfigRef
    p=publication
    for language,terms in [('en',['ready mix']),('ms',['konkrit']),('zh-CN',['预拌混凝土'])]:
        row=p['m'].configuration(p['actors']['admin'],'keyword-'+language,[ConfigurationWrite(kind='keyword',
            value=dict(country_code='SG',industry=p['e']['spec'].scope.industries[0],language=language,terms=terms))])
        p['draft'].configurations.append(ConfigRef(id=row['id'],revision=row['revision']))
    row=advance(p)
    assert len(row['value']['snapshot']['configurations'])==9
    assert row['value']['snapshot']['worker_spec']['acra_selection']['code']=='23951'


def test_pending_provider_request_cannot_be_replayed_after_lease_loss(publication):
    from verdantrock_leads.worker.runtime import Worker
    from verdantrock_leads.worker.contracts import WorkerError
    p=publication;row=advance(p);p['p'].handoff(p['actors']['admin'],'bind',row['id'],row['revision'])
    e=p['e'];original=e['transport'].request
    def crash(*args,**kwargs):
        if len(e['transport'].calls)==1:raise SystemExit()
        return original(*args,**kwargs)
    e['transport'].request=crash;e['now'][0]+=timedelta(seconds=2);s=e['service'];s.tick()
    with pytest.raises(SystemExit):Worker(s).run_once()
    e['now'][0]+=timedelta(seconds=20);s.recover();run=s.history()[0]
    assert run['status']=='needs_reconciliation' and s.budget()['requests']==2
    with pytest.raises(WorkerError,match='unsafe_resume'):s.resume(run['execution_id'])
    assert len(e['transport'].calls)==1


def test_same_business_approval_cannot_mint_second_allowance(publication):
    from verdantrock_leads.api.auth import ApiError
    p=publication;first=advance(p);service=p['p'];a=p['actors']['admin'];r=p['actors']['researcher']
    service.handoff(a,'bind-first',first['id'],first['revision'])
    second=service.draft(r,'second-draft',p['draft'])
    second=service.validate(r,'second-validate',second['id'],second['revision'])
    second=service.decide(a,'second-approve',second['id'],second['revision'],'approve','Separate configuration approval only')
    second=service.publish(a,'second-publish',second['id'],second['revision'])
    with pytest.raises(ApiError,match='approval_already_bound'):
        service.handoff(a,'bind-second',second['id'],second['revision'])
    assert len(p['e']['service'].authorizations())==2 and p['e']['service'].budget()['requests']==0


def test_changed_source_permission_stops_before_new_plan(publication):
    from verdantrock_leads.worker.contracts import WorkerError
    p=publication;s=p['p'];r=p['actors']['researcher'];a=p['actors']['admin']
    row=s.draft(r,'draft',p['draft']);row=s.validate(r,'validate',row['id'],row['revision'])
    p['e']['legacy'].rights.crm_storage='denied'
    with pytest.raises(WorkerError,match='source_rights'):
        s.decide(a,'approve',row['id'],row['revision'],'approve','Permission changed, must be rejected')
    assert len(p['e']['service'].plans())==1 and p['e']['service'].budget()['requests']==0


def test_published_queued_task_can_be_cancelled_without_provider_requests(publication):
    from verdantrock_leads.worker.runtime import Worker
    p=publication;row=advance(p);p['p'].handoff(p['actors']['admin'],'bind',row['id'],row['revision'])
    e=p['e'];e['now'][0]+=timedelta(seconds=2);s=e['service'];s.tick();run=s.history()[0]
    s.cancel(run['execution_id'])
    assert s.run(run['execution_id'])['status']=='cancelled' and not Worker(s).run_once()
    assert s.budget()['requests']==0 and e['transport'].calls==[]


def test_revoke_root_commit_can_be_reconciled_by_another_admin(publication,monkeypatch):
    from verdantrock_leads.management.contracts import EmployeeWrite,ApprovalDecision
    from verdantrock_leads.api.auth import Principal
    p=publication;row=advance(p);p['p'].handoff(p['actors']['admin'],'bind',row['id'],row['revision'])
    approval=p['approval'];body=ApprovalDecision(action='revoke',reason='Isolated revocation after root commit')
    original=p['m'].decision
    monkeypatch.setattr(p['m'],'decision',lambda *a,**k:(_ for _ in ()).throw(SystemExit()))
    with pytest.raises(SystemExit):p['p'].revoke_request(p['actors']['admin'],'revoke',approval['id'],approval['revision'],body)
    assert p['m'].get(approval['id'])['value']['status']=='approved_non_executable'
    monkeypatch.setattr(p['m'],'decision',original)
    employee=p['m'].bootstrap_employee(EmployeeWrite(issuer=p['app'].state.identity_adapter.issuer,subject='recovery-admin',
        display_name='ISOLATED recovery',role='admin',countries=['SG']))
    actor=Principal(employee_id=employee['id'],role='admin',countries=['SG'])
    recovered=p['p'].revoke_request(actor,'recover-revoke',approval['id'],approval['revision'],body)
    assert recovered['value']['status']=='revoked' and p['e']['service'].budget()['requests']==0
