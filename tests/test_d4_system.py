"""Current-user receipts: real persistence, authority, replay and renewed sessions."""
import secrets
from uuid import uuid4

from test_m3_1_management import managed, api, stores, spec, headers, data


def test_profile_receipt_is_owned_atomic_and_legacy_response_unchanged(managed):
    c=managed['client']; actor=managed['employees']['researcher']; key=str(uuid4())
    body=dict(display_name='D4 persisted',locale='en',theme='dark',timezone='Asia/Singapore')
    h=headers(managed,'researcher',key=key,revision=actor['revision'])
    first=data(c.put('/v1/me/profile',json=body,headers={**h,'X-Desktop-Receipt':'system.v1'}))
    assert first['status']=='committed' and first['operation_id']==key
    assert first['actor']==actor['id'] and first['action']=='profile_update' and first['target']==actor['id']
    assert first['result']['value']['display_name']=='D4 persisted'
    assert data(c.get('/v1/me/operations/'+key,headers=headers(managed,'researcher')))==first
    assert c.get('/v1/me/operations/'+key,headers=headers(managed,'sales')).status_code==404
    assert c.get('/v1/me/operations/'+key).status_code==401
    replay=data(c.put('/v1/me/profile',json=body,headers=h))
    assert replay==first['result']
    assert c.put('/v1/me/profile',json=body,headers=headers(managed,'researcher',key=str(uuid4()),revision=actor['revision'])).status_code==409
    assert c.put('/v1/me/profile',json={**body,'role':'admin'},headers=h).status_code==422
    audit=managed['management'].audit(target=actor['id'])['items']
    assert sum(row['action']=='profile_update' and row['result']=='success' for row in audit)==1


def test_notification_receipt_cannot_read_other_employee_or_domain(managed):
    c=managed['client']; actor=managed['employees']['researcher']; key=str(uuid4())
    note=managed['management'].notify(actor['id'],'budget_warning',str(uuid4()))
    h=headers(managed,'researcher',key=key,revision=note['revision'])
    receipt=data(c.post('/v1/notifications/'+note['id']+'/read',json={},headers={**h,'X-Desktop-Receipt':'system.v1'}))
    assert receipt['action']=='notification_read' and receipt['target']==note['id']
    assert receipt['result']['value']['read'] is True
    assert c.post('/v1/notifications/'+note['id']+'/read',json={},headers=headers(managed,'sales',key=str(uuid4()),revision=note['revision'])).status_code==404
    assert c.get('/v1/audit',headers=headers(managed,'researcher')).status_code==403
    assert c.get('/v1/me/operations/'+str(uuid4()),headers=headers(managed,'researcher')).status_code==404


def test_logout_lost_response_requires_new_legitimate_session(managed):
    from verdantrock_leads.management.identity import VerifiedIdentity
    c=managed['client']; service=managed['management']; key=str(uuid4())
    actor=managed['employees']['researcher']; old=headers(managed,'researcher')
    receipt=data(c.post('/v1/auth/logout',json={},headers={**headers(managed,'researcher',key=key,revision=actor['revision']),'X-Desktop-Receipt':'system.v1'}))
    assert receipt['action']=='logout' and receipt['result']['revoked'] is True
    assert c.get('/v1/me/operations/'+key,headers=old).status_code==401
    challenge=data(c.post('/v1/auth/login',json={})); code=secrets.token_urlsafe(32)
    managed['adapter'].register(code,VerifiedIdentity(issuer=managed['adapter'].issuer,subject='researcher'))
    token=data(c.post('/v1/auth/callback',json=dict(state=challenge['state'],code=code)))['access_token']
    assert data(c.get('/v1/me/operations/'+key,headers={'Authorization':'Bearer '+token}))==receipt
    assert c.get('/v1/me',headers=old).status_code==401
    assert service.get(actor['id'])['value']['role']=='researcher'
