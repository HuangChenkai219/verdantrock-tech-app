"""Synthetic protocol tests; all HTTP is injected and no real API is called."""
import json
from datetime import datetime, timezone
from io import BytesIO

import pytest

from verdantrock_leads.b2b_sources.acra.config import load_acra
from verdantrock_leads.b2b_sources.acra.filtered_download import CANDIDATE_COLUMNS
from verdantrock_leads.b2b_sources.acra.filtered_transport import (
    FilteredDownloadClient, FilteredDownloadError, validate_download_url,
    parse_projected_csv, download_body,
    audit_metadata,
)


class Response:
    def __init__(self, status, body, headers=None):
        self.status_code = status
        self.raw = BytesIO(body)
        self.headers = headers or {}
        self.closed = False

    def iter_content(self, chunk_size=1):
        while chunk := self.raw.read(chunk_size):
            yield chunk

    def close(self):
        self.closed = True


class Transport:
    def __init__(self, *responses):
        self.responses = iter(responses)
        self.calls = []

    def request(self, method, url, **kwargs):
        self.calls.append((method, url, kwargs))
        return next(self.responses)


def client(transport):
    ledger = []
    def reserve(operation, parameters):
        ledger.append({'operation': operation, 'parameters': parameters})
        return len(ledger)
    def finish(ticket, **values):
        ledger[ticket - 1].update(values)
    value = FilteredDownloadClient(reserve=reserve, finish=finish, session=transport,
                                   sleeper=lambda _: None, min_interval=12.1)
    return value, ledger


def test_documented_get_body_and_independent_call_ledger():
    transport = Transport(Response(201, b'{"code":0,"data":{"message":"started"}}'))
    value, ledger = client(transport)
    value.initiate()
    method, url, kwargs = transport.calls[0]
    assert method == 'GET' and url.endswith('/initiate-download')
    assert kwargs['json'] == download_body()
    assert kwargs['allow_redirects'] is False and kwargs['stream'] is True
    assert kwargs['headers']['Content-Type'] == 'application/json'
    assert ledger[0]['status'] == 'ok' and ledger[0]['http_status'] == 201


def test_live_company_pilot_uses_explicit_server_filter_without_changing_legacy_body():
    original = download_body()
    value = FilteredDownloadClient(reserve=lambda *_: 1, finish=lambda *args, **kwargs: None,
                                   session=Transport(), live_company_only=True, min_interval=13, maximum_requests=7)
    assert len(original['filters']) == 2
    assert value.body['filters'] == original['filters'] + [
        {'columnName': 'entity_status_description', 'type': 'EQ', 'value': 'Live Company'}]


@pytest.mark.parametrize(('status','count','error'), [('Struck Off',1,'status_filter_unverified'),
                                                       ('Live Company',21,'row_limit')])
def test_live_company_pilot_rejects_status_mismatch_or_too_many_rows(status, count, error):
    header = ','.join(CANDIDATE_COLUMNS.values())
    row = f'000012345A,Example Pte Ltd,Local Company,{status},2020-01-01,23951,Concrete,01111,Other'
    content = ('\n'.join([header] + [row]*count) + '\n').encode()
    with pytest.raises(FilteredDownloadError, match=error):
        parse_projected_csv(content, load_acra('config'), observed_at=datetime.now(timezone.utc),
                            synthetic=True, max_records=20, live_company_only=True)


def test_metadata_request_is_same_c_dataset_and_contains_no_download_body():
    transport = Transport(Response(200, b'{"code":0,"data":{"datasetId":"d_c0650f23e94c42e7a20921f4c5b75c24"}}'))
    value, ledger = client(transport)
    payload = value.metadata()
    assert payload['data']['datasetId'] == 'd_c0650f23e94c42e7a20921f4c5b75c24'
    method, url, kwargs = transport.calls[0]
    assert method == 'GET' and url.endswith('/metadata') and 'json' not in kwargs
    assert ledger[0]['http_status'] == 200 and ledger[0]['operation'] == 'metadata'


def test_metadata_audit_distinguishes_map_key_from_meta_mapping_name():
    from test_task5_2_acra_adapter import metadata
    payload = metadata()
    meta = payload['data']['columnMetadata']
    # Existing fixture uses original field keys; opaque IDs are independently represented.
    for key, mapping in meta['metaMapping'].items():
        if key in CANDIDATE_COLUMNS.values():
            mapping['name'] = key
    schema, evidence = audit_metadata(payload)
    assert schema.dataset_id == payload['data']['datasetId']
    assert len(evidence) == 9
    assert evidence['primary_ssic_code']['page_column_name'] == 'primary_ssic_code'
    assert 'metadata_id' in evidence['primary_ssic_code']


def test_failed_initiate_stops_and_never_retries_or_polls():
    transport = Transport(Response(400, b'{"code":400,"name":"Validation Error","errorMsg":"Invalid filters"}'))
    value, ledger = client(transport)
    with pytest.raises(FilteredDownloadError) as error:
        value.initiate()
    assert error.value.diagnostic['reason'] == 'invalid_filters'
    assert len(transport.calls) == 1 and ledger[0]['http_status'] == 400
    with pytest.raises(FilteredDownloadError, match='batch_stopped'):
        value.poll()
    assert len(transport.calls) == 1


def test_poll_limit_and_request_budget_are_claimed_before_http():
    waiting = b'{"code":0,"data":{"status":"PROCESSING"}}'
    transport = Transport(*[Response(201, waiting) for _ in range(3)])
    value, ledger = client(transport)
    for _ in range(3):
        assert value.poll() is None
    with pytest.raises(FilteredDownloadError, match='poll_limit'):
        value.poll()
    assert len(transport.calls) == len(ledger) == 3


@pytest.mark.parametrize('url', [
    'http://data.gov.sg/file.csv', 'https://localhost/file.csv',
    'https://data.gov.sg.evil.test/file.csv', 'https://user:pass@data.gov.sg/file.csv',
    'https://data.gov.sg:8443/file.csv', 'https://example.org/file.csv',
])
def test_download_url_rejects_untrusted_origin(url):
    with pytest.raises(FilteredDownloadError, match='download_origin'):
        validate_download_url(url)


def test_official_poll_can_delegate_to_regional_s3_storage_without_forwarding_credentials():
    url = 'https://synthetic-official-bucket.s3.ap-southeast-1.amazonaws.com/filtered.csv?signature=SECRET_TEST_TOKEN'
    transport = Transport(Response(201,json.dumps({'code':0,'data':{'status':'SUCCESS','url':url}}).encode()))
    value, ledger = client(transport)
    assert value.poll() == url
    assert value.file_origin_kind == 'official_poll_delegated_s3'
    assert 'SECRET_TEST_TOKEN' not in json.dumps(ledger)


def test_official_poll_can_delegate_to_documented_s3_path_style_url():
    url = 'https://s3.ap-southeast-1.amazonaws.com/synthetic-official-bucket/filtered.csv?signature=SECRET_TEST_TOKEN'
    transport = Transport(Response(201,json.dumps({'code':0,'data':{'status':'SUCCESS','url':url}}).encode()))
    value, _ = client(transport)
    assert value.poll() == url
    assert value.file_origin_kind == 'official_poll_delegated_s3'


def test_oversized_file_refused_without_reading_body_or_persisting_url():
    response = Response(200, b'PRIVATE', {'Content-Length': '43600000'})
    transport = Transport(Response(201,b'{"code":0,"data":{"status":"SUCCESS","url":"https://data.gov.sg/filtered.csv"}}'),response)
    value, ledger = client(transport)
    assert value.poll()=='https://data.gov.sg/filtered.csv'
    with pytest.raises(FilteredDownloadError, match='byte_limit'):
        value.download('https://data.gov.sg/filtered.csv')
    assert response.raw.tell() == 0 and response.closed
    assert 'https://' not in json.dumps(ledger)
    assert ledger[-1]['response_bytes'] == 0


def test_unsafe_header_stops_before_second_line():
    content = ','.join(CANDIDATE_COLUMNS.values()) + ',street_name\nSECRET\n'
    transport = Transport(Response(201,b'{"code":0,"data":{"status":"SUCCESS","url":"https://data.gov.sg/filtered.csv"}}'),Response(200, content.encode()))
    value, _ = client(transport)
    assert value.poll()=='https://data.gov.sg/filtered.csv'
    with pytest.raises(FilteredDownloadError, match='unsafe_projection'):
        value.download('https://data.gov.sg/filtered.csv')


def test_true_csv_header_and_both_filters_are_required_before_real_dto():
    header = ','.join(CANDIDATE_COLUMNS.values()) + '\n'
    row = '202612345A,SYNTHETIC PTE LTD,Local Company,Live Company,2026-01-02,23951,Manufacture of ready-mix concrete,,\n'
    config = load_acra('config')
    records, stats = parse_projected_csv((header + row).encode(), config,
                                       observed_at=datetime.now(timezone.utc), synthetic=True)
    assert len(records) == stats['returned'] == 1 and records[0].synthetic is True
    assert records[0].primary_ssic_code == '23951' and records[0].registered_address is None
    with pytest.raises(FilteredDownloadError, match='entity_filter_unverified'):
        parse_projected_csv((header + row.replace('Local Company', 'Sole Proprietorship/ Partnership')).encode(),
                            config, observed_at=datetime.now(timezone.utc), synthetic=True)


def test_first_twenty_sample_can_be_selected_without_claiming_complete_coverage():
    header = ','.join(CANDIDATE_COLUMNS.values()) + '\n'
    row = '202612345A,SYNTHETIC PTE LTD,Local Company,Live Company,2026-01-02,23951,Manufacture of ready-mix concrete,,\n'
    records, stats = parse_projected_csv((header + row * 21).encode(), load_acra('config'),
                                        observed_at=datetime.now(timezone.utc), synthetic=True)
    assert len(records) == 20 and stats['sample_truncated'] is True
    assert stats['sample_rows'] == 20
