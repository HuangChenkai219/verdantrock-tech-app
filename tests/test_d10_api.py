from test_m1_application import stores
from test_m3_api import api,headers


def test_trial_read_is_scoped_authenticated_and_never_executes(api):
    c=api['client'];route='/v1/experience/osm-trial'
    response=c.get(route,headers=headers(api));assert response.status_code==200,response.text
    value=response.json()['data'];assert value['status']=='READY_PENDING_EXTERNAL_APPROVAL'
    assert value['ingested_count'] is None and not value['current_execution_enabled']
    assert value['maximum_requests']==1 and value['maximum_records']==20 and value['maximum_response_bytes']==1048576
    assert c.get(route).status_code==401
    assert c.get(route,headers=headers(api,'readonly')).status_code==403
    assert c.get(route+'?url=https://example.invalid',headers=headers(api)).status_code==422
