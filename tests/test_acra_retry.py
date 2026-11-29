from datetime import datetime, timezone
from io import BytesIO

import pytest
import requests

from verdantrock_leads.b2b_sources.acra.filtered_transport import FilteredDownloadClient, FilteredDownloadError
from verdantrock_leads.worker.acra_retry import RetryAfter, decide_retry, parse_retry_after


NOW = datetime(2026, 11, 29, 10, 0, tzinfo=timezone.utc)


def parse(value):
    return parse_retry_after(value, now=NOW)


def decision(operation="metadata", **overrides):
    args = dict(outcome="confirmed_http", attempts=1, remaining_attempts=1,
                remaining_seconds=61, http_status=503)
    return decide_retry(operation, **(args | overrides))


@pytest.mark.parametrize(("header", "status", "seconds"), [
    (None, "missing", None),
    ("0", "valid", 0),
    (" \t000025\t", "valid", 25),
    ("86400", "valid", 86400),
    ("86401", "too_long", None),
    ("99999999999999999999", "too_long", None),
    ("Sun, 29 Nov 2026 10:00:30 GMT", "valid", 30),
    ("Sun, 29 Nov 2026 09:59:00 GMT", "valid", 0),
    ("Tue, 01 Dec 2026 10:00:30 GMT", "too_long", None),
])
def test_retry_after_projects_only_valid_bounded_seconds(header, status, seconds):
    result = parse(header)
    assert (result.status, result.delay_seconds) == (status, seconds)


@pytest.mark.parametrize("header", [
    "", "-2", "+2", "1.5", "NaN", "１２", "2, 4", "12\n", "12\rabc",
    "Sun, 29 Nov 2026 10:00:30 GMT, 12", "Sun, 32 Nov 2026 10:00:30 GMT",
    "Sat, 29 Nov 2026 10:00:30 GMT", 25, "token=https://example.test/sensitive",
    "9" * 4096,
])
def test_bad_retry_after_fails_closed_without_echoing_values(header):
    result = parse(header)
    assert result.status == "invalid"
    assert result.delay_seconds is None
    assert "example.test" not in repr(result)


@pytest.mark.parametrize("status", [502, 503, 504])
@pytest.mark.parametrize("operation", ["metadata", "discovery"])
def test_confirmed_transient_http_read_can_retry_once_with_shared_interval(status, operation):
    result = decision(operation, http_status=status)
    assert result.delay_seconds == 13
    assert result.reason == "retry_transient_http"


@pytest.mark.parametrize(("header", "delay", "reason"), [
    ("0", 13, "retry_transient_http"),
    ("60", 60, "retry_transient_http"),
    ("Sun, 29 Nov 2026 10:00:25 GMT", 25, "retry_transient_http"),
    ("61", None, "retry_after_exceeds_cap"),
    ("86401", None, "retry_after_exceeds_cap"),
    ("invalid", None, "retry_after_invalid"),
])
def test_transient_http_does_not_send_before_server_retry_after(header, delay, reason):
    result = decision(retry_after=parse(header))
    assert result.delay_seconds == delay
    assert result.reason == reason


def test_429_stops_current_run_even_with_valid_retry_after():
    result = decision(http_status=429, retry_after=parse("25"))
    assert result.delay_seconds is None
    assert result.reason == "retry_shared_cooldown"


@pytest.mark.parametrize("retry_after", [
    {"status": "valid", "delay_seconds": 0},
    RetryAfter("valid", True),
    RetryAfter("valid", -1),
    RetryAfter("missing", 45),
])
def test_malformed_projected_retry_after_stops(retry_after):
    result = decision(retry_after=retry_after)
    assert result.delay_seconds is None
    assert result.reason == "retry_after_invalid"


@pytest.mark.parametrize("operation", ["initiate_download", "poll_download", "download_file", "search", "unknown"])
def test_operations_without_duplicate_safety_are_never_retried(operation):
    result = decision(operation)
    assert result.delay_seconds is None
    assert result.reason == "retry_operation_ineligible"


@pytest.mark.parametrize("outcome", ["UNKNOWN", "unknown", "reserved", "sending", "network_error",
                                      "connect_timeout", "confirmed_pre_send", None])
def test_unknown_or_unsettled_outcome_is_never_retried_even_with_transient_status(outcome):
    result = decision(outcome=outcome)
    assert result.delay_seconds is None
    assert result.reason == "retry_outcome_unproven"


@pytest.mark.parametrize("status", [None, 200, 302, 401, 403, 408, 500, "503", 503.0])
def test_confirmed_status_outside_allowlist_is_never_retried(status):
    result = decision(http_status=status)
    assert result.delay_seconds is None
    assert result.reason == "retry_http_ineligible"


@pytest.mark.parametrize(("override", "reason"), [
    ({"attempts": 2}, "retry_attempt_limit"),
    ({"attempts": True}, "retry_attempt_limit"),
    ({"attempts": 0}, "retry_attempt_limit"),
    ({"remaining_attempts": 0}, "retry_budget_exhausted"),
    ({"remaining_attempts": 1.0}, "retry_budget_exhausted"),
    ({"remaining_seconds": 13}, "retry_deadline"),
    ({"remaining_seconds": float("nan")}, "retry_deadline"),
    ({"remaining_seconds": float("inf")}, "retry_deadline"),
])
def test_retry_requires_both_fresh_authorized_budget_and_time(override, reason):
    result = decision(**override)
    assert result.delay_seconds is None
    assert result.reason == reason


@pytest.mark.parametrize(("status", "header", "expected_status", "seconds"), [
    (429, "37", "valid", 37),
    (429, "850000", "too_long", None),
    (429, None, "missing", None),
    (429, "https://example.test/signed?token=secret", "invalid", None),
    (503, "45", "valid", 45),
])
def test_filtered_transport_settles_safe_http_diagnostics_without_retry(status, header, expected_status, seconds):
    finished = []
    attempts = []

    class Transport:
        def request(self, method, url, **options):
            attempts.append(method)
            response = requests.Response()
            response.status_code = status
            if header is not None:
                response.headers["Retry-After"] = header
            response.raw = BytesIO(b'{"code":429,"errorMsg":"https://example.test/signed?token=secret"}')
            return response

    client = FilteredDownloadClient(session=Transport(), reserve=lambda *_: "ticket",
                                    finish=lambda ticket, **result: finished.append((ticket, result)))
    with pytest.raises(FilteredDownloadError, match="^api_http_error$") as caught:
        client.metadata_bytes()

    assert attempts == ["GET"]
    assert len(finished) == 1
    ticket, result = finished[0]
    assert (ticket, result["status"], result["http_status"]) == ("ticket", "api_http_error", status)
    diagnostic = result["diagnostic"]
    assert diagnostic["http_status"] == status
    assert diagnostic["retry_after_status"] == expected_status
    assert diagnostic["retry_after_seconds"] == seconds
    assert "example.test" not in repr(diagnostic)
    assert "example.test" not in repr(caught.value.diagnostic)


def test_filtered_transport_persists_unknown_network_failure_without_exception_text():
    finished = []

    class Transport:
        def request(self, method, url, **options):
            raise requests.ReadTimeout("https://example.test/signed?token=secret")

    client = FilteredDownloadClient(session=Transport(), reserve=lambda *_: "ticket",
                                    finish=lambda ticket, **result: finished.append(result))
    with pytest.raises(FilteredDownloadError, match="^network_error$"):
        client.metadata_bytes()

    result, = finished
    assert result["http_status"] is None
    assert result["diagnostic"]["category"] == "read_timeout"
    assert "example.test" not in repr(result)
