"""Task 5.2.2: a new authorization sends exactly one search without sort."""
import json
from datetime import datetime, timezone
from urllib.parse import parse_qs, urlsplit

import pytest
from requests import Request
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from verdantrock_leads.b2b_sources.acra.adapter import ACRAAdapter
from verdantrock_leads.b2b_sources.acra import diagnostic
from verdantrock_leads.b2b_sources.acra.db import ACRACall, ACRACandidate, ACRARun
from verdantrock_leads.models import Company, ReviewItem

from test_task5_2_acra_adapter import Response, Wire
from test_task5_2_acra_service import setup_db
from test_task5_2_1_single_request import IDS, response, schema
from test_task5_2_1_acra_diagnostics import BodyResponse, encoded


def no_sort_auth(config):
    plan = diagnostic.diagnostic_plan(config, schema(), sort_enabled=False)
    return diagnostic.NoSortDiagnosticAuthorization(
        authorization_id='synthetic-task5-2-2', actor='Test operator',
        reference='SYNTHETIC TEST: one C primary 23951 search without sort',
        issued_at=datetime.now(timezone.utc), config_hash=plan['config_hash'],
        request_hash=plan['request_hash'])


def test_disabling_sort_omits_url_key_and_preserves_other_query_parameters(tmp_path):
    _, config, _ = setup_db(tmp_path)
    adapter = ACRAAdapter(config)
    old = adapter.search_parameters(schema(), side='primary', code='23951', limit=1, offset=0)
    new = adapter.search_parameters(schema(), side='primary', code='23951', limit=1, offset=0,
                                    sort_enabled=False)
    assert old['sort'] == 'c_322p00t869opgquhk4es1e16t asc'
    assert new == {key: value for key, value in old.items() if key != 'sort'}
    assert set(new) == {'resource_id', 'fields', 'filters', 'limit', 'offset'}
    assert new['resource_id'] == 'd_c0650f23e94c42e7a20921f4c5b75c24'
    assert new['fields'].split(',') == list(IDS.values())
    assert new['filters'] == '{"c_7t001n9rq4ae7j4jg7a6mr8eq":"23951"}'
    assert new['limit'] == 1 and new['offset'] == 0
    url = Request('GET', 'https://data.gov.sg/api/action/datastore_search', params=new).prepare().url
    query = parse_qs(urlsplit(url).query, keep_blank_values=True)
    assert set(query) == set(new) and all(len(values) == 1 for values in query.values())
    assert all(values != [''] for values in query.values())
    assert 'sort' not in query


def test_no_sort_plan_and_authorization_are_distinct_from_historical_scope(tmp_path):
    _, config, _ = setup_db(tmp_path)
    old = diagnostic.diagnostic_plan(config, schema())
    new = diagnostic.diagnostic_plan(config, schema(), sort_enabled=False)
    assert new['parameters'] == {key: value for key, value in old['parameters'].items() if key != 'sort'}
    assert new['request_hash'] != old['request_hash']
    assert new['config_hash'] != old['config_hash']
    assert no_sort_auth(config).scope == 'task5_2_2_single_primary_no_sort'
    assert new['maximum_requests'] == new['maximum_records'] == 1
    assert new['metadata_requests'] == new['retries'] == 0
    assert new['automatic_pagination'] is False and new['enterprise_persistence'] is False


def test_no_sort_live_path_validates_in_memory_and_rejects_reuse(tmp_path):
    engine, config, _ = setup_db(tmp_path)
    authorization = no_sort_auth(config)
    wire = Wire([Response(payload=response(total=2)), Response()])
    result = diagnostic.execute_diagnostic(engine, config, schema(), authorization,
                                           sort_enabled=False, session=wire)
    assert result['actual_requests'] == len(wire.calls) == 1
    assert result['http_status'] == 200 and result['search_connectivity_passed'] is True
    assert result['returned_records'] == result['valid_permitted_records'] == 1
    assert result['has_more'] is True and result['stored_enterprise_records'] == 0
    _, kwargs = wire.calls[0]
    assert 'sort' not in kwargs['params']
    assert kwargs['params']['fields'].split(',') == list(IDS.values())
    assert json.loads(kwargs['params']['filters']) == {'c_7t001n9rq4ae7j4jg7a6mr8eq': '23951'}
    with Session(engine) as session:
        assert session.scalar(select(func.count()).select_from(ACRACall)) == 1
        for model in (Company, ReviewItem, ACRACandidate):
            assert session.scalar(select(func.count()).select_from(model)) == 0
        run = session.get(ACRARun, result['run_id'])
        assert 'SYNTHETIC CONCRETE' not in run.statistics_json
        assert '202612345A' not in run.statistics_json
    with pytest.raises(ValueError, match='authorization_already_claimed'):
        diagnostic.execute_diagnostic(engine, config, schema(), authorization,
                                      sort_enabled=False, session=wire)
    assert len(wire.calls) == 1
    engine.dispose()


def test_old_authorization_cannot_run_no_sort_request(tmp_path):
    engine, config, _ = setup_db(tmp_path)
    old = diagnostic.DiagnosticAuthorization(
        authorization_id='synthetic-old', actor='Test operator', reference='SYNTHETIC TEST',
        issued_at=datetime.now(timezone.utc),
        config_hash=diagnostic.diagnostic_plan(config, schema())['config_hash'],
        request_hash=diagnostic.diagnostic_plan(config, schema())['request_hash'])
    wire = Wire([Response()])
    with pytest.raises((ValueError, TypeError)):
        diagnostic.execute_diagnostic(engine, config, schema(), old,
                                      sort_enabled=False, session=wire)
    assert wire.calls == []
    with Session(engine) as session:
        assert session.scalar(select(func.count()).select_from(ACRARun)) == 0
    engine.dispose()


def test_no_sort_error_stops_without_retry_and_keeps_safe_field_path(tmp_path):
    engine, config, _ = setup_db(tmp_path)
    wire = Wire([BodyResponse(encoded({'success': False, 'error': {
        '__type': 'Validation Error', 'filters': ['PRIVATE UEN'], 'message': 'Invalid filters'}})),
        Response()])
    result = diagnostic.execute_diagnostic(engine, config, schema(), no_sort_auth(config),
                                           sort_enabled=False, session=wire)
    assert result['actual_requests'] == len(wire.calls) == 1
    assert result['http_status'] == 409 and result['search_connectivity_passed'] is False
    assert result['error_diagnostics']['category'] == 'request_parameters'
    assert result['error_diagnostics']['field_paths'] == ['filters']
    assert 'PRIVATE' not in json.dumps(result)
    engine.dispose()
