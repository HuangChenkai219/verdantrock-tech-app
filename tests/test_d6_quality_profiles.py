"""DI-053 local samples only: no global inference, restricted content or writes."""
import hashlib
import pytest

from test_m1_application import stores
from test_m3_api import api, headers
from test_d5_quality import licensed
from test_d5_sources import seed


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    import requests
    def deny(*args, **kwargs):
        pytest.fail('quality profiles must not issue Provider requests')
    monkeypatch.setattr(requests.Session, 'send', deny)


def install_profiles(api):
    from verdantrock_leads.api.quality_profiles import install
    app = api['app']
    route = next(r for r in app.routes if getattr(r, 'path', '') == '/v1/experience/source-runs')
    guard = next(d.call for d in route.dependant.dependencies if d.name == 'principal')
    def require(permission):
        assert permission == 'tasks_read'
        return guard
    def ok(request, data):
        return dict(api_version='lead-http.v1', request_id=request.state.request_id, data=data)
    install(app, require=require, ok=ok)


def url(provider='sg_acra', country='SG'):
    return '/v1/experience/quality-profiles?country_code=' + country + '&provider=' + provider


def test_profile_counts_only_readable_local_projection_and_preserves_unknown_truth(api):
    install_profiles(api)
    response = api['client'].get(url(), headers=headers(api, 'researcher'))
    assert response.status_code == 200
    value = response.json()['data']
    assert value['sample_count'] == 1
    assert value['sample_scope']['country_code'] == 'SG'
    assert value['sample_scope']['population'] == 'authorized_retained_local_projection'
    assert value['method']['global_generalization'] is False
    assert value['coverage']['value'] is None and value['coverage']['population_total'] is None
    assert value['incrementality']['new_records'] is None
    assert value['completeness']['fields'] == [{'field_name': 'company_name', 'sample_count': 1, 'present_count': 1}]
    assert value['reliability']['success_rate'] is None
    assert value['cost']['estimated_cost_microusd'] is None
    assert value['cost']['blocked_reason'] == 'forbidden'
    assert value['reassess_time']['evaluated_at'] and value['reassess_time']['next_due_at'] is None
    assert 'truth_confidence_index' not in response.text and 'SYNTHETIC CONCRETE' not in response.text


def test_profile_honors_country_rbac_closed_provider_and_query_surface(api):
    install_profiles(api)
    c = api['client']
    assert c.get(url()).status_code == 401
    assert c.get(url(), headers=headers(api, 'readonly')).status_code == 403
    assert c.get(url(country='MY'), headers=headers(api)).status_code == 403
    assert c.get(url('other'), headers=headers(api)).status_code == 422
    assert c.get(url() + '&path=data/leads.sqlite3', headers=headers(api)).status_code == 422


def test_rights_revocation_does_not_expose_hidden_sample_count_or_fields(api):
    install_profiles(api)
    api['app'].state.leads.registry.config.rights.commercial_internal = 'denied'
    value = api['client'].get(url(), headers=headers(api)).json()['data']
    assert value['sample_count'] is None
    assert value['completeness']['fields'] == []
    assert value['rights']['blocked_reason'] == 'no_readable_authorized_sample'
    assert value['freshness']['latest_field_observed_at'] is None


def test_odbl_ceiling_and_missing_google_population_remain_unknown(api):
    install_profiles(api)
    for provider in ('osm', 'google_places'):
        response = api['client'].get(url(provider), headers=headers(api))
        value = response.json()['data']
        assert value['sample_count'] is None and value['completeness']['fields'] == []
        assert value['coverage']['value'] is None
        assert '103.76' not in response.text and 'node/123' not in response.text


def test_licensed_overture_sample_reports_local_method_and_no_contract_or_value(api):
    _, permission = licensed(api)
    install_profiles(api)
    response = api['client'].get(url('overture'), headers=headers(api))
    value = response.json()['data']
    assert value['sample_count'] == 1 and value['synthetic_sample_count'] == 1
    assert value['source_versions'] == ['2026-09-23.0']
    assert value['stored_measurements']['available_sample_count'] == 1
    assert value['freshness']['latest_field_observed_at']
    for secret in ('SECRET_', 'SYNTHETIC LICENSED COMPANY', 'truth_confidence', 'fixture-place'):
        assert secret not in response.text
    permission.map_api = 'denied'
    assert api['client'].get(url('overture'), headers=headers(api)).json()['data']['sample_count'] is None


def test_diagnostics_and_cost_keep_country_attribution_and_readonly_integrity(api):
    seed(api)
    install_profiles(api)
    paths = [api['settings'].database, api['settings'].osm_database, api['settings'].worker_database]
    before = [hashlib.sha256(p.read_bytes()).hexdigest() for p in paths]
    response = api['client'].get(url('google_places'), headers=headers(api))
    value = response.json()['data']
    assert value['diagnostics']['sample_run_count'] == 1
    assert value['cost']['sample_attempt_count'] == 1
    assert value['cost']['estimated_cost_microusd'] == 0
    assert value['cost']['official_quota_remaining'] is None
    assert value['reliability']['status'] == 'pending_external'
    assert 'DO_NOT_LEAK' not in response.text and 'SECRET_MESSAGE' not in response.text
    assert [hashlib.sha256(p.read_bytes()).hexdigest() for p in paths] == before
