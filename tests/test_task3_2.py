"""Offline HTTP fixtures only; no Google connectivity claims or real credentials."""
import json
from pathlib import Path
import pytest

from verdantrock_leads.multi_source.config import Limits
from verdantrock_leads.multi_source.google_places import GooglePlaces
from verdantrock_leads.multi_source.http import Transport
from verdantrock_leads.multi_source.types import ProviderError, SearchRequest
from verdantrock_leads.multi_source.usage import UsageLedger

SECRET = "synthetic-sensitive-text-do-not-persist"


def make_transport(tmp_path, body, http_status=400):
    class Response:
        status_code = http_status
        headers = {}
        def iter_content(self, **kwargs):
            yield body if isinstance(body, bytes) else json.dumps(body).encode()
        def close(self):
            pass
    class Session:
        calls = 0
        def request(self, *args, **kwargs):
            self.calls += 1
            return Response()
    session = Session()
    ledger = UsageLedger(tmp_path / "synthetic_usage.sqlite3")
    transport = Transport(ledger, "google_places", "synthetic-run", Limits(retries=0, max_requests_per_run=1),
                          "test", session=session, sleeper=lambda _: None)
    return transport, ledger, session


@pytest.mark.parametrize("reason,status,category,code", [
    ("API_KEY_INVALID", "INVALID_ARGUMENT", "api_key", "api_key_invalid"),
    ("SERVICE_DISABLED", "PERMISSION_DENIED", "service_enablement", "api_service_disabled"),
    ("BILLING_DISABLED", "PERMISSION_DENIED", "billing", "api_billing_disabled"),
    ("API_KEY_SERVICE_BLOCKED", "PERMISSION_DENIED", "permissions", "api_key_restricted"),
    ("IAM_PERMISSION_DENIED", "PERMISSION_DENIED", "permissions", "api_access_denied"),
    ("RATE_LIMIT_EXCEEDED", "RESOURCE_EXHAUSTED", "quota", "api_quota"),
])
def test_safe_diagnostics_identify_machine_readable_reasons(tmp_path, reason, status, category, code, capsys, caplog):
    body = {"error": {"status": status, "message": SECRET, "details": [
        {"@type": "type.googleapis.com/google.rpc.ErrorInfo", "reason": reason,
         "domain": "googleapis.com", "metadata": {"key": SECRET}}]}}
    transport, ledger, session = make_transport(tmp_path, body)
    with pytest.raises(ProviderError) as caught:
        transport.request("POST", "https://example.invalid", operation="search", sku="text_search_pro", cost=32000)
    exc = caught.value
    assert exc.code == code
    assert exc.diagnostics["http_status"] == 400
    assert exc.diagnostics["google_status"] == status
    assert exc.diagnostics["category"] == category
    assert exc.diagnostics["error_info"] == [{"reason": reason, "domain": "googleapis.com"}]
    assert exc.diagnostics["fix_suggestion"]
    assert SECRET not in json.dumps(exc.diagnostics) + str(exc) + repr(exc)
    assert SECRET.encode() not in ledger.path.read_bytes()
    assert session.calls == ledger.summary()["requests"] == 1
    assert not capsys.readouterr().out and not caplog.text


def test_bad_request_only_exports_known_field_paths(tmp_path):
    body = {"error": {"status": "INVALID_ARGUMENT", "message": SECRET, "details": [
        {"@type": "type.googleapis.com/google.rpc.BadRequest", "fieldViolations": [
            {"field": "locationRestriction.rectangle.low.latitude", "description": SECRET},
            {"field": "page_size", "description": SECRET},
            {"field": "textQuery." + SECRET}, {"field": "GOOGLE_MAPS_API_KEY=" + SECRET}]}]}}
    transport, _, _ = make_transport(tmp_path, body)
    with pytest.raises(ProviderError) as caught:
        transport.request("POST", "https://example.invalid", operation="search", sku="text_search_pro", cost=32000)
    diagnostic = caught.value.diagnostics
    assert caught.value.code == "api_invalid_argument"
    assert diagnostic["category"] == "request_parameters"
    assert diagnostic["field_violations"] == ["locationRestriction.rectangle.low.latitude", "page_size"]
    assert SECRET not in json.dumps(diagnostic)


@pytest.mark.parametrize("body", [b"not json", b"[]", b'{"error":null}', b'x' * 9000,
    {"error": {"status": SECRET, "details": [{"@type": "type.googleapis.com/google.rpc.ErrorInfo", "reason": SECRET, "domain": SECRET}]}}],
    ids=["non_json", "array", "null_error", "oversized", "unknown_values"])
def test_unknown_or_malformed_body_never_invents_cause(tmp_path, body):
    transport, _, _ = make_transport(tmp_path, body)
    with pytest.raises(ProviderError) as caught:
        transport.request("POST", "https://example.invalid", operation="search", sku="text_search_pro", cost=32000)
    assert caught.value.diagnostics["category"] == "unknown"
    assert caught.value.diagnostics["google_status"] == "unknown"
    assert caught.value.code == "api_http_400"
    assert SECRET not in json.dumps(caught.value.diagnostics)


def test_adapter_preserves_safe_diagnostics(tmp_path, monkeypatch):
    monkeypatch.setenv("GOOGLE_MAPS_API_KEY", "synthetic-api-key")
    transport, _, _ = make_transport(tmp_path, {"error": {"status": "INVALID_ARGUMENT"}})
    request = SearchRequest(country_code="MY", region="Kuala Lumpur", bbox=(101.6, 3.0, 101.8, 3.2),
                            queries=["ready mix concrete"], profile="verification", max_pages=1)
    batch = GooglePlaces(transport).search(request)
    assert batch.error_diagnostics["http_status"] == 400
    assert batch.error_diagnostics["google_status"] == "INVALID_ARGUMENT"


def test_service_persists_only_safe_diagnostics(tmp_path):
    from verdantrock_leads.config import load_config
    from verdantrock_leads.multi_source.config import load_provider_config
    from verdantrock_leads.multi_source.service import migrate, search_source
    from verdantrock_leads.multi_source.types import SearchBatch
    root = Path(__file__).resolve().parents[1]
    config = load_config(root / "config")
    config.app.database_url = f"sqlite:///{tmp_path / 'synthetic_formal.sqlite3'}"
    config.app.log_dir = str(tmp_path / "synthetic_logs")
    migrate(config)
    providers = load_provider_config(root / "config")
    class Adapter:
        def search(self, request):
            return SearchBatch(error_code="api_invalid_argument", error_diagnostics={
                "http_status": 400, "google_status": "INVALID_ARGUMENT", "field_violations": ["pageSize", SECRET],
                "message": SECRET, "category": SECRET, "fix_suggestion": SECRET})
    request = SearchRequest(country_code="MY", region="Kuala Lumpur", bbox=(101.6, 3.0, 101.8, 3.2),
                            queries=["ready mix concrete"], max_pages=1)
    result = search_source(config, providers, "google_places", request, adapter=Adapter(), enable_once=True)
    assert result["error_diagnostics"]["field_violations"] == ["pageSize"]
    assert result["error_diagnostics"]["category"] == "request_parameters"
    assert SECRET not in json.dumps(result)
    assert SECRET.encode() not in (tmp_path / "synthetic_formal.sqlite3").read_bytes()
    assert all(SECRET not in p.read_text() for p in (tmp_path / "synthetic_logs").glob("*.json"))


def test_actual_requests_serialization_is_offline_and_valid(tmp_path, monkeypatch):
    import requests
    monkeypatch.setenv("GOOGLE_MAPS_API_KEY", "synthetic-api-key")
    def blocked(*args, **kwargs):
        raise AssertionError("Real network is forbidden")
    monkeypatch.setattr(requests.sessions.Session, "send", blocked)
    class Session:
        calls = 0
        def request(self, method, url, **kwargs):
            self.calls += 1
            prepared = requests.Request(method, url, headers=kwargs["headers"], json=kwargs["json"]).prepare()
            assert prepared.method == "POST"
            assert prepared.url == "https://places.googleapis.com/v1/places:searchText"
            assert prepared.headers["Content-Type"] == "application/json"
            assert prepared.headers["X-Goog-Api-Key"] == "synthetic-api-key"
            assert prepared.headers["X-Goog-FieldMask"] == "places.id,places.displayName,places.types,places.attributions,nextPageToken"
            pairs = json.loads(prepared.body, object_pairs_hook=lambda pairs: pairs)
            assert len({key for key, _ in pairs}) == len(pairs)
            body = json.loads(prepared.body)
            assert set(body) == {"textQuery", "pageSize", "languageCode", "regionCode", "locationRestriction"}
            assert body["locationRestriction"] == {"rectangle": {"low": {"latitude": 3.0, "longitude": 101.6}, "high": {"latitude": 3.2, "longitude": 101.8}}}
            assert body["textQuery"] == "ready mix concrete Kuala Lumpur"
            assert body["pageSize"] == 20 and body["languageCode"] == "en" and body["regionCode"] == "MY"
            class Response:
                status_code = 200
                def iter_content(self, **kwargs):
                    yield b'{}'
                def close(self):
                    pass
            return Response()
    session = Session()
    transport = Transport(UsageLedger(tmp_path / "synthetic_usage.sqlite3"), "google_places", "synthetic",
                          Limits(retries=0), "test", session=session, sleeper=lambda _: None)
    batch = GooglePlaces(transport).search(SearchRequest(country_code="MY", region="Kuala Lumpur", bbox=(101.6, 3.0, 101.8, 3.2),
        queries=["ready mix concrete"], profile="verification", max_pages=1))
    assert batch.returned == 0 and batch.error_code is None and session.calls == 1
