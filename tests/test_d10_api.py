from test_m1_application import stores
from test_m3_api import api,headers


def test_trial_read_is_scoped_authenticated_and_never_executes(api):
    c=api['client'];route='/v1/experience/osm-trial'
    response=c.get(route,headers=headers(api));assert response.status_code==200,response.text
    value=response.json()['data'];assert value['status']=='ATTEMPT_CONSUMED_TIMEOUT'
    assert value['ingested_count']==0 and not value['current_execution_enabled']
    assert value['authorization_consumed'] and value['new_authorization_required']
    assert value['maximum_requests']==1 and value['maximum_records']==20 and value['maximum_response_bytes']==1048576
    assert c.get(route).status_code==401
    assert c.get(route,headers=headers(api,'readonly')).status_code==403
    assert c.get(route+'?url=https://example.invalid',headers=headers(api)).status_code==422


def test_missing_historical_evidence_is_unavailable_not_a_new_ready_proposal(api,monkeypatch,tmp_path):
    import verdantrock_leads.lead_collection.trial_status as receipt
    monkeypatch.setattr(receipt,'EVIDENCE',tmp_path)
    response=api['client'].get('/v1/experience/osm-trial',headers=headers(api))
    assert response.status_code==503
    assert response.json()['error']['code']=='trial_evidence_unavailable'
