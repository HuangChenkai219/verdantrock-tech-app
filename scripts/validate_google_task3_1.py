"""One authorised real request, with a persistent guard against repeating this trial.

Default invocation is offline preflight. No Google response content is exported.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import sqlite3
from uuid import uuid4

from verdantrock_leads.config import load_config
from verdantrock_leads.environment import read_credential
from verdantrock_leads.multi_source.config import load_provider_config
from verdantrock_leads.multi_source.google_places import field_mask
from verdantrock_leads.multi_source.service import boundary_for, compare_sources, database_path, search_source
from verdantrock_leads.multi_source.types import SearchRequest
from verdantrock_leads.multi_source.usage import UsageLedger

ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = ROOT / "data/diagnostics/task3_1_real_evidence.json"
GUARD = ROOT / "data/diagnostics/task3_1_request_claimed.json"


def independent_snapshot(path: Path) -> dict:
    """Read-only fingerprints of business rows and non-Google provider rows."""
    result = {}
    with sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True) as con:
        tables = [row[0] for row in con.execute("SELECT name FROM sqlite_master WHERE type='table'")]
        for table in tables:
            if table == "sqlite_sequence":
                continue
            quoted = '"' + table.replace('"', '""') + '"'
            where = " WHERE provider!='google_places'" if table in {"provider_runs", "provider_usage", "provider_identifiers"} else ""
            rows = con.execute("SELECT * FROM " + quoted + where).fetchall()
            value = json.dumps(sorted(rows, key=repr), ensure_ascii=True, default=str).encode()
            result[table] = {"rows": len(rows), "sha256": hashlib.sha256(value).hexdigest()}
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--execute-real", action="store_true", help="Authorised single request; cannot repeat this acceptance trial")
    args = parser.parse_args()
    from verdantrock_leads.multi_source.types import ProviderError
    if args.execute_real:raise ProviderError('worker_execution_required')
    os.chdir(ROOT)
    config = load_config(ROOT / "config")
    providers = load_provider_config(ROOT / "config")
    key_present = bool(read_credential("GOOGLE_MAPS_API_KEY"))
    query = providers.keywords["en"][0]
    mask, sku, cost = field_mask("search", "verification")
    preflight = {"key_configured": key_present, "query": query, "field_mask": mask, "sku": sku,
                 "max_requests": 1, "max_pages": 1, "retries": 0, "estimated_usd": cost / 1000000,
                 "monthly_budget_usd": str(providers.limits["google_places"].monthly_budget_usd),
                 "real_execution_requested": args.execute_real, "trial_already_claimed": GUARD.exists()}
    if not args.execute_real:
        print(json.dumps(preflight, indent=2))
        return 0 if key_present else 2
    if not key_present:
        print(json.dumps({"status": "stopped", "error_code": "missing_api_key", "requests": 0}))
        return 2
    if GUARD.exists() or EVIDENCE.exists():
        print(json.dumps({"status": "stopped", "error_code": "acceptance_trial_already_claimed", "requests": 0}))
        return 2
    path = database_path(config)
    # Require an existing pinned boundary; no new geographic download in this trial.
    with sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True) as con:
        if not con.execute("SELECT 1 FROM scan_jobs WHERE country_code='MY' AND region='Kuala Lumpur' AND status='completed'").fetchone():
            print(json.dumps({"status": "stopped", "error_code": "missing_cached_boundary", "requests": 0}))
            return 2
    boundary, _ = boundary_for(config, "MY", "Kuala Lumpur")
    request = SearchRequest(country_code="MY", region="Kuala Lumpur", bbox=boundary.bbox, queries=[query],
                            language="en", profile="verification", max_records=20, max_pages=1)
    limits = providers.limits["google_places"]
    limits.max_requests_per_run, limits.retries = 1, 0
    before = independent_snapshot(path)
    osm_path = Path(providers.providers["osm"].options["database"])
    osm_before = independent_snapshot(osm_path) if osm_path.exists() else None
    google_before = UsageLedger(path, initialize=False).summary("google_places")
    backup = path.parent / "backups" / f"task3_1_pre_validation_{uuid4().hex[:12]}.sqlite3"
    backup.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(path) as source, sqlite3.connect(backup) as destination:
        source.backup(destination)
        if destination.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
            raise RuntimeError("backup_integrity_failed")
    GUARD.parent.mkdir(parents=True, exist_ok=True)
    with GUARD.open("x", encoding="utf-8") as handle:
        json.dump({"claimed_at": datetime.now(timezone.utc).isoformat(), "request_limit": 1}, handle)
    # All HTTP attempts, including failures, reserve shared quota before sending.
    result = search_source(config, providers, "google_places", request, boundary=boundary, enable_once=True)
    comparison = compare_sources(config, providers)
    after = independent_snapshot(path)
    osm_after = independent_snapshot(osm_path) if osm_path.exists() else None
    evidence = {"checked_at": datetime.now(timezone.utc).isoformat(), "preflight": preflight,
                "text_query": query + " Kuala Lumpur", "bbox": boundary.bbox,
                "boundary_id": boundary.boundary_id, "boundary_url": boundary.source_url,
                "boundary_license": boundary.license, "backup": str(backup), "result": result,
                "google_usage_before": google_before, "google_usage_after": UsageLedger(path, initialize=False).summary("google_places"),
                "independent_data_identical": before == after, "osm_data_identical": osm_before == osm_after,
                "independent_tables": before,
                "source_comparison": {key: comparison[key] for key in ("osm_vs_retained_overture_enterprises", "google_entity_comparison", "coverage_warning")}}
    with EVIDENCE.open("x", encoding="utf-8") as handle:
        json.dump(evidence, handle, ensure_ascii=False, indent=2)
    print(json.dumps(evidence, ensure_ascii=True, indent=2))
    return 0 if result["data_available"] and before == after and osm_before == osm_after and result["requests"] == 1 else 2


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception:
        # Never display arbitrary exceptions containing credentials or source contents.
        print(json.dumps({"status": "failed", "error_code": "local_validation_error", "retry_forbidden": GUARD.exists()}))
        raise SystemExit(2) from None
