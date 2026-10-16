"""Single-call diagnostic acceptance uses synthetic responses and temporary DBs."""
import json
from datetime import datetime, timezone

import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from verdantrock_leads.b2b_sources.acra import diagnostic
from verdantrock_leads.b2b_sources.acra.db import ACRARun, ACRACall, ACRACandidate, ACRAObservation
from verdantrock_leads.b2b_sources.acra.models import DatasetSchema
from verdantrock_leads.models import Company, ReviewItem
from test_task5_2_acra_adapter import DATASET, LABELS, Wire, Response, row
from test_task5_2_acra_service import setup_db, auth as legacy_auth
from test_task5_2_1_acra_diagnostics import BodyResponse, encoded



IDS = {
    'uen': 'c_322p00t869opgquhk4es1e16t',
    'company_name': 'c_6teomwettcmj27g70qaoq0srp',
    'entity_type': 'c_crjobozp0qz4yl77zs7zqt3l0',
    'registration_status': 'c_1yr6lbxgepj56ioj2hbmb6rxn',
    'incorporation_date': 'c_4i4rsvlzwpshzto7u5zdibind',
    'primary_ssic_code': 'c_7t001n9rq4ae7j4jg7a6mr8eq',
    'primary_ssic_description': 'c_ahn670c1he79spam4ldmovx54',
    'secondary_ssic_code': 'c_nbmsl7mvhhluozkg8faylzxg',
    'secondary_ssic_description': 'c_ah4a3pjnq5n589o9em5mmlk8t',
}


def schema():
    return DatasetSchema(dataset_id=DATASET, name="ACRA Information on Corporate Entities ('C')",
                         release_at='2026-09-16T10:00:37+08:00', columns=IDS)


def response(rows=None, total=None):
    # Derive source names from the established fixture labels, not production.
    renamed = {wire_id: row()[source] for wire_id, source in zip(IDS.values(), LABELS)}
    actual = [renamed] if rows is None else rows
    return {'success': True, 'result': {'resource_id': DATASET,
        'fields': [{'id': k, 'type': 'text'} for k in IDS.values()], 'records': actual,
        'limit': 1, 'total': len(actual) if total is None else total,
        '_links': {'next': 'https://untrusted.invalid/PRIVATE'}}}


def authorization(config, **updates):
    plan = diagnostic.diagnostic_plan(config, schema())
    fields = dict(authorization_id='synthetic-single-diagnostic', actor='Test operator',
        reference='SYNTHETIC TEST AUTHORIZATION FOR ONE DIAGNOSTIC REQUEST',
        issued_at=datetime.now(timezone.utc), config_hash=plan['config_hash'],
        request_hash=plan['request_hash'], maximum_requests=1, maximum_records=1)
    fields.update(updates)
    return diagnostic.DiagnosticAuthorization(**fields)


def test_one_successful_search_validates_only_in_memory(tmp_path):
    engine, config, _ = setup_db(tmp_path); wire = Wire([Response(payload=response(total=4))])
    result = diagnostic.execute_diagnostic(engine, config, schema(), authorization(config), session=wire)
    assert result['actual_requests'] == 1 and result['http_status'] == 200
    assert result['search_connectivity_passed'] is True
    assert result['returned_records'] == result['valid_permitted_records'] == 1
    assert result['has_more'] is True and result['stored_enterprise_records'] == 0
    args, kwargs = wire.calls[0]
    assert args == ('GET', 'https://data.gov.sg/api/action/datastore_search')
    assert kwargs['params']['limit'] == 1 and kwargs['params']['offset'] == 0
    assert json.loads(kwargs['params']['filters']) == {'c_7t001n9rq4ae7j4jg7a6mr8eq': '23951'}
    assert kwargs['params']['sort'] == 'c_322p00t869opgquhk4es1e16t asc'
    assert kwargs['params']['fields'].split(',') == list(IDS.values())
    assert kwargs['allow_redirects'] is False
    with Session(engine) as s:
        for table in (Company, ReviewItem, ACRACandidate, ACRAObservation):
            assert s.scalar(select(func.count()).select_from(table)) == 0
        run = s.get(ACRARun, result['run_id'])
        assert 'SYNTHETIC CONCRETE' not in run.statistics_json and '202612345A' not in run.statistics_json
        assert 'untrusted' not in run.statistics_json
        assert s.scalar(select(func.count()).select_from(ACRACall)) == 1
    engine.dispose()


def test_valid_empty_response_is_connectivity_without_enterprise_discovery(tmp_path):
    engine, config, _ = setup_db(tmp_path)
    result = diagnostic.execute_diagnostic(engine, config, schema(), authorization(config),
        session=Wire([Response(payload=response(rows=[]))]))
    assert result['search_connectivity_passed'] is True and result['returned_records'] == 0
    assert result['valid_permitted_records'] == 0 and result['has_more'] is False
    engine.dispose()


def test_409_stops_after_one_call_and_keeps_safe_diagnostics(tmp_path):
    engine, config, _ = setup_db(tmp_path)
    wire = Wire([BodyResponse(encoded({'success': False, 'error': {'__type': 'Validation Error',
        'fields': ['SYNTHETIC PRIVATE KEY'], 'message': 'Invalid fields'}})), Response()])
    result = diagnostic.execute_diagnostic(engine, config, schema(), authorization(config), session=wire)
    assert result['actual_requests'] == len(wire.calls) == 1
    assert result['http_status'] == 409 and result['search_connectivity_passed'] is False
    assert result['error_diagnostics']['category'] == 'request_parameters'
    assert result['error_diagnostics']['field_paths'] == ['fields']
    assert result['returned_records'] is None and 'PRIVATE' not in json.dumps(result)
    engine.dispose()


@pytest.mark.parametrize('failure', ['too_many', 'wrong_filter', 'wrong_fields', 'invalid_uen', 'unexpected_fields', 'unexpected_record_field'])
def test_200_invalid_search_contract_cannot_pass_or_persist(tmp_path, failure):
    engine, config, _ = setup_db(tmp_path); body = response()
    if failure == 'too_many': body['result']['records'] *= 2; body['result']['total'] = 2
    elif failure == 'wrong_filter': body['result']['records'][0][IDS['primary_ssic_code']] = '23959'
    elif failure == 'wrong_fields': body['result']['fields'] = [{'id': 'primary_ssic_code'}]
    elif failure == 'invalid_uen': body['result']['records'][0][IDS['uen']] = 'INVALID'
    elif failure == 'unexpected_fields': body['result']['fields'].append({'id': 'officer_name', 'type': 'text'})
    else: body['result']['records'][0]['officer_name'] = 'PRIVATE PERSON'
    wire = Wire([Response(payload=body), Response()])
    result = diagnostic.execute_diagnostic(engine, config, schema(), authorization(config), session=wire)
    assert result['actual_requests'] == len(wire.calls) == 1
    assert result['search_connectivity_passed'] is False and result['status'] == 'failed'
    with Session(engine) as s:
        assert s.scalar(select(func.count()).select_from(ACRACandidate)) == 0
    engine.dispose()


def test_authorization_reuse_never_sends_a_second_request(tmp_path):
    engine, config, _ = setup_db(tmp_path); credential = authorization(config)
    wire = Wire([Response(payload=response()), Response()])
    diagnostic.execute_diagnostic(engine, config, schema(), credential, session=wire)
    with pytest.raises(ValueError, match='authorization_already_claimed'):
        diagnostic.execute_diagnostic(engine, config, schema(), credential, session=wire)
    assert len(wire.calls) == 1
    engine.dispose()


@pytest.mark.parametrize('bad', ['scope', 'schema', 'legacy'])
def test_preflight_mismatch_claims_nothing_and_calls_nothing(tmp_path, bad):
    engine, config, _ = setup_db(tmp_path); s = schema(); credential = authorization(config)
    if bad == 'scope': credential.request_hash = '0' * 64
    elif bad == 'schema': s.columns = dict(IDS, primary_ssic_code='primary_ssic_code')
    else: credential = legacy_auth(config)
    wire = Wire([Response()])
    with pytest.raises(ValueError):
        diagnostic.execute_diagnostic(engine, config, s, credential, session=wire)
    assert wire.calls == []
    with Session(engine) as session:
        assert session.scalar(select(func.count()).select_from(ACRARun)) == 0
    engine.dispose()
