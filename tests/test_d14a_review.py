"""D1.4-A public capabilities and receipt queries reuse isolated M3 fixtures."""
from test_m3_api import api, stores, headers


def test_capabilities_follow_backend_rbac_and_latest_reversible_dimension(api):
    c=api['client'];candidate=api['stores']['candidate_id']
    base='/v1/reviews/registrations/'+candidate
    cap=c.get(base+'/capabilities',headers=headers(api,'researcher'))
    assert cap.status_code==200
    assert cap.json()['data']['dimensions']==['industry','production','factory']
    assert cap.json()['data']['undo_dimension'] is None
    denied=c.get(base+'/capabilities',headers=headers(api,'readonly')).json()['data']
    assert denied['dimensions']==[] and denied['blocked_reason']=='forbidden'
    body=dict(action='defer',dimension='industry',reason='Isolated D14A audit exercise')
    saved=c.post(base,json=body,headers=headers(api,'researcher','d14a-review','0'))
    assert saved.status_code==200
    data=c.get(base+'/capabilities',headers=headers(api,'researcher')).json()['data']
    assert data['revision']==saved.json()['data']['revision'] and data['undo_dimension']=='industry'
    undone=c.post(base,json={**body,'action':'undo'},headers=headers(api,'researcher','d14a-undo',data['revision']))
    assert undone.status_code==200
    assert c.get(base+'/capabilities',headers=headers(api,'researcher')).json()['data']['undo_dimension'] is None


def test_receipt_lookup_never_reexecutes_or_discloses_another_actors_operation(api):
    c=api['client'];base='/v1/reviews/registrations/'+api['stores']['candidate_id']
    key='d14a-result-query';url=base+'/operations/'+key
    assert c.get(url,headers=headers(api,'researcher')).json()['data']['state']=='not_found'
    body=dict(action='defer',dimension='industry',reason='Isolated persisted receipt exercise')
    saved=c.post(base,json=body,headers=headers(api,'researcher',key,'0')).json()['data']
    result=c.get(url,headers=headers(api,'researcher'))
    assert result.status_code==200 and result.json()['data']['state']=='persisted'
    assert result.json()['data']['receipt']['action_id']==saved['action_id']
    assert c.get(url,headers=headers(api,'admin')).status_code==403
    assert c.get(url,headers=headers(api,'readonly')).status_code==403
    assert c.get(url).status_code==401
    assert c.post(base,json=body,headers=headers(api,'researcher',key,'0')).json()['data']['replayed'] is True
    history=c.get(base+'/history',headers=headers(api)).json()['data']['items']
    assert len(history)==1
    assert c.post(base,json=body,headers=headers(api,'researcher','d14a-conflict','0')).status_code==409
