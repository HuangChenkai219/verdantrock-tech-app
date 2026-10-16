"""Offline transport diagnostics: no requests escape to external services."""
import errno
import json
import socket
import ssl

import pytest
import requests
import urllib3

from verdantrock_leads.b2b_sources.acra.filtered_transport import (
    FilteredDownloadClient, FilteredDownloadError,
)


SECRET = 'SYNTHETIC_SECRET_MUST_NOT_ESCAPE'


def diagnose(error, **kwargs):
    from verdantrock_leads.b2b_sources.acra.network_errors import classify_network_error
    return classify_network_error(error, **kwargs)


def wrapped(reason):
    return requests.ConnectionError(urllib3.exceptions.MaxRetryError(None, '/private', reason))


@pytest.mark.parametrize('error,category,stage', [
    (wrapped(socket.gaierror(socket.EAI_NONAME, SECRET)), 'dns_resolution_failure', 'dns'),
    (requests.exceptions.ProxyError(SECRET), 'proxy_connection_failure', 'proxy'),
    (wrapped(ConnectionRefusedError(errno.ECONNREFUSED, SECRET)), 'tcp_connection_failure', 'connect'),
    (requests.exceptions.SSLError(ssl.SSLCertVerificationError(1, SECRET)), 'tls_verification_failure', 'tls'),
    (requests.ConnectTimeout(SECRET), 'connect_timeout', 'connect'),
    (requests.ReadTimeout(SECRET), 'read_timeout', 'read'),
    (requests.ConnectionError(ConnectionResetError(errno.ECONNRESET, SECRET)), 'connection_reset', 'unknown'),
    (requests.ConnectionError(SECRET), 'transport_error_unknown', 'unknown'),
])
def test_typed_cause_drives_safe_classification(error, category, stage):
    result = diagnose(error)
    assert result['category'] == category
    assert result['stage'] == stage
    assert result['http_response_received'] is False
    assert SECRET not in json.dumps(result)


def test_urllib3_name_resolution_is_not_mistaken_for_connect_timeout():
    result = diagnose(wrapped(urllib3.exceptions.NameResolutionError(
        'private.test', None, socket.gaierror(socket.EAI_NONAME, SECRET))))
    assert result['category'] == 'dns_resolution_failure'


def test_generic_ssl_failure_does_not_claim_certificate_verification_cause():
    result = diagnose(requests.exceptions.SSLError(SECRET))
    assert result['category'] == 'transport_error_unknown'
    assert result['stage'] == 'tls'


def test_ssl_library_error_number_is_not_os_permission_denial():
    result = diagnose(ssl.SSLCertVerificationError(1, SECRET))
    assert result['category'] == 'tls_verification_failure'
    assert result['os_error_code'] is None
    assert 'os_permission_denied' not in result['evidence']


def test_proxy_wrapper_retains_proxy_stage_even_if_dns_failed_inside_proxy():
    error = requests.exceptions.ProxyError(
        urllib3.exceptions.ProxyError(SECRET, socket.gaierror(socket.EAI_NONAME, SECRET)))
    assert diagnose(error)['category'] == 'proxy_connection_failure'


def test_untyped_error_message_never_becomes_dns_or_firewall_evidence():
    error = RuntimeError('DNS failed; firewall; ' + SECRET)
    error.__cause__ = error
    result = diagnose(error)
    assert result['category'] == 'transport_error_unknown'
    assert SECRET not in json.dumps(result)


def test_os_permission_denial_does_not_invent_firewall_or_proxy_root_cause():
    result = diagnose(PermissionError(errno.EACCES, SECRET))
    assert result['category'] == 'transport_error_unknown'
    assert result['os_error_code'] == errno.EACCES


def test_network_diagnostic_boundary_rejects_arbitrary_nested_secrets():
    from verdantrock_leads.b2b_sources.acra.errors import safe_diagnostics
    data = diagnose(requests.ReadTimeout(SECRET), http_status=200)
    data.update(message=SECRET, url='https://private.test/?token=' + SECRET,
                headers={'Authorization': SECRET}, stage=SECRET,
                evidence=[SECRET], os_error_code=123456789)
    result = safe_diagnostics(data)
    assert result['diagnostic_kind'] == 'network_transport'
    assert result['stage'] == 'unknown'
    assert result['evidence'] == [] and result['os_error_code'] is None
    assert SECRET not in json.dumps(result)
    assert result['http_response_received'] is True


class BrokenSession:
    def request(self, *args, **kwargs):
        raise requests.ConnectTimeout(SECRET)


def test_filtered_client_records_diagnosis_and_stops_before_second_http():
    receipts = []
    value = FilteredDownloadClient(reserve=lambda *a: 'request-one',
        finish=lambda ticket, **r: receipts.append(dict(request_id=ticket, **r)),
        session=BrokenSession(), maximum_requests=1)
    with pytest.raises(FilteredDownloadError) as caught:
        value.metadata()
    assert caught.value.code == 'network_error'
    assert caught.value.diagnostic['category'] == 'connect_timeout'
    assert receipts[0]['status'] == 'network_error'
    assert receipts[0]['diagnostic']['category'] == 'connect_timeout'
    assert receipts[0]['http_status'] is None and value.requests == 1
    assert SECRET not in json.dumps(receipts)
    with pytest.raises(FilteredDownloadError, match='batch_stopped'):
        value.metadata()
    assert value.requests == 1


def test_http_response_read_failure_remains_distinct_from_no_http_response():
    class Response:
        status_code = 200
        def iter_content(self, chunk_size):
            raise requests.ReadTimeout(SECRET)
            yield b''
        def close(self):
            pass
    class Session:
        def request(self, *a, **kw):
            return Response()
    receipts = []
    client = FilteredDownloadClient(reserve=lambda *a: 'r',
        finish=lambda ticket, **r: receipts.append(r), session=Session())
    with pytest.raises(FilteredDownloadError) as caught:
        client.metadata()
    assert caught.value.diagnostic['category'] == 'read_timeout'
    assert receipts[0]['http_status'] == 200
    assert receipts[0]['diagnostic']['http_response_received'] is True
    assert SECRET not in json.dumps(receipts)


def test_metadata_sends_only_fixed_get_and_explicit_tls_validation():
    class Response:
        status_code = 200
        def iter_content(self, chunk_size):
            yield b'{"code":0,"data":{}}'
        def close(self):
            pass
    class Session:
        def request(self, method, url, **kwargs):
            assert method == 'GET'
            assert url == ('https://api-production.data.gov.sg/v2/public/api/datasets/'
                           'd_3a3807c023c61ddfba947dc069eb53f2/metadata')
            assert kwargs['verify'] is True and kwargs['timeout'] == (10, 20)
            assert kwargs['allow_redirects'] is False
            assert 'json' not in kwargs and 'params' not in kwargs
            return Response()
    client = FilteredDownloadClient(reserve=lambda *a: 'r', finish=lambda *a, **k: None,
        session=Session(), dataset_id='d_3a3807c023c61ddfba947dc069eb53f2', maximum_requests=1)
    assert client.metadata()['code'] == 0


def test_legacy_transport_exposes_network_diagnosis_without_changing_finish_signature():
    from verdantrock_leads.b2b_sources.acra.config import load_acra
    from verdantrock_leads.b2b_sources.acra.adapter import ACRAError
    from verdantrock_leads.b2b_sources.acra.transport import BoundedClient
    receipts = []
    client = BoundedClient(load_acra('config'), reserve=lambda *a: 'r',
        finish=lambda *a: receipts.append(a), session=BrokenSession())
    with pytest.raises(ACRAError) as caught:
        client.get('metadata', 'd_c0650f23e94c42e7a20921f4c5b75c24')
    assert caught.value.code == 'network_error'
    assert caught.value.diagnostics['category'] == 'connect_timeout'
    assert receipts == [('r', 'network_error', None, 0)]
    assert SECRET not in json.dumps(caught.value.diagnostics)


def test_environment_probe_refuses_declared_prohibition_without_network():
    from verdantrock_leads.b2b_sources.acra.network_environment import network_permission
    assert network_permission({'CODEX_SANDBOX_NETWORK_DISABLED': '1'}, explicitly_authorized=True) == 'prohibited'
    assert network_permission({}, explicitly_authorized=False) == 'unconfirmed'
    assert network_permission({}, explicitly_authorized=True) == 'explicitly_authorized'


def test_environment_difference_and_proxy_values_are_not_exposed():
    from verdantrock_leads.b2b_sources.acra.network_environment import environment_snapshot, compare_environments
    value = environment_snapshot(environ={'HTTPS_PROXY': 'https://user:' + SECRET + '@proxy.test',
        'CODEX_SANDBOX_NETWORK_DISABLED': '1'})
    assert value['proxy_environment_present']['HTTPS_PROXY'] is True
    assert value['network_permission'] == 'prohibited'
    assert SECRET not in json.dumps(value)
    other = {**value, 'python_version': '0.0.0'}
    comparison = compare_environments(value, other)
    assert comparison['same_python_version'] is False
    assert comparison['same_interpreter'] is True
