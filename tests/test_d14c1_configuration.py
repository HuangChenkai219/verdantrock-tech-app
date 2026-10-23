"""Configuration receipt recovery reuses the existing managed command ledger."""
from test_m3_1_management import managed,api,stores,headers
from uuid import uuid4,UUID

def test_configuration_receipt_is_actor_scoped_admin_only_and_read_only(managed):
    c=managed['client'];key=str(uuid4());url='/v1/configurations/operations/'+key
    assert c.get(url,headers=headers(managed)).json()['data']['state']=='not_found'
    body=dict(kind='country',value=dict(code='SG',name='Singapore'))
    result=c.post('/v1/configurations',json=body,headers=headers(managed,key=key))
    assert result.status_code==201
    row=result.json()['data'];UUID(row['id'])
    receipt=c.get(url,headers=headers(managed)).json()['data']
    assert receipt['operation_id']==key and receipt['receipt']==row
    assert c.get(url,headers=headers(managed,'researcher')).status_code==403
    assert c.get(url).status_code==401
    assert c.post('/v1/configurations',json=body,headers=headers(managed,key=key)).json()['data']==row
    assert len(c.get('/v1/configurations',headers=headers(managed)).json()['data']['items'])==1

def test_configuration_receipt_cannot_expose_non_configuration_commands(managed):
    c=managed['client'];key=str(uuid4())
    b=dict(mode='review',query=dict(country_code='SG',provider='sg_acra',limit=100))
    assert c.post('/v1/exports',json=b,headers=headers(managed,key=key)).status_code==202
    assert c.get('/v1/configurations/operations/'+key,headers=headers(managed)).status_code==403

def test_batch_receipt_contains_only_persisted_server_identifiers(managed):
    c=managed['client'];key=str(uuid4())
    bodies=[dict(kind='industry',value=dict(key=k,name=k,priority=1)) for k in ['one','two']]
    r=c.post('/v1/configurations/batch',json=dict(items=bodies),headers=headers(managed,key=key))
    assert r.status_code==201
    receipt=c.get('/v1/configurations/operations/'+key,headers=headers(managed)).json()['data']['receipt']
    assert len(receipt['items'])==2
    for row in receipt['items']:
        UUID(row['id']);assert row['effective'] is False
