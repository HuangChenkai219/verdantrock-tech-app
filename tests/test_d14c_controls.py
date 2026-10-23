"""Desktop receipt reads must not become a cross-actor command oracle."""
from test_m3_2_publication import publication
from test_m2_1_provider import environment
from test_m3_api import headers
from test_m3_1_management import data
from uuid import uuid4


def test_control_schema_and_actor_scoped_worker_receipt(publication):
    p=publication;c=p['client'];key=str(uuid4())
    assert 'plan' in data(c.get('/v1/control-schema',headers=headers(p)))
    spec=p['e']['spec'].model_dump(mode='json',exclude={'source_database','osm_database'});spec['handler']='offline_fixture';spec['provider']='fixture';spec['scope']['providers']=['fixture'];spec['acra_selection']=None
    row=data(c.post('/v1/worker/plans',json=spec,headers=headers(p,key=key)),201)
    receipt=data(c.get('/v1/worker/operations/'+key,headers=headers(p)))
    assert receipt['state']=='persisted' and receipt['receipt']['plan_id']==row['plan_id']
    assert data(c.get('/v1/worker/operations/'+key,headers=headers(p,'researcher')))['state']=='not_found'


def test_publication_list_and_receipt_rehydrate_committed_intent(publication):
    p=publication;c=p['client'];key=str(uuid4())
    row=data(c.post('/v1/publications',json=p['draft'].model_dump(mode='json'),headers=headers(p,'researcher',key=key)),201)
    listed=data(c.get('/v1/publications',headers=headers(p,'researcher')))
    assert listed['items'][0]['id']==row['id']
    result=data(c.get('/v1/control-operations/'+key,headers=headers(p,'researcher')))
    assert result['receipt']['id']==row['id'] and result['receipt']['value']['status']=='draft'
    assert data(c.get('/v1/control-operations/'+key,headers=headers(p)))['state']=='not_found'
    assert c.get('/v1/control-operations/'+key,headers=headers(p,'readonly')).status_code==403


def test_approval_decision_receipt_visible_to_deciding_admin(publication):
    p=publication;c=p['client'];key=str(uuid4());row=p['approval']
    changed=data(c.post('/v1/authorization-requests/'+row['id']+'/decision',
        json=dict(action='revoke',reason='Isolated controlled revocation'),headers=headers(p,key=key,revision=row['revision'])))
    receipt=data(c.get('/v1/control-operations/'+key,headers=headers(p)))
    assert receipt['receipt']['id']==changed['id'] and receipt['receipt']['value']['status']=='revoked'


def test_root_first_revoke_interruption_can_be_observed_and_explicitly_finished(publication,monkeypatch):
    from test_m3_2_publication import advance
    from verdantrock_leads.management.contracts import ApprovalDecision
    p=publication;published=advance(p);p['p'].handoff(p['actors']['admin'],'bind',published['id'],published['revision'])
    row=p['m'].get(p['approval']['id']);key=str(uuid4());original=p['m'].decision
    def interrupt(*args,**kwargs):raise RuntimeError('isolated metadata interruption')
    monkeypatch.setattr(p['m'],'decision',interrupt)
    import pytest
    with pytest.raises(RuntimeError):p['p'].revoke_request(p['actors']['admin'],key,row['id'],row['revision'],ApprovalDecision(action='revoke',reason='Isolated canonical revocation'))
    response=data(p['client'].get('/v1/control-operations/'+key+'?revocation_request_id='+row['id'],headers=headers(p)))
    assert response['state']=='authority_persisted' and response['receipt']['execution_gate']['state']=='revoked_needs_metadata_confirmation'
    assert response['receipt']['value']['status']=='approved_non_executable'
    monkeypatch.setattr(p['m'],'decision',original)
    repaired=p['p'].revoke_request(p['actors']['admin'],str(uuid4()),row['id'],row['revision'],ApprovalDecision(action='revoke',reason='Explicit canonical receipt confirmation'))
    assert repaired['value']['status']=='revoked'


def test_desktop_offline_wire_completes_existing_protocol(publication):
    import sys
    from pathlib import Path
    sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
    from d14c_environment import offline_wire
    from test_m3_2_publication import advance
    from verdantrock_leads.worker.runtime import Worker
    p=publication;p['e']['transport'].replace(offline_wire());row=advance(p)
    p['p'].handoff(p['actors']['admin'],'bind',row['id'],row['revision']);s=p['e']['service']
    s.trigger(row['value']['worker_plan_id'],'desktop-offline');Worker(s).run_once();run=s.history()[0]
    assert run['status']=='completed' and run['receipt']['actual_requests']==5, (run['status'],run['error_code'])


def test_country_limited_admin_cannot_discover_or_revoke_foreign_scope(publication):
    import secrets
    from verdantrock_leads.management.identity import VerifiedIdentity
    from verdantrock_leads.management.contracts import EmployeeWrite
    from test_m3_2_publication import advance
    p=publication;row=advance(p);p['p'].handoff(p['actors']['admin'],'bind',row['id'],row['revision'])
    adapter=p['app'].state.identity_adapter
    employee=p['m'].bootstrap_employee(EmployeeWrite(issuer=adapter.issuer,subject='limited-admin',display_name='ISOLATED MY ADMIN',role='admin',countries=['MY']))
    code=secrets.token_urlsafe(40);adapter.register(code,VerifiedIdentity(adapter.issuer,'limited-admin'))
    token=p['m'].login(p['m'].challenge()['state'],code,adapter)['access_token'];h={'Authorization':'Bearer '+token}
    assert data(p['client'].get('/v1/authorization-requests',headers=h))['items']==[]
    assert data(p['client'].get('/v1/publications',headers=h))['items']==[]
    approval=p['approval'];denied=p['client'].post('/v1/authorization-requests/'+approval['id']+'/decision',json=dict(action='revoke',reason='Must deny foreign country before root mutation'),headers={**h,'Idempotency-Key':str(uuid4()),'If-Match':'"'+approval['revision']+'"'})
    assert denied.status_code==403
    import pytest
    from verdantrock_leads.api.auth import ApiError
    from verdantrock_leads.management.contracts import ApprovalDecision
    with pytest.raises(ApiError,match='scope_forbidden'):
        p['p'].revoke_request(p['m'].authenticate(token),str(uuid4()),approval['id'],approval['revision'],ApprovalDecision(action='revoke',reason='Foreign service actor must fail before root'))
    linked=p['p'].read(p['actors']['admin'],row['id']);assert linked['execution_gate']['state']=='bound'
    # The unvalidated draft directory must respect the same country boundary.
    p['p'].draft(p['actors']['researcher'],'another-draft',p['draft'])
    assert data(p['client'].get('/v1/publications',headers=h))['items']==[]
