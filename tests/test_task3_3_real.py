"""Synthetic Pro execution and browser fixtures; never send real HTTP."""
from pathlib import Path
import sqlite3
from urllib.parse import parse_qs, urlparse

import pytest

from verdantrock_leads.multi_source.types import ProviderError, SearchRequest

ROOT = Path(__file__).resolve().parents[1]


def synthetic_db(path):
    with sqlite3.connect(path) as con:
        con.execute("CREATE TABLE provider_identifiers(provider TEXT, source_record_id TEXT)")
        con.execute("INSERT INTO provider_identifiers VALUES ('google_places','saved-id')")


def test_maps_link_requires_saved_id_and_official_parameters(tmp_path, monkeypatch):
    from verdantrock_leads.multi_source.google_maps_link import open_saved_place, saved_ids
    db = tmp_path / "synthetic.sqlite3"
    synthetic_db(db)
    opened = []
    monkeypatch.setattr("webbrowser.open_new_tab", lambda url: opened.append(url) or True)
    assert saved_ids(db, limit=20) == ["saved-id"]
    result = open_saved_place(db, "saved-id", url_only=True)
    assert opened == []
    url = urlparse(result["url"])
    assert url.scheme == "https" and url.netloc == "www.google.com"
    assert url.path == "/maps/search/"
    assert parse_qs(url.query) == {"api": ["1"], "query": ["Google Maps"], "query_place_id": ["saved-id"]}
    assert open_saved_place(db, "saved-id")["browser_open_requested"] is True
    assert opened == [result["url"]]
    with pytest.raises(ProviderError, match="invalid_place_id"):
        open_saved_place(db, "not-saved")
    for identity in ("https://evil.invalid", "id\nheader", "id&api=other"):
        with pytest.raises(ProviderError, match="invalid_place_id"):
            open_saved_place(db, identity)
    assert len(opened) == 1


def test_maps_browser_error_never_discloses_exception(tmp_path, monkeypatch):
    from verdantrock_leads.multi_source.google_maps_link import open_saved_place
    db = tmp_path / "synthetic.sqlite3"
    synthetic_db(db)
    def broken(url):
        raise RuntimeError("SYNTHETIC_SENSITIVE_BROWSER_EXCEPTION")
    monkeypatch.setattr("webbrowser.open_new_tab", broken)
    result = open_saved_place(db, "saved-id")
    assert result["browser_open_requested"] is False
    assert "SYNTHETIC_SENSITIVE" not in str(result)


def test_maps_cli_url_only_and_explicit_open(tmp_path, monkeypatch, capsys):
    import json
    from verdantrock_leads.config import load_config
    from verdantrock_leads.cli import main
    db = tmp_path / "synthetic.sqlite3"
    synthetic_db(db)
    config = load_config(ROOT / "config")
    config.app.database_url = f"sqlite:///{db.as_posix()}"
    monkeypatch.setattr("verdantrock_leads.cli.load_config", lambda _: config)
    opened = []
    monkeypatch.setattr("webbrowser.open_new_tab", lambda url: opened.append(url) or True)
    assert main(["sources","google-ids"]) == 0
    assert json.loads(capsys.readouterr().out)["place_ids"] == ["saved-id"]
    assert main(["sources","google-open","--place-id","saved-id","--url-only"]) == 0
    assert json.loads(capsys.readouterr().out)["browser_open_requested"] is False
    assert opened == []
    assert main(["sources","google-open","--place-id","saved-id"]) == 0
    assert json.loads(capsys.readouterr().out)["browser_open_requested"] is True
    assert len(opened) == 1


def test_pro_checked_transport_is_single_call_and_validates_response():
    from verdantrock_leads.multi_source.google_pro_trial import CheckedProTransport
    from verdantrock_leads.multi_source.google_places import field_mask
    request = SearchRequest(country_code="MY", region="Kuala Lumpur", bbox=(101.6,3,101.8,3.2),
        queries=["ready mix concrete"], profile="pro_validation", max_pages=1, max_records=20)
    observed = {}
    class Transport:
        calls = 0
        def request(self, *args, **kwargs):
            self.calls += 1
            return {"places":[{"id":"synthetic-id","displayName":{"text":"SYNTHETIC_CONTENT"},
                "types":["manufacturer"],"primaryType":"manufacturer","businessStatus":"OPERATIONAL"}],
                "nextPageToken":"SYNTHETIC_TOKEN"}
    transport = Transport()
    checked = CheckedProTransport(transport, request, observed)
    kwargs = {"operation":"search","sku":"text_search_pro","cost":32000,
        "headers":{"X-Goog-FieldMask":field_mask("search","pro_validation")[0]},
        "json":{"textQuery":"ready mix concrete Kuala Lumpur","languageCode":"en","regionCode":"MY","pageSize":20,
                "locationRestriction":{"rectangle":{"low":{"latitude":3,"longitude":101.6},"high":{"latitude":3.2,"longitude":101.8}}}}}
    checked.request("POST","https://places.googleapis.com/v1/places:searchText",**kwargs)
    assert observed["http_status"] == 200 and observed["returned_id_count"] == 1
    assert observed["unique_id_count"] == 1 and observed["has_next_page"]
    assert "SYNTHETIC_CONTENT" not in str(observed) and "SYNTHETIC_TOKEN" not in str(observed)
    with pytest.raises(ProviderError,match="run_quota"):
        checked.request("POST","https://places.googleapis.com/v1/places:searchText",**kwargs)
    assert transport.calls == 1


def test_authorized_batch_stops_on_first_failure_and_cannot_reuse_marker(tmp_path):
    from verdantrock_leads.multi_source.google_pro_trial import execute_batch
    from verdantrock_leads.multi_source.google_validation import load_validation_plan
    plan = load_validation_plan(ROOT / "config")
    checks, calls = [], []
    def check(index):
        checks.append(index)
        return {"allowed":True,"cost_microusd":32000}
    def run(request, authorization):
        calls.append((request,authorization))
        return {"requests":1,"estimated_usd":0.032,"error_code":"api_service_disabled","http_status":403}
    result = execute_batch(plan, (101.6,3,101.8,3.2), tmp_path, check, run)
    assert len(calls) == 1 and checks == [0] and result["stopped_on_error"]
    assert result["requests"] == 1 and result["estimated_usd"] == 0.032
    assert len(list(tmp_path.glob("*_authorization.json"))) == 2  # batch + first keyword
    before = {p.name:p.read_bytes() for p in tmp_path.glob("*.json")}
    with pytest.raises(ProviderError,match="run_quota"):
        execute_batch(plan,(101.6,3,101.8,3.2),tmp_path,check,run)
    assert before == {p.name:p.read_bytes() for p in tmp_path.glob("*.json")}


def test_authorized_batch_three_requests_exact_budget_and_independent_ids(tmp_path):
    from verdantrock_leads.multi_source.google_pro_trial import execute_batch
    from verdantrock_leads.multi_source.google_validation import load_validation_plan
    plan = load_validation_plan(ROOT / "config")
    checks, calls = [], []
    def check(index):
        checks.append(index)
        return {"allowed":True,"cost_microusd":32000}
    def run(request, authorization):
        calls.append(authorization)
        return {"requests":1,"estimated_usd":0.032,"error_code":None,"http_status":200,"response_structure_valid":True}
    result = execute_batch(plan,(101.6,3,101.8,3.2),tmp_path,check,run)
    assert checks == [0,1,2] and result["requests"] == 3
    assert result["estimated_usd"] == 0.096
    assert len({a["diagnostic_task_id"] for a in calls}) == 3
    assert result["all_requests_passed"]


def test_authorized_batch_stops_before_request_when_budget_check_fails(tmp_path):
    from verdantrock_leads.multi_source.google_pro_trial import execute_batch
    from verdantrock_leads.multi_source.google_validation import load_validation_plan
    def check(index):
        return {"allowed":False,"error_code":"monthly_budget"}
    def forbidden(*args):
        pytest.fail("No HTTP allowed")
    result = execute_batch(load_validation_plan(ROOT/'config'),(101.6,3,101.8,3.2),tmp_path,check,forbidden)
    assert result["requests"] == 0 and result["error_code"] == "monthly_budget"
