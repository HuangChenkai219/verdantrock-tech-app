"""Task 3.3 uses synthetic fixtures only, never real Google requests or keys."""
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import sqlite3

import pytest
from pydantic import ValidationError

from verdantrock_leads.multi_source.google_places import GooglePlaces, field_mask
from verdantrock_leads.multi_source.types import SearchRequest, ProviderError

ROOT = Path(__file__).resolve().parents[1]
MASK = "places.id,places.displayName,places.types,places.primaryType,places.businessStatus,places.attributions,nextPageToken"


def request(**updates):
    data = dict(country_code="MY", region="Kuala Lumpur", bbox=(101.6, 3, 101.8, 3.2),
                queries=["ready mix concrete"], profile="pro_validation", max_pages=1, max_records=20)
    return SearchRequest(**(data | updates))


def test_pro_mask_exact_and_details_not_allowed():
    assert field_mask("search", "pro_validation") == (MASK, "text_search_pro", 32000)
    with pytest.raises(ProviderError, match="invalid_field_profile"):
        field_mask("details", "pro_validation")


def test_memory_fields_and_first_page_serialization(monkeypatch):
    import requests
    monkeypatch.setenv("GOOGLE_MAPS_API_KEY", "synthetic-pro-key")
    class Transport:
        calls = 0
        def request(self, method, url, **kwargs):
            self.calls += 1
            prepared = requests.Request(method, url, headers=kwargs["headers"], json=kwargs["json"]).prepare()
            assert prepared.method == "POST" and prepared.url.endswith("/v1/places:searchText")
            assert prepared.headers["X-Goog-FieldMask"] == MASK
            assert prepared.headers["Content-Type"] == "application/json"
            body = json.loads(prepared.body)
            assert body["textQuery"] == "ready mix concrete Kuala Lumpur"
            assert body["pageSize"] == 20 and "pageToken" not in body
            assert body["locationRestriction"]["rectangle"]["low"] == {"latitude": 3, "longitude": 101.6}
            return {"places": [{"id": "synthetic-id", "displayName": {"text": "Synthetic Restricted Name"},
                "types": ["establishment"], "primaryType": "synthetic-primary", "businessStatus": "OPERATIONAL",
                "attributions": [{"provider": "Synthetic Attribution"}]}], "nextPageToken": "synthetic-token"}
    transport = Transport()
    batch = GooglePlaces(transport).search(request())
    candidate = batch.candidates[0]
    assert candidate.primary_type == "synthetic-primary" and candidate.business_status == "OPERATIONAL"
    assert candidate.company_name == "Synthetic Restricted Name" and candidate.attributions
    assert candidate.phone is None and candidate.website is None
    assert transport.calls == 1 and batch.truncated and batch.has_next_page
    assert "synthetic-primary" not in repr(candidate) and "OPERATIONAL" not in repr(candidate)
    assert "Synthetic Restricted Name" not in repr(batch)
    assert "synthetic-token" not in batch.model_dump_json()


@pytest.mark.parametrize("updates", [{"max_pages": 2}, {"max_records": 21}, {"queries": ["ready mix concrete", "cement grinding plant"]},
    {"queries": ["restaurant"]}, {"country_code": "SG"}, {"region": "Singapore"}, {"geo_mode": "bias"}])
def test_validation_profile_rejects_scope_expansion(updates):
    with pytest.raises(ValidationError):
        request(**updates)


def test_missing_memory_fields_remain_unknown(monkeypatch):
    monkeypatch.setenv("GOOGLE_MAPS_API_KEY", "synthetic-pro-key")
    class Transport:
        def request(self, *args, **kwargs):
            return {"places": [{"id": "synthetic-id"}]}
    candidate = GooglePlaces(Transport()).search(request()).candidates[0]
    assert candidate.primary_type is None and candidate.business_status is None
    assert candidate.company_name is None and candidate.taxonomy == []


def test_bad_memory_field_is_an_invalid_record(monkeypatch):
    monkeypatch.setenv("GOOGLE_MAPS_API_KEY", "synthetic-pro-key")
    class Transport:
        def request(self, *args, **kwargs):
            return {"places": [{"id": "bad", "primaryType": {"untrusted": "content"}}, {"id": "good"}]}
    batch = GooglePlaces(Transport()).search(request())
    assert batch.invalid == 1 and len(batch.candidates) == 1


def test_pro_usage_three_attempts_and_budget_gate(tmp_path):
    from verdantrock_leads.multi_source.usage import UsageLedger
    from verdantrock_leads.multi_source.config import Limits
    ledger = UsageLedger(tmp_path / "synthetic.sqlite3")
    limits = Limits(max_requests_per_run=3, monthly_budget_usd="0.096", min_interval_seconds=0)
    for _ in range(3):
        ledger.reserve("google_places", "test", "search", "text_search_pro", 32000, limits)
    assert ledger.summary("google_places")["estimated_usd"] == 0.096
    with pytest.raises(ProviderError, match="run_quota"):
        ledger.reserve("google_places", "test", "search", "text_search_pro", 32000, limits)
    with pytest.raises(ProviderError, match="monthly_budget"):
        ledger.reserve("google_places", "other", "search", "text_search_pro", 32000, limits)
    assert ledger.summary()["requests"] == 3


def test_pro_error_stops_after_one_attempt(tmp_path, monkeypatch):
    from verdantrock_leads.multi_source.http import Transport
    from verdantrock_leads.multi_source.usage import UsageLedger
    from verdantrock_leads.multi_source.config import Limits
    monkeypatch.setenv("GOOGLE_MAPS_API_KEY", "synthetic-pro-key")
    class Response:
        status_code = 403
        headers = {}
        def iter_content(self, **kwargs):
            yield b'{"error":{"status":"PERMISSION_DENIED","details":[{"@type":"type.googleapis.com/google.rpc.ErrorInfo","reason":"SERVICE_DISABLED","domain":"googleapis.com"}]}}'
        def close(self):
            pass
    class Session:
        calls = 0
        def request(self, *args, **kwargs):
            self.calls += 1
            return Response()
    session = Session()
    transport = Transport(UsageLedger(tmp_path / "synthetic.sqlite3"), "google_places", "test", Limits(retries=0),
                          "test", session=session, sleeper=lambda _: None)
    batch = GooglePlaces(transport).search(request())
    assert session.calls == 1 and batch.error_code == "api_service_disabled"
    assert batch.error_diagnostics["error_info"][0]["reason"] == "SERVICE_DISABLED"


def test_pro_profile_rejects_retrying_transport_before_network(monkeypatch):
    from verdantrock_leads.multi_source.config import Limits
    monkeypatch.setenv("GOOGLE_MAPS_API_KEY", "synthetic-pro-key")
    class Transport:
        limits = Limits(retries=1)
        def request(self, *args, **kwargs):
            pytest.fail("No request may be sent with retries enabled")
    with pytest.raises(ProviderError, match="adapter_configuration_error"):
        GooglePlaces(Transport()).search(request())


def test_pro_invalid_pagination_is_rejected_even_at_record_cap(monkeypatch):
    monkeypatch.setenv("GOOGLE_MAPS_API_KEY", "synthetic-pro-key")
    class Transport:
        def request(self, *args, **kwargs):
            return {"places": [{"id": "id-" + str(i)} for i in range(20)], "nextPageToken": {"untrusted": "content"}}
    with pytest.raises(ProviderError, match="pagination_token_invalid"):
        GooglePlaces(Transport()).search(request())


def test_pro_content_never_reaches_storage_or_logs(tmp_path, monkeypatch):
    from verdantrock_leads.config import load_config
    from verdantrock_leads.multi_source.config import load_provider_config
    from verdantrock_leads.multi_source.service import migrate, search_source
    from verdantrock_leads.multi_source.policy import allowed, require_comparison, PolicyError
    config = load_config(ROOT / "config")
    db = tmp_path / "synthetic.sqlite3"
    config.app.database_url = f"sqlite:///{db.as_posix()}"
    config.app.log_dir = str(tmp_path / "logs")
    migrate(config)
    providers = load_provider_config(ROOT / "config")
    with sqlite3.connect(db) as con:
        con.execute("INSERT INTO provider_identifiers VALUES ('google_places','prior-id','prior','prior')")
    monkeypatch.setenv("GOOGLE_MAPS_API_KEY", "synthetic-pro-key")
    secret = "SYNTHETIC_RESTRICTED_CONTENT"
    class Transport:
        def request(self, *args, **kwargs):
            return {"places": [{"id": "new-id", "displayName": {"text": secret}, "types": [secret],
                "primaryType": secret, "businessStatus": secret, "attributions": [{"provider": secret}]}]}
    # Decode the in-memory protocol fixture first. The legacy service no longer
    # accepts an actual online adapter, even when its transport was mocked.
    batch = GooglePlaces(Transport()).search(request())
    class RecordedBatch:
        def search(self, _request): return batch
    result = search_source(config, providers, "google_places", request(), adapter=RecordedBatch(), enable_once=True)
    assert result["permitted_ids_saved"] == 1 and result["industry_candidates"] is None
    assert secret not in json.dumps(result) and secret.encode() not in db.read_bytes()
    assert all(secret not in p.read_text() for p in (tmp_path / "logs").glob("*.json"))
    with sqlite3.connect(db) as con:
        assert con.execute("SELECT source_record_id FROM provider_identifiers ORDER BY source_record_id").fetchall() == [("new-id",), ("prior-id",)]
        assert con.execute("SELECT count(*) FROM companies").fetchone()[0] == 0
    for field in ("primary_type", "business_status", "company_name", "taxonomy", "attributions"):
        for destination in ("central", "csv", "log"):
            assert not allowed("google_places", field, destination, {"google_places": {destination: ["*"]}})
    with pytest.raises(PolicyError):
        require_comparison({"google_places", "overture"})


def test_readonly_preflight_retains_history_and_checks_budget(tmp_path, monkeypatch):
    from verdantrock_leads.multi_source.google_validation import load_validation_plan, preflight
    from verdantrock_leads.multi_source.config import load_provider_config
    from verdantrock_leads.multi_source.usage import UsageLedger
    plan = load_validation_plan(ROOT / "config")
    providers = load_provider_config(ROOT / "config")
    db = tmp_path / "synthetic.sqlite3"
    osm = tmp_path / "synthetic_osm.sqlite3"
    ledger = UsageLedger(db)
    ledger.reserve("google_places", "old", "search", "text_search_pro", 32000, providers.limits["google_places"])
    with sqlite3.connect(db) as con:
        con.execute("CREATE TABLE provider_identifiers(provider TEXT,source_record_id TEXT)")
        con.execute("INSERT INTO provider_identifiers VALUES ('google_places','old-id')")
    with sqlite3.connect(osm) as con:
        con.execute("CREATE TABLE osm_records(id TEXT)")
    env = tmp_path / ".env"
    env.write_text("GOOGLE_MAPS_API_KEY=" + "AIza" + "a" * 35)
    monkeypatch.delenv("GOOGLE_MAPS_API_KEY", raising=False)
    def blocked(*args, **kwargs):
        raise AssertionError("Offline preflight must not send network requests")
    monkeypatch.setattr("requests.sessions.Session.send", blocked)
    before = [hashlib.sha256(p.read_bytes()).digest() for p in (db, osm, env)]
    result = preflight(plan, providers, db, osm, (101.6, 3, 101.8, 3.2), dotenv_path=env)
    assert result["real_requests"] == 0 and result["authorization_obtained"] is False
    assert result["planned_cost_usd"] == "0.096" and result["monthly_remaining_usd"] == "0.968"
    assert result["google_ids_retained"] == 1 and result["checks_passed"]
    assert result["credential"]["source"] == "project_dotenv"
    assert len(result["prepared_requests"]) == 3
    assert before == [hashlib.sha256(p.read_bytes()).digest() for p in (db, osm, env)]
    now = datetime.now(timezone.utc).isoformat()
    with sqlite3.connect(db) as con:
        con.execute("INSERT INTO provider_usage(provider,run_id,created_at,operation,sku,cost_microusd,status) VALUES ('google_places','spent',?,'search','text_search_pro',900000,'ok')", (now,))
    assert not preflight(plan, providers, db, osm, (101.6, 3, 101.8, 3.2), dotenv_path=env)["checks_passed"]


def test_validation_config_rejects_duplicate_or_extra_queries():
    from verdantrock_leads.multi_source.google_validation import load_validation_plan, ValidationPlan
    data = load_validation_plan(ROOT / "config").model_dump()
    for updates in ({"queries": ["ready mix concrete"] * 3}, {"max_pages": 2}, {"allow_details": True}, {"country_code": "SG"}):
        with pytest.raises(ValidationError):
            ValidationPlan.model_validate(data | updates)
