"""M1.3 exercises existing M3 endpoints using synthetic isolated data only."""
from test_m1_application import stores, permission
from test_m3_api import api, headers
from test_m1_3_overture import seed,grant


def test_map_api_existing_schema_displays_only_reviewed_source_fields(api):
    seed(api['stores']); api['app'].state.leads.overture.permission=grant()
    c=api['client']; h=headers(api)
    response=c.get('/v1/map/places?provider=overture',headers=h)
    assert response.status_code==200
    row=response.json()['data']['items'][0]
    assert row['geometry']['coordinates']==[103.76,1.35] and row['map_display']=='permitted'
    assert row['address']=='SYNTHETIC PLACE ADDRESS' and row['address_type']=='unknown'
    assert row['coordinate_accuracy']=='unknown' and row['entity_id'] is None
    assert 'phone' in row['blocked_fields'] and 'geometry' in row['allowed_fields']
    assert row['synthetic'] is True and row['confirmations']['factory']=='unknown'
    ev=c.get('/v1/leads/'+row['id']+'/evidence',headers=h).json()['data']
    assert ev['field_evidence']['geometry']['accuracy']=='unknown'
    assert 'grant' not in ev and 'CDLA' in ev['attribution']


def test_map_rights_and_search_display_are_independent_and_google_never_enabled(api):
    seed(api['stores']); app=api['app']; c=api['client']; h=headers(api)
    app.state.leads.overture.permission=grant(map_display='denied',geometry='denied')
    row=c.get('/v1/map/places?provider=overture',headers=h).json()['data']['items'][0]
    assert row['fields']['company_name'] and row['geometry'] is None and row['map_display']=='blocked'
    app.state.leads.overture.permission=grant(map_api='denied')
    row=c.get('/v1/map/places?provider=overture',headers=h).json()['data']['items'][0]
    assert row['fields']=={} and row['geometry'] is None and row['source_record_id'] is None
    assert c.get('/v1/map/places?provider=google_places',headers=h).status_code==422
    assert c.get('/v1/map/places?provider=overture&text=SYNTHETIC',headers=h).status_code==403


def test_http_suggestions_and_linked_map_use_same_m1_review_journal(api):
    seed(api['stores']); app=api['app']; c=api['client'];h=headers(api)
    service=app.state.leads; service.overture.permission=grant()
    registry=c.get('/v1/leads',headers=h).json()['data']['items'][0]
    suggestions=c.get('/v1/leads/'+registry['id']+'/suggestions?provider=overture',headers=h)
    assert suggestions.status_code==200
    suggestion=suggestions.json()['data']['items'][0]
    assert not suggestion['automatic_merge']
    relation=service.propose_relationship(registry['candidate_id'],suggestion['place_id'],
        permission().model_copy(update={'place_provider':'overture'}))
    r=c.post('/v1/reviews/relationships/'+relation['relationship_id'],
        headers=headers(api,key='m13-defer',revision='0'),json=dict(action='defer',reason='Need independent evidence'))
    assert r.status_code==200 and r.json()['data']['status']=='deferred'
    row=c.get('/v1/leads/'+registry['id']+'/places',headers=h).json()['data']['items'][0]
    assert row['relationship_status']=='deferred' and row['geometry']
    assert row['address_type']=='unknown' and row['confirmations']['production']=='unknown'
    assert c.post('/v1/reviews/relationships/'+relation['relationship_id'],
        headers=headers(api,key='m13-undo',revision=r.json()['data']['revision']),
        json=dict(action='undo',reason='Undo fixture deferral')).status_code==200


def test_server_configuration_can_supply_permission_without_new_public_endpoint(api):
    from verdantrock_leads.api import create_app
    seed(api['stores'])
    settings=api['settings'].model_copy(update={'overture_map_permission':grant()})
    app=create_app(settings,identities=api['identities'])
    from fastapi.testclient import TestClient
    c=TestClient(app)
    assert c.get('/v1/map/places?provider=overture',headers=headers(api)).json()['data']['items'][0]['geometry']
    assert all('permission' not in name for name in app.openapi()['paths'])
