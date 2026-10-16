"""Offline regressions for bounded errors; all bodies and credentials are synthetic."""
import json
import threading
from time import monotonic

import pytest
import requests
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from verdantrock_leads.b2b_sources.acra.adapter import ACRAError, ACRAAdapter, parse_metadata
from verdantrock_leads.b2b_sources.acra.config import load_acra
from verdantrock_leads.b2b_sources.acra.db import ACRARun, ACRACall, ACRACandidate
from verdantrock_leads.b2b_sources.acra.service import execute_pilot
from verdantrock_leads.b2b_sources.acra.transport import BoundedClient
from test_task5_2_acra_adapter import DATASET, Wire, Response, metadata
from test_task5_2_acra_service import setup_db, auth


class BodyResponse:
    def __init__(self, body, status=409):
        self.body, self.status_code, self.closed = body, status, False

    def iter_content(self, chunk_size):
        for i in range(0, len(self.body), chunk_size):
            yield self.body[i:i + chunk_size]

    def close(self):
        self.closed = True


def fail(body, *, status=409):
    response = BodyResponse(body, status)
    wire = Wire([response]); receipts = []
    client = BoundedClient(load_acra('config'), reserve=lambda *a: 'test-ticket',
                           finish=lambda *a: receipts.append(a), session=wire,
                           credential='SYNTHETIC_PRIVATE_KEY', sleeper=lambda _: None)
    with pytest.raises(ACRAError) as caught:
        client.get('search', DATASET, params={'resource_id': DATASET, 'limit': 10})
    assert len(wire.calls) == 1 and response.closed
    return caught.value, receipts, client


def encoded(payload):
    return json.dumps(payload).encode()


def test_409_reads_ckan_validation_paths_without_echoing_body():
    error, receipts, client = fail(encoded({'success': False, 'error': {
        '__type': 'Validation Error', 'fields': ['SYNTHETIC_PRIVATE_KEY'],
        'filters': ['personal@example.invalid'], 'message': 'Invalid fields',
        'officer_name': 'PRIVATE PERSON'}}))
    diag = error.diagnostics
    assert error.code == 'api_http_error' and str(error) == 'api_http_error'
    assert diag['http_status'] == 409 and diag['category'] == 'request_parameters'
    assert diag['api_error_type'] == 'Validation Error'
    assert diag['reason'] == 'invalid_fields' and diag['field_paths'] == ['fields', 'filters']
    assert diag['body_state'] == 'parsed'
    assert receipts[0][3] > 0 and client.received_bytes == receipts[0][3]
    text = json.dumps(diag)
    for private in ('SYNTHETIC_PRIVATE_KEY', 'personal@example', 'PRIVATE PERSON', 'officer_name'):
        assert private not in text


@pytest.mark.parametrize('payload,category,kind', [
    ({'success': False, 'error': {'__type': 'Authorization Error', 'message': 'Access denied'}}, 'access_denied', 'ckan_error'),
    ({'success': False, 'error': {'__type': 'Not Found Error'}}, 'not_found', 'ckan_error'),
    ({'code': 400, 'name': 'Validation Error', 'errorMsg': 'Invalid filters.'}, 'request_parameters', 'data_gov_error'),
    ({'code': 409, 'name': 'ConflictError', 'errorMsg': 'PRIVATE ENTITY is rebuilding its index'}, 'unknown', 'data_gov_error'),
    ({'code': 403, 'name': 'PRIVATE PERSON', 'errorMsg': 'SYNTHETIC_PRIVATE_KEY'}, 'unknown', 'data_gov_error'),
    ({'success': False, 'error': {'message': 'Invalid sort'}}, 'request_parameters', 'ckan_error'),
    ({'success': False, 'error': {'__type': 'Search Error'}}, 'query_error', 'ckan_error'),
], ids=['ckan-access', 'ckan-not-found', 'dg-validation', 'dg-conflict-unknown', 'dg-private-type', 'ckan-sort', 'ckan-query'])
def test_error_categories_come_from_safe_structured_evidence(payload, category, kind):
    error, _, _ = fail(encoded(payload))
    assert error.diagnostics['category'] == category
    assert error.diagnostics['response_kind'] == kind
    assert 'PRIVATE' not in json.dumps(error.diagnostics)


@pytest.mark.parametrize('body,state', [
    (b'', 'empty'),
    (b'<html>PRIVATE PERSON</html>', 'non_json'),
    (b'{bad json', 'invalid_json'),
    (b'{"errorMsg":"\xff"}', 'invalid_encoding'),
    (b'{"success":false,"error":{},"error":{}}', 'invalid_json'),
    (b'{"data":{"records":[{"name":"PRIVATE PERSON"}]}}', 'unrecognized_structure'),
    (b'[]', 'unrecognized_structure'),
    (b'{"errorMsg":"' + b'x' * 9000 + b'"}', 'too_large'),
    (b'{"code":NaN,"errorMsg":"Invalid filters"}', 'invalid_json'),
    (b'{"code":Infinity,"errorMsg":"Invalid filters"}', 'invalid_json'),
    (b'{"code":-Infinity,"errorMsg":"Invalid filters"}', 'invalid_json'),
], ids=['empty', 'html', 'broken-json', 'bad-encoding', 'duplicate-key', 'unknown-envelope', 'array', 'oversize', 'nan', 'infinity', 'negative-infinity'])
def test_unusable_body_keeps_unknown_instead_of_inventing_409_cause(body, state):
    error, receipts, _ = fail(body)
    assert error.diagnostics['body_state'] == state
    assert error.diagnostics['category'] == 'unknown'
    assert error.diagnostics['reason'] == 'unknown'
    assert 'PRIVATE' not in json.dumps(error.diagnostics)
    assert receipts[0][3] <= 8193


@pytest.mark.parametrize('message', ['Invalid fields PRIVATE COMPANY',
    'Invalid filters\nSYNTHETIC_PRIVATE_KEY', 'x' * 20000, {'name': 'PRIVATE PERSON'}], ids=['unmatched', 'control-char', 'long', 'object'])
def test_free_text_is_not_persistable_even_with_safe_type(message):
    error, _, _ = fail(encoded({'success': False, 'error': {'message': message}}))
    assert error.diagnostics['reason'] == 'unknown'
    assert error.diagnostics['server_explanation'] is None


@pytest.mark.parametrize('status,code,category', [(401, 'api_access_denied', 'access_denied'),
    (403, 'api_access_denied', 'access_denied'), (429, 'api_quota', 'quota'),
    (409, 'api_http_error', 'unknown'), (500, 'api_http_error', 'unknown')])
def test_http_fallback_preserves_legacy_codes_without_claiming_key_or_index_cause(status, code, category):
    error, receipts, _ = fail(b'', status=status)
    assert error.code == code and error.diagnostics['category'] == category
    assert error.diagnostics['reason'] == 'unknown'
    assert receipts[0][1:3] == (code, status)


def test_diagnostics_are_revalidated_at_exception_output_boundary():
    error = ACRAError('api_http_error', diagnostics={'http_status': 409,
        'category': 'PRIVATE PERSON', 'reason': 'SYNTHETIC_PRIVATE_KEY',
        'api_error_type': 'PRIVATE COMPANY', 'api_error_code': 'PRIVATE KEY',
        'server_explanation': 'personal@example.invalid', 'suggestion': 'SECRET',
        'field_paths': ['filters', 'officer_name', 'headers.x-api-key'], 'raw': 'SECRET'})
    assert error.diagnostics['category'] == 'unknown'
    assert error.diagnostics['field_paths'] == ['filters']
    error._diagnostics['server_explanation'] = 'SECRET'
    error._diagnostics['field_paths'].append('PRIVATE PERSON')
    assert 'SECRET' not in json.dumps(error.diagnostics)
    assert 'PRIVATE' not in json.dumps(error.diagnostics)


def test_blocking_error_read_respects_wall_clock_deadline(monkeypatch):
    import verdantrock_leads.b2b_sources.acra.transport as transport
    release = threading.Event()
    class SlowResponse(BodyResponse):
        def iter_content(self, chunk_size):
            release.wait(2)
            yield encoded({'errorMsg': 'PRIVATE PERSON'})
    response = SlowResponse(b'')
    monkeypatch.setattr(transport, 'ERROR_READ_SECONDS', 0.05)
    wire = Wire([response]); receipts = []
    client = BoundedClient(load_acra('config'), reserve=lambda *a: 1,
        finish=lambda *a: receipts.append(a), session=wire, sleeper=lambda _: None)
    started = monotonic()
    try:
        with pytest.raises(ACRAError) as caught:
            client.get('search', DATASET)
        assert monotonic() - started < 0.8
        assert caught.value.diagnostics['body_state'] == 'read_timeout'
        assert receipts[0][3] == 0 and len(wire.calls) == 1 and response.closed
    finally:
        release.set()


def test_stream_failure_does_not_replace_known_http_with_network_error():
    class BrokenResponse(BodyResponse):
        def iter_content(self, chunk_size):
            raise requests.ConnectionError('PRIVATE KEY and PRIVATE PERSON')
            yield b''
    response = BrokenResponse(b''); wire = Wire([response])
    client = BoundedClient(load_acra('config'), reserve=lambda *a: 1,
        finish=lambda *a: None, session=wire, sleeper=lambda _: None)
    with pytest.raises(ACRAError) as caught:
        client.get('search', DATASET)
    assert caught.value.code == 'api_http_error'
    assert caught.value.diagnostics['http_status'] == 409
    assert caught.value.diagnostics['body_state'] == 'read_error'


def test_oversized_delivered_chunk_is_not_hidden_in_byte_accounting():
    class LargeChunkResponse(BodyResponse):
        def iter_content(self, chunk_size):
            yield b'x' * 20000
    wire = Wire([LargeChunkResponse(b'')]); receipts = []
    client = BoundedClient(load_acra('config'), reserve=lambda *a: 1,
        finish=lambda *a: receipts.append(a), session=wire, sleeper=lambda _: None)
    with pytest.raises(ACRAError) as caught:
        client.get('search', DATASET)
    assert caught.value.diagnostics['body_state'] == 'too_large'
    assert client.received_bytes == receipts[0][3] == 20000
    assert caught.value.diagnostics['category'] == 'unknown'


def test_http_200_api_error_is_not_a_successful_enterprise_response():
    error, _, _ = fail(encoded({'success': False, 'error': {
        '__type': 'Validation Error', 'sort': ['PRIVATE FIELD']}}), status=200)
    assert error.code == 'response_format'
    assert error.diagnostics['http_status'] == 200
    assert error.diagnostics['field_paths'] == ['sort']


def test_error_diagnostics_persist_only_safe_stats_and_stop_whole_pilot(tmp_path):
    engine, config, _ = setup_db(tmp_path)
    body = encoded({'success': False, 'error': {'__type': 'Validation Error',
        'fields': ['PRIVATE KEY'], 'message': 'Invalid fields'},
        'result': {'records': [{'uen': '202612345A', 'entity_name': 'PRIVATE ENTITY'}]}})
    wire = Wire([Response(), BodyResponse(body), Response()])
    result = execute_pilot(engine, config, auth(config), session=wire, sleeper=lambda _: None)
    assert result['status'] == 'failed' and result['actual_requests'] == 2
    assert result['error_diagnostics']['category'] == 'request_parameters'
    assert result['returned_records'] == 0 and result['new_candidates'] == 0
    with Session(engine) as session:
        run = session.get(ACRARun, result['run_id'])
        assert json.loads(run.statistics_json)['error_diagnostics']['field_paths'] == ['fields']
        assert 'PRIVATE' not in run.statistics_json
        assert session.scalar(select(func.count()).select_from(ACRACandidate)) == 0
        assert session.scalar(select(func.count()).select_from(ACRACall)) == 2
    with pytest.raises(ValueError, match='authorization_already_claimed'):
        execute_pilot(engine, config, auth(config), session=wire, sleeper=lambda _: None)
    assert len(wire.calls) == 2
    engine.dispose()


def test_opaque_metadata_mapping_and_query_serialization_remain_explicitly_unverified():
    # Metadata keys and metaMapping.name can differ; this fixture does NOT prove
    # which naming system a real datastore accepts. Do not silently switch them.
    meta = metadata(); columns = meta['data']['columnMetadata']
    columns['map'] = {'c_' + key: value for key, value in columns['map'].items()}
    columns['metaMapping'] = {'c_' + key: value for key, value in columns['metaMapping'].items()}
    schema = parse_metadata(meta, DATASET)
    params = ACRAAdapter(load_acra('config')).search_parameters(schema, side='primary', code='23951', limit=10, offset=0)
    assert json.loads(params['filters']) == {'c_primary_ssic_code': '23951'}
    assert params['sort'] == 'c_uen asc' and params['limit'] == 10 and params['offset'] == 0
    assert 'c_primary_ssic_code' in params['fields'].split(',')
