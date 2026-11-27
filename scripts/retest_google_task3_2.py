"""Execute only the user's explicitly authorised single IDs-only Task 3.2 trial."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import sqlite3
from unittest.mock import patch
from uuid import uuid4

from verdantrock_leads.config import load_config
from verdantrock_leads.environment import read_credential
from verdantrock_leads.multi_source.config import load_provider_config
from verdantrock_leads.multi_source.google_places import GooglePlaces, field_mask
from verdantrock_leads.multi_source.service import database_path, search_source
from verdantrock_leads.multi_source.types import ProviderError, SearchRequest
from verdantrock_leads.multi_source.usage import UsageLedger
from validate_google_task3_1 import independent_snapshot

ROOT = Path(__file__).resolve().parents[1]
AUTHORIZATION = ROOT / "data/diagnostics/task3_2_real_authorization.json"
EVIDENCE = ROOT / "data/diagnostics/task3_2_real_evidence.json"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--execute-authorized-once", action="store_true")
    args = parser.parse_args()
    from verdantrock_leads.multi_source.types import ProviderError
    if args.execute_authorized_once:raise ProviderError('worker_execution_required')
    config = load_config(ROOT / "config")
    # Resolve output paths explicitly; do not depend on the caller's current directory.
    config.app.database_url = f"sqlite:///{ROOT.joinpath('data/leads.sqlite3').as_posix()}"
    config.app.log_dir = str(ROOT / "logs")
    providers = load_provider_config(ROOT / "config")
    previous = json.loads((ROOT / "data/diagnostics/task3_1_real_evidence.json").read_text(encoding="utf-8"))
    request = SearchRequest(country_code="MY", region="Kuala Lumpur", bbox=previous["bbox"],
        queries=["ready mix concrete"], language="en", page_size=20, profile="ids", max_pages=1, max_records=20)
    mask, sku, cost = field_mask("search", request.profile)
    variable = providers.providers["google_places"].options["api_key_env"]
    if not args.execute_authorized_once:
        print(json.dumps({"stage":"offline_preflight", "key_configured":bool(read_credential(variable)),
            "field_mask":mask, "max_requests":1, "retries":0, "estimated_usd":cost/1000000,
            "already_claimed":AUTHORIZATION.exists(), "real_google_requests":0}))
        return 0
    if AUTHORIZATION.exists() or EVIDENCE.exists():
        print(json.dumps({"status":"stopped", "error_code":"authorized_trial_already_claimed", "new_requests":0}))
        return 2
    if not read_credential(variable):
        raise ProviderError("missing_api_key")
    limits = providers.limits["google_places"]
    limits.max_requests_per_run, limits.retries = 1, 0
    path = database_path(config)
    osm_path = ROOT / "data/osm_leads.sqlite3"
    before, osm_before = independent_snapshot(path), independent_snapshot(osm_path)
    protected = [ROOT / ".env", ROOT / "config/providers.yaml", ROOT / "config/provider_limits.yaml",
                 ROOT / "data/diagnostics/task3_1_request_claimed.json", ROOT / "data/diagnostics/task3_1_real_evidence.json"]
    # Digests of .env never leave memory; only unchanged booleans are exported.
    digests = {p:hashlib.sha256(p.read_bytes()).digest() for p in protected}
    diagnostic_id = str(uuid4())
    backup = ROOT / "data/backups" / f"task3_2_pre_retest_{diagnostic_id}.sqlite3"
    backup.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(path) as source, sqlite3.connect(backup) as destination:
        source.backup(destination)
        if destination.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
            raise ProviderError("backup_integrity_failed")
    usage_before = UsageLedger(path, initialize=False).summary("google_places")
    authorized = {"diagnostic_task_id":diagnostic_id,"recorded_at":datetime.now(timezone.utc).isoformat(),
        "authorization_source":"explicit_user_message_in_current_chat", "authorization_obtained":True,
        "text_query":"ready mix concrete Kuala Lumpur", "bbox":request.bbox,"field_mask":mask,
        "max_requests":1,"max_pages":1,"retries":0,"details_allowed":False,
        "monthly_budget_usd":str(limits.monthly_budget_usd),"estimated_usd":cost/1000000,
        "claim_state":"claimed_before_network; do_not_delete_or_reuse"}
    AUTHORIZATION.parent.mkdir(parents=True, exist_ok=True)
    with AUTHORIZATION.open("x", encoding="utf-8") as handle:
        json.dump(authorized, handle, indent=2)

    observed = {"http_status":None,"response_structure_valid":False,"returned_id_count":None,
                "unique_id_count":None,"has_next_page":None}
    class CheckedTransport:
        calls = 0
        def __init__(self, transport):
            self.transport = transport
        def request(self, method, url, **kwargs):
            if self.calls or method != "POST" or url != "https://places.googleapis.com/v1/places:searchText":
                raise ProviderError("run_quota")
            if kwargs.get("headers", {}).get("X-Goog-FieldMask") != "places.id,nextPageToken":
                raise ProviderError("invalid_field_profile")
            self.calls += 1
            try:
                value = self.transport.request(method, url, **kwargs)
            except ProviderError as exc:
                if exc.diagnostics:
                    observed["http_status"] = exc.diagnostics["http_status"]
                raise
            # Transport returns a dict only after an actual HTTP200 and JSON validation.
            observed["http_status"] = 200
            places = value.get("places", [])
            if not isinstance(places, list) or len(places) > 20:
                raise ProviderError("response_format")
            ids = []
            for place in places:
                identity = place.get("id") if isinstance(place, dict) else None
                if not isinstance(identity, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,200}", identity):
                    raise ProviderError("response_format")
                ids.append(identity)
            token = value.get("nextPageToken", "")
            if not isinstance(token, str):
                raise ProviderError("response_format")
            observed.update(response_structure_valid=True, returned_id_count=len(ids),
                            unique_id_count=len(set(ids)), has_next_page=bool(token))
            return value
    def adapter_factory(local, provider, transport):
        if provider != "google_places":
            raise ProviderError("unknown_provider")
        return GooglePlaces(CheckedTransport(transport), local.providers[provider].options)

    with patch("verdantrock_leads.multi_source.service.create_adapter", adapter_factory):
        result = search_source(config, providers, "google_places", request, enable_once=True)
    with sqlite3.connect(path) as con:
        integrity = con.execute("PRAGMA integrity_check").fetchone()[0]
    evidence = {"diagnostic_task_id":diagnostic_id,"finished_at":datetime.now(timezone.utc).isoformat(),
        "authorization_record":str(AUTHORIZATION),"backup":str(backup),"observed_response":observed,"result":result,
        "google_usage_before":usage_before,"google_usage_after":UsageLedger(path,initialize=False).summary("google_places"),
        "independent_data_identical":before==independent_snapshot(path),"osm_data_identical":osm_before==independent_snapshot(osm_path),
        "protected_files_unchanged":all(hashlib.sha256(p.read_bytes()).digest()==v for p,v in digests.items()),
        "database_integrity":integrity,
        "connectivity_passed":observed["http_status"]==200 and observed["response_structure_valid"]}
    with EVIDENCE.open("x", encoding="utf-8") as handle:
        json.dump(evidence, handle, indent=2)
    print(json.dumps(evidence, indent=2))
    return 0 if evidence["connectivity_passed"] else 2


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception:
        print(json.dumps({"status":"stopped","error_code":"local_retest_error","retry_forbidden":AUTHORIZATION.exists()}))
        raise SystemExit(2) from None
