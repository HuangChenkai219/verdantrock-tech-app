"""The desktop reads original isolated data and cannot release pending usage."""
from uuid import uuid4

import pytest

from test_d26_4_fence import env
from test_m3_api import api, headers, spec, stores
from verdantrock_leads.api.auth import ApiError, Principal
from verdantrock_leads.api.desktop_governance_routes import _budget, _run_evidence
from verdantrock_leads.multi_source.types import ProviderError
from verdantrock_leads.worker.runtime import Worker


def actor(country):
    return Principal(employee_id=str(uuid4()), role='admin', countries=[country])


def test_original_unknown_run_and_budget_are_scoped_and_read_only(env):
    _, worker, fence, transport, plan, _ = env
    transport.outcome = 'timeout'
    run_id = worker.trigger(plan, 'desktop-original')['execution_id']
    assert Worker(worker).run_once()
    result = _run_evidence(worker, run_id, actor('SG'))
    original = fence.receipt(run_id)
    usage_id = original['request']['usage_id']
    assert result['items'][0]['state'] == 'UNKNOWN'
    assert result['items'][0]['usage_id'] == result['reference']['usage_id'] == usage_id
    assert result['reference']['publication_id'] and 'employee_id' not in result['reference']
    budget = _budget(worker, 'usage', str(usage_id), actor('SG'))
    assert budget['run_id'] == run_id and budget['unknown'] == budget['reserved'] == 1
    assert budget['request']['operation_id'] == original['request']['operation_id']
    assert {r['state'] for r in budget['events']} == {'RESERVED', 'SEND_INTENT', 'HANDED_OFF', 'UNKNOWN'}
    assert 'binding' not in budget and 'reservation_limits' not in budget
    assert fence.receipt(run_id) == original and transport.count == 1
    with pytest.raises(ApiError, match='scope_forbidden'):
        _run_evidence(worker, run_id, actor('MY'))
    with pytest.raises(ProviderError, match='usage_not_found'):
        _budget(worker, 'operation', original['request']['operation_id'], actor('MY'))
    with pytest.raises(ApiError, match='scope_forbidden'):
        _budget(worker, 'region', 'SG:west', actor('MY'))
    assert _budget(worker, 'company', 'company', actor('SG'))['requests_remaining']['total'] is None
    assert _budget(worker, 'country', 'SG', actor('SG'))['requests_remaining']['total'] == 49


def test_owner_catalog_read_does_not_create_a_grant_or_fake_active(env):
    manager, worker, _, _, plan, grant = env
    records = manager.call('standing_catalog')
    assert records['items'][0]['snapshot'] == grant
    assert records['executable'] is False and records['real_network_enabled'] is False
    assert set(records['items'][0]['actions']) == {'standing_pause', 'standing_revoke', 'standing_renew'}
    manager.change('revoke', grant, reason='revoke before next dispatch')
    assert manager.call('standing_catalog')['items'][0]['actions'] == []
    assert manager.call('standing_catalog')['items'][0]['current_status'] == 'Revoked'
    assert manager.call('standing_history', kind='grant', id=grant['id'])['items'][1] == grant
    with pytest.raises(ApiError):
        manager.call('standing_catalog', after_id='bad-key')
    manager.token = None
    with pytest.raises(ApiError):
        manager.call('standing_catalog')


def test_disabled_source_register_is_inert():
    import json
    from pathlib import Path
    candidates = json.loads(Path('config/source_admission.disabled.json').read_text(encoding='utf-8'))
    assert candidates['schema'] == 'source-admission-candidates.v1'
    assert candidates['runtime_enabled'] is False
    assert {row['country'] for row in candidates['candidates']} == {'SG', 'MY', 'ID', 'VN', 'TH', 'CN'}
    assert all(row['enabled'] is False and row['max_requests'] == row['max_cost_microusd'] == 0
               and set(row) == {'id', 'country', 'region', 'provider', 'product', 'enabled', 'max_requests', 'max_cost_microusd'}
               for row in candidates['candidates'])
    assert len({r['id'] for r in candidates['candidates']}) == len(candidates['candidates'])


def test_desktop_http_routes_require_budget_or_administration_and_validate_scope(api):
    client = api['client']
    owner_path = '/v1/owner/desktop-status'
    budget_path = '/v1/worker/desktop-budget'
    assert client.get(owner_path).status_code == 401
    assert client.get(owner_path, headers=headers(api, 'researcher')).status_code == 403
    assert client.get(owner_path, headers=headers(api)).json()['data'] == {
        'schema': 'owner-desktop-status.v1', 'enrolled': None, 'native_host_configured': False}
    assert client.get(budget_path, params={'dimension': 'company'}, headers=headers(api, 'researcher')).status_code == 403
    assert client.get(budget_path, params={'dimension': 'bogus'}, headers=headers(api)).status_code == 422
    assert client.get(budget_path, params={'dimension': 'region', 'key': 'MY:west'}, headers=headers(api)).status_code == 403
    result = client.get(budget_path, params={'dimension': 'company'}, headers=headers(api)).json()['data']
    assert result['schema'] == 'worker-budget-legacy-desktop.v1' and result['items'] == []
    path = '/v1/worker/runs/' + str(uuid4()) + '/execution-evidence'
    assert client.get(path, headers=headers(api, 'researcher')).status_code == 403
    assert client.get(path, headers=headers(api)).status_code == 404
