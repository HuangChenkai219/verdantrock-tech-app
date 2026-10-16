"""Offline fixtures: these tests never prove real Google connectivity."""
import pytest
from verdantrock_leads.multi_source.google_places import GooglePlaces, field_mask
from verdantrock_leads.multi_source.types import SearchRequest


def test_verification_mask_requests_only_needed_pro_fields():
    mask, sku, cost = field_mask("search", "verification")
    assert set(mask.split(",")) == {"places.id", "places.displayName", "places.types", "places.attributions", "nextPageToken"}
    assert (sku, cost) == ("text_search_pro", 32000)
    assert field_mask("details", "verification") == ("id,displayName,types,attributions", "details_pro", 17000)


@pytest.mark.parametrize("token", [None, "synthetic-next-page"])
def test_single_page_reports_pagination_without_fetching_more(monkeypatch, token):
    monkeypatch.setenv("GOOGLE_MAPS_API_KEY", "synthetic-test-key")
    class Transport:
        calls = 0
        def request(self, *args, **kwargs):
            self.calls += 1
            assert self.calls == 1
            response = {"places": [{"id": "fixture-id", "displayName": {"text": "Synthetic Works"}, "types": ["establishment"]}]}
            if token:
                response["nextPageToken"] = token
            return response
    transport = Transport()
    request = SearchRequest(country_code="MY", region="Kuala Lumpur", bbox=(101.6, 3.0, 101.8, 3.2),
                            queries=["ready mix concrete"], profile="verification", max_pages=1, max_records=20)
    batch = GooglePlaces(transport).search(request)
    assert batch.has_next_page == bool(token)
    assert batch.truncated == bool(token)
    assert transport.calls == 1
    assert "synthetic-next-page" not in batch.model_dump_json()
    assert not batch.exhaustive


@pytest.mark.parametrize("reason,expected", [
    ("API_KEY_INVALID", "api_key_invalid"),
    ("SERVICE_DISABLED", "api_service_disabled"),
    ("BILLING_DISABLED", "api_billing_disabled"),
    ("API_KEY_IP_ADDRESS_BLOCKED", "api_key_restricted"),
    ("synthetic-secret-reason", "api_http_400"),
])
def test_google_error_diagnostics_are_fixed_codes_only(tmp_path, reason, expected, capsys, caplog):
    import json
    from verdantrock_leads.multi_source.http import Transport
    from verdantrock_leads.multi_source.config import Limits
    from verdantrock_leads.multi_source.usage import UsageLedger
    from verdantrock_leads.multi_source.types import ProviderError
    class Response:
        status_code = 400
        headers = {}
        def iter_content(self, **kwargs):
            yield json.dumps({"error": {"message": "synthetic-sensitive-message", "details": [
                {"@type": "type.googleapis.com/google.rpc.ErrorInfo", "reason": reason}]}}).encode()
        def close(self):
            pass
    class Session:
        calls = 0
        def request(self, *args, **kwargs):
            self.calls += 1
            return Response()
    session = Session()
    ledger = UsageLedger(tmp_path / "usage.sqlite3")
    transport = Transport(ledger, "google_places", "fixture-run", Limits(max_requests_per_run=1, retries=0),
                          "test", session=session, sleeper=lambda _: None)
    with pytest.raises(ProviderError) as exc:
        transport.request("POST", "https://example.invalid", operation="search", sku="text_search_pro", cost=32000)
    assert exc.value.code == expected
    assert session.calls == 1
    assert ledger.summary()["requests"] == 1
    assert b"synthetic-sensitive" not in ledger.path.read_bytes()
    assert not capsys.readouterr().out and not caplog.text
