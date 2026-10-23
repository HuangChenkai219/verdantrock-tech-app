"""Country selection never widens a map destination grant."""
from test_m1_application import stores
from test_m3_api import api, headers


def test_multi_country_requires_explicit_authorized_country(api):
    for identity in api['identities']:identity.principal.countries=['SG','MY']
    c=api['client'];h=headers(api)
    assert c.get('/v1/map/places',headers=h).status_code==422
    r=c.get('/v1/map/places?country_code=SG',headers=h)
    assert r.status_code==200
    assert all(x['geometry'] is None and x['fields']=={} for x in r.json()['data']['items'])
    assert c.get('/v1/map/places?country_code=MY',headers=h).json()['data']['items']==[]
    assert c.get('/v1/map/places?country_code=US',headers=h).status_code==403
    assert c.get('/v1/map/places?country_code=sg',headers=h).status_code==422


def test_map_bbox_is_after_destination_projection_and_validated(api):
    c=api['client'];h=headers(api)
    # Stored OSM coordinates exist, but their display grant is absent.
    result=c.get('/v1/map/places?country_code=SG&bbox=103,1,105,2',headers=h)
    assert result.status_code==200 and result.json()['data']['items']==[]
    for bounds in ['NaN,1,105,2','180,1,181,2','105,1,103,2','1,2,3','1,91,2,92']:
        assert c.get('/v1/map/places?country_code=SG&bbox='+bounds,headers=h).status_code==422
    assert c.get('/v1/map/places?country_code=US&bbox=103,1,105,2',headers=h).status_code==403
