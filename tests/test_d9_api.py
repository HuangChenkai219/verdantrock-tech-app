from test_m1_application import stores
from test_m3_api import api,headers


def test_fixed_reads_scope_auth_and_fail_closed(api):
    c=api['client']
    response=c.get('/v1/experience/retained-sources?country_code=SG',headers=headers(api))
    assert response.status_code==200,response.text
    data=response.json()['data'];assert data['network_requests']==0 and data['business_admission'] is False
    assert all(r['allowed_fields']==[] for r in data['providers'])
    assert all(r['can_execute'] is False for r in data['readiness']['routes'])
    assert c.get('/v1/experience/retained-sources?country_code=US',headers=headers(api)).status_code==403
    assert c.get('/v1/experience/retained-sources?country_code=SG').status_code==401
    from verdantrock_leads.lead_collection.contracts import stable_id
    identity=stable_id('registry_candidate',api['stores']['candidate_id'])
    r=c.get('/v1/experience/cross-source/'+identity,headers=headers(api))
    assert r.status_code==200,r.text
    assert r.json()['data']['status']=='not_confirmed' and r.json()['data']['suggestions']==[]
