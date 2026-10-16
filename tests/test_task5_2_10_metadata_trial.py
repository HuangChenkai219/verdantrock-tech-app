"""One-shot diagnostic authorization with real file guards, synthetic HTTP only."""
import json

import pytest
import requests

from test_task5_2_acra_adapter import metadata
from test_task5_2_4_filtered_transport import Response, Transport


def module():
    from verdantrock_leads.b2b_sources.acra import metadata_diagnostic
    return metadata_diagnostic


def grant():
    return module().new_authorization(reference='Synthetic explicit one-request approval for offline tests')


def b_metadata():
    payload = metadata()
    payload['data']['datasetId'] = 'd_3a3807c023c61ddfba947dc069eb53f2'
    payload['data']['name'] = "ACRA Information on Corporate Entities ('B')"
    return payload


def execute(tmp_path, authorization, transport, **changes):
    return module().execute_metadata_diagnostic(authorization, tmp_path, session=transport,
        synthetic=True, explicitly_authorized_environment=True,
        environ=changes.pop('environ', {}), **changes)


def test_historical_authorization_kind_and_bigger_request_limits_rejected(tmp_path):
    from test_task5_2_9_versions import authorization
    with pytest.raises(ValueError, match='metadata_authorization_scope'):
        module().validate_authorization(authorization())
    newer = grant().model_dump(mode='json')
    newer['maximum_requests'] = 2
    with pytest.raises(ValueError, match='metadata_authorization_scope'):
        module().validate_authorization(newer)


def test_new_authorizations_have_independent_ids_and_fixed_b_metadata_scope():
    first, second = grant(), grant()
    assert first.authorization_id != second.authorization_id
    assert first.execution_id != second.execution_id
    assert first.request_id != second.request_id
    assert first.operation_id != second.operation_id
    assert first.dataset_id == 'd_3a3807c023c61ddfba947dc069eb53f2'
    assert first.maximum_requests == 1
    assert module().metadata_plan()['operation'] == 'metadata'


def test_sandbox_denial_stops_before_claim_and_consuming_any_http(tmp_path):
    result = execute(tmp_path, grant(), Transport(), environ={'CODEX_SANDBOX_NETWORK_DISABLED': '1'})
    assert result['status'] == 'blocked_environment'
    assert result['actual_requests'] == 0 and result['http_status'] is None
    assert result['metadata_connectivity_passed'] is False
    assert not (tmp_path / 'claimed.json').exists()
    assert not (tmp_path / 'call.json').exists()


def test_environment_permission_not_assumed_when_flag_is_absent(tmp_path):
    result = module().execute_metadata_diagnostic(grant(), tmp_path, session=Transport(),
        synthetic=True, environ={}, explicitly_authorized_environment=False)
    assert result['status'] == 'environment_permission_unconfirmed'
    assert result['actual_requests'] == 0


def test_valid_metadata_records_only_nine_safe_columns_and_no_business_data(tmp_path):
    payload = b_metadata()
    payload['data']['unrelated'] = 'SYNTHETIC_SECRET'
    result = execute(tmp_path, grant(), Transport(Response(200, json.dumps(payload).encode())))
    assert result['status'] == 'metadata_validated'
    assert result['metadata_connectivity_passed'] is True
    assert result['evidence']['source_version'] == '2026-09-16T00:00:00+00:00'
    assert result['evidence']['necessary_field_count'] == 9
    assert result['actual_requests'] == 1 and result['http_status'] == 200
    files = ''.join(p.read_text() for p in tmp_path.glob('*.json'))
    assert 'SYNTHETIC_SECRET' not in files
    assert 'SYNTHETIC_CONCRETE' not in files
    assert json.loads((tmp_path / 'call.json').read_text())['operation'] == 'metadata'


def test_new_id_cannot_bypass_single_trial_guard_after_one_metadata(tmp_path):
    payload = json.dumps(b_metadata()).encode()
    first = execute(tmp_path, grant(), Transport(Response(200, payload)))
    assert first['actual_requests'] == 1
    before = {p.name: p.read_bytes() for p in tmp_path.glob('*.json')}
    with pytest.raises(ValueError, match='metadata_trial_already_claimed'):
        execute(tmp_path, grant(), Transport(Response(200, payload)))
    assert before == {p.name: p.read_bytes() for p in tmp_path.glob('*.json')}


def test_typed_failure_has_one_durable_call_and_no_second_request(tmp_path):
    class Failure:
        def request(self, *a, **k):
            raise requests.exceptions.ProxyError('SYNTHETIC_PRIVATE_PROXY')
    result = execute(tmp_path, grant(), Failure())
    assert result['actual_requests'] == 1 and result['http_status'] is None
    assert result['diagnostic']['category'] == 'proxy_connection_failure'
    assert result['metadata_connectivity_passed'] is False
    assert result['returned_enterprises'] is None
    files = ''.join(p.read_text() for p in tmp_path.glob('*.json'))
    assert 'SYNTHETIC_PRIVATE_PROXY' not in files


def test_http_error_is_not_falsely_reported_as_dns_or_network_failure(tmp_path):
    result = execute(tmp_path, grant(), Transport(Response(403, b'{"code":403,"errorMsg":"Access denied"}')))
    assert result['http_status'] == 403 and result['error_code'] == 'api_http_error'
    assert result['diagnostic']['category'] == 'access_denied'
    assert result['actual_requests'] == 1


def test_other_dataset_or_incomplete_mapping_does_not_pass_metadata_acceptance(tmp_path):
    payload = b_metadata()
    payload['data']['datasetId'] = 'd_c0650f23e94c42e7a20921f4c5b75c24'
    result = execute(tmp_path, grant(), Transport(Response(200, json.dumps(payload).encode())))
    assert result['http_status'] == 200 and result['actual_requests'] == 1
    assert result['metadata_connectivity_passed'] is False
    assert result['error_code'] == 'metadata_schema'


def test_unknown_metadata_types_stay_unknown_without_guessing(tmp_path):
    payload = b_metadata()
    payload['data']['columnMetadata']['metaMapping']['uen']['dataType'] = {'secret': 'SYNTHETIC_PRIVATE'}
    result = execute(tmp_path, grant(), Transport(Response(200, json.dumps(payload).encode())))
    assert result['evidence']['fields']['uen']['data_type'] is None
    assert 'SYNTHETIC_PRIVATE' not in json.dumps(result)


def test_successful_http_with_api_failure_envelope_is_not_valid_metadata(tmp_path):
    payload = b_metadata()
    payload['code'] = 500
    result = execute(tmp_path, grant(), Transport(Response(200, json.dumps(payload).encode())))
    assert result['metadata_connectivity_passed'] is False
    assert result['error_code'] == 'metadata_schema'


def test_missing_one_of_nine_mapping_fields_fails_without_second_request(tmp_path):
    payload = b_metadata()
    del payload['data']['columnMetadata']['map']['secondary_ssic_description']
    del payload['data']['columnMetadata']['metaMapping']['secondary_ssic_description']
    result = execute(tmp_path, grant(), Transport(Response(200, json.dumps(payload).encode())))
    assert result['metadata_connectivity_passed'] is False
    assert result['actual_requests'] == 1
    assert result['evidence'] is None


def test_cli_offline_preflight_does_not_create_a_claim(tmp_path, monkeypatch, capsys):
    import importlib.util
    from pathlib import Path
    spec = importlib.util.spec_from_file_location('networktrial', Path('scripts/task5_2_10_network_trial.py'))
    value = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(value)
    monkeypatch.setattr(value, 'ROOT', tmp_path)
    monkeypatch.setenv('CODEX_SANDBOX_NETWORK_DISABLED', '1')
    assert value.main(['preflight']) == 0
    result = json.loads(capsys.readouterr().out)
    assert result['environment']['network_permission'] == 'prohibited'
    assert result['network_requests'] == 0 and not (tmp_path / 'claimed.json').exists()


def test_cli_blocked_execution_preserves_unused_prepared_ids(tmp_path, monkeypatch, capsys):
    import importlib.util
    from pathlib import Path
    spec = importlib.util.spec_from_file_location('networktrial', Path('scripts/task5_2_10_network_trial.py'))
    value = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(value)
    monkeypatch.setattr(value, 'ROOT', tmp_path)
    monkeypatch.setenv('CODEX_SANDBOX_NETWORK_DISABLED', '1')
    assert value.main(['prepare']) == 0
    before = (tmp_path / 'authorization_plan.json').read_bytes()
    assert value.main(['execute', '--environment-authorized']) == 2
    assert (tmp_path / 'authorization_plan.json').read_bytes() == before
    assert not (tmp_path / 'claimed.json').exists() and not (tmp_path / 'call.json').exists()
