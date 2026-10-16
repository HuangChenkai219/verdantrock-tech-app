"""Offline-only request audit. This script has no real-call execution option."""
import json
import os
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

import requests
from verdantrock_leads.environment import read_credential
from verdantrock_leads.multi_source.config import Limits, load_provider_config
from verdantrock_leads.multi_source.google_places import GooglePlaces
from verdantrock_leads.multi_source.http import Transport
from verdantrock_leads.multi_source.types import SearchRequest

ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    """Prepare real serialized request locally; report only selected safe fields."""
    providers = load_provider_config(ROOT / "config")
    variable = providers.providers["google_places"].options["api_key_env"]
    key = read_credential(variable)
    previous = json.loads((ROOT / "data/diagnostics/task3_1_real_evidence.json").read_text(encoding="utf-8"))
    prepared_audit = {}

    class MemoryLedger:
        # Explicitly synthetic: no writes to the production request ledger.
        def reserve(self, *args):
            return 1
        def wait_seconds(self, *args):
            return 0
        def finish(self, *args):
            pass

    class OfflineSession:
        def request(self, method, url, **kwargs):
            prepared = requests.Request(method, url, headers=kwargs["headers"], json=kwargs["json"]).prepare()
            pairs = json.loads(prepared.body, object_pairs_hook=lambda items: items)
            body = json.loads(prepared.body)
            def has_null(value):
                if isinstance(value, dict):
                    return any(has_null(item) for item in value.values())
                return value is None
            # Headers are never exported as a dictionary; credential stays in memory.
            prepared_audit.update(method=prepared.method, url=prepared.url, content_type=prepared.headers.get("Content-Type"),
                field_mask=prepared.headers.get("X-Goog-FieldMask"), api_key_header_present=bool(prepared.headers.get("X-Goog-Api-Key")),
                serialized_json=body, duplicate_top_level_fields=len(pairs) != len({name for name, _ in pairs}),
                unexpected_null=has_null(body))
            class Response:
                status_code = 200
                def iter_content(self, **kwargs):
                    yield b'{"places":[]}'
                def close(self):
                    pass
            return Response()

    def blocked(*args, **kwargs):
        raise RuntimeError("network_forbidden_in_offline_audit")

    # Use a synthetic key in the prepared fixture; inspect actual availability only.
    with patch.dict(os.environ, {variable: "offline-synthetic-key"}), patch.object(requests.sessions.Session, "send", blocked):
        transport = Transport(MemoryLedger(), "google_places", "offline", Limits(retries=0, max_requests_per_run=1),
                              "offline audit", session=OfflineSession(), sleeper=lambda _: None)
        GooglePlaces(transport, providers.providers["google_places"].options).search(SearchRequest(
            country_code="MY", region="Kuala Lumpur", bbox=previous["bbox"], queries=["ready mix concrete"],
            language="en", page_size=20, max_pages=1, max_records=20, profile="verification"))
    evidence = {"diagnostic_task_id": str(uuid4()), "stage": "offline_only", "new_real_call_authorization": False,
                "real_google_requests": 0, "real_google_cost_increment_usd": 0,
                "key_variable": variable, "key_configured": bool(key),
                "credential_source": "process_environment" if variable in os.environ else "project_dotenv",
                "key_header_characters_safe": bool(key) and all(32 <= ord(character) <= 126 for character in key),
                "prepared_request_fixture": prepared_audit,
                "monthly_budget_usd": str(providers.limits["google_places"].monthly_budget_usd),
                "task3_1_marker_preserved": (ROOT / "data/diagnostics/task3_1_request_claimed.json").exists(),
                "previous_real_response": {"http_status": 400, "error_code": previous["result"]["error_code"],
                                           "root_cause": "unknown", "error_body_retained": False},
                "warning": "Prepared request uses a synthetic key; no HTTP was sent. Cloud authentication remains unverified."}
    output = ROOT / "data/diagnostics" / ("task3_2_offline_" + evidence["diagnostic_task_id"] + ".json")
    with output.open("x", encoding="utf-8") as handle:
        json.dump(evidence, handle, ensure_ascii=True, indent=2)
    print(json.dumps({"output": str(output), **evidence}, ensure_ascii=True, indent=2))
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception:
        print(json.dumps({"stage": "offline_only", "real_google_requests": 0, "error_code": "offline_audit_failed"}))
        raise SystemExit(2) from None
