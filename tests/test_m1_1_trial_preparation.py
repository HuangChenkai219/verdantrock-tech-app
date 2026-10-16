"""M1.1 admission is offline; all evidence fixtures are synthetic."""
import json
from pathlib import Path

import pytest

from verdantrock_leads.lead_collection import trial_preparation as trial


def payload(count=1):
    return {'version': 0.6, 'osm3s': {'timestamp_osm_base': '2026-10-15T00:00:00Z'},
        'elements': [dict(type='node', id=i + 1, version=2, lat=1.35, lon=103.76,
            tags={'man_made': 'works', 'product': 'concrete', 'name': 'SYNTHETIC ONLY'})
            for i in range(count)]}


def test_fixed_plan_pins_region_tags_caps_and_no_execution_permission():
    plan = trial.plan(Path.cwd())
    assert plan['bbox'] == list(trial.BBOX)
    assert plan['selectors'] == [x['selector'] for x in trial.MAPPINGS]
    assert plan['limits'] == dict(http_attempts=1, received_bytes=1048576, processed_elements=100,
        retries=0, pages=1, fallback_sources=0, estimated_usd=0)
    assert plan['authorization_id'] is None and plan['execution_id'] is None
    assert plan['source_version'] is None and not plan['execution_ready']
    assert plan['scope_hash'] == trial.plan(Path.cwd())['scope_hash']
    assert plan['legacy_output_audit']['contributor_metadata_requested']
    assert plan['legacy_output_audit']['unrestricted_tags_requested']


@pytest.mark.parametrize('location,key,value', [
    ('element','user','PRIVATE SENTINEL'), ('element','uid',123),
    ('element','changeset',999), ('tags','phone','PRIVATE SENTINEL'),
    ('tags','contact:email','PRIVATE SENTINEL'), ('tags','description','PRIVATE SENTINEL'),
    ('tags','operator','PRIVATE SENTINEL'), ('tags','addr:street','PRIVATE SENTINEL'),
])
def test_unapproved_fields_are_rejected_before_existing_adapter(location, key, value):
    data = payload()
    target = data['elements'][0] if location == 'element' else data['elements'][0]['tags']
    target[key] = value
    with pytest.raises(ValueError, match='projected_response_rejected') as error:
        trial.validate_projected_response(data)
    assert 'PRIVATE SENTINEL' not in str(error.value)


def test_projection_reuses_adapter_and_never_confirms_business():
    batch = trial.validate_projected_response(payload())
    assert batch.candidates[0].source_record_id == 'node/1'
    assert batch.candidates[0].basic_category == 'concrete_manufacturer'
    assert batch.candidates[0].phone is None and batch.candidates[0].email is None
    assert batch.source_version == '2026-10-15T00:00:00Z'
    assert batch.scope == 'osm_selected_tags_rectangle'


def test_hundred_cap_is_partial_not_coverage_and_checks_the_tail():
    batch = trial.validate_projected_response(payload(101))
    assert len(batch.candidates) == 100 and batch.returned == 101
    assert batch.truncated and not batch.exhaustive
    data = payload(101)
    data['elements'][-1]['tags']['email'] = 'PRIVATE SENTINEL'
    with pytest.raises(ValueError):
        trial.validate_projected_response(data)


@pytest.mark.parametrize('change', ['remark','outside','wrong_tag','wrong_type','oversize','no_version'])
def test_invalid_response_never_becomes_empty_success(change):
    data = payload()
    if change == 'remark': data['remark'] = 'PRIVATE SENTINEL'
    if change == 'outside': data['elements'][0]['lon'] = 0
    if change == 'wrong_tag': data['elements'][0]['tags'] = {'industrial': 'retail'}
    if change == 'wrong_type': data['elements'][0]['id'] = True
    if change == 'oversize': data['elements'][0]['tags']['name'] = 'a' * 1048577
    if change == 'no_version': data['osm3s'] = {}
    with pytest.raises(ValueError, match='projected_response_rejected'):
        trial.validate_projected_response(data)


def test_admission_cannot_be_bypassed_by_calling_execute_or_fake_flags(tmp_path):
    result = trial.execute(Path.cwd(), tmp_path)
    assert result['status'] == 'blocked_source_admission'
    assert result['actual_requests'] == 0
    assert 'current_endpoint_policy_unconfirmed' in result['blocked_reasons']
    assert 'server_projection_protocol_unverified' in result['blocked_reasons']
    assert not list(tmp_path.iterdir())


def test_prepare_is_draft_exclusive_not_authorization_and_verify_detects_tamper(tmp_path, monkeypatch):
    # Avoid using a production store for write-flow tests.
    monkeypatch.setattr(trial, 'preflight', lambda root: dict(offline_checks_passed=True,
        databases={}, existing_data={}, environment={}, actual_requests=0))
    monkeypatch.setattr(trial, 'protected_snapshot', lambda root: {'fixture': 'safe-hash'})
    made = trial.prepare(Path.cwd(), tmp_path)
    assert made['planning_only'] and not made['authorization_created']
    assert made['authorization_id'] is None and made['execution_id'] is None
    assert made['actual_requests'] == 0
    with pytest.raises(FileExistsError): trial.prepare(Path.cwd(), tmp_path)
    assert trial.verify(Path.cwd(), tmp_path)['history_unchanged']
    path = tmp_path / 'prepared.json'
    saved = json.loads(path.read_text(encoding='utf-8'))
    saved['plan']['limits']['http_attempts'] = 2
    path.write_text(json.dumps(saved), encoding='utf-8')
    assert not trial.verify(Path.cwd(), tmp_path)['plan_unchanged']
    assert trial.execute(Path.cwd(), tmp_path)['actual_requests'] == 0


def test_verify_has_no_side_effect_when_unprepared(tmp_path):
    assert trial.verify(Path.cwd(), tmp_path)['prepared'] is False
    assert not list(tmp_path.iterdir())


def test_powershell_console_does_not_fail_on_attribution(monkeypatch):
    import importlib.util
    import io
    import sys
    path = Path('scripts/m1_1_trial.py').resolve()
    spec = importlib.util.spec_from_file_location('m1_1_entry_fixture', path)
    entry = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(entry)
    monkeypatch.setattr(entry.trial, 'preflight', lambda root: {'attribution': '© OpenStreetMap contributors'})
    console = io.TextIOWrapper(io.BytesIO(), encoding='ascii')
    monkeypatch.setattr(sys, 'stdout', console)
    assert entry.main(['preflight']) == 0


def test_failed_offline_preflight_has_failure_exit_code(monkeypatch):
    import importlib.util
    spec = importlib.util.spec_from_file_location('m1_1_failed_entry_fixture', Path('scripts/m1_1_trial.py').resolve())
    entry = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(entry)
    monkeypatch.setattr(entry.trial, 'preflight', lambda root: {'offline_checks_passed': False})
    assert entry.main(['preflight']) == 2
