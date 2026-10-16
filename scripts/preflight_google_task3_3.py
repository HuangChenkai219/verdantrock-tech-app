"""Task 3.3 offline evidence only. No real-execution flag or HTTP transport."""
from datetime import datetime, timezone
import hashlib
import json
import logging
from pathlib import Path
import socket
import sqlite3
from uuid import uuid4

import requests
from verdantrock_leads.config import load_config
from verdantrock_leads.multi_source.config import load_provider_config
from verdantrock_leads.multi_source.google_validation import load_validation_plan, pinned_bbox, preflight
from verdantrock_leads.multi_source.service import database_path

ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    """Block all network operations and prove history/production files unchanged."""
    def blocked(*args, **kwargs):
        raise RuntimeError("network_forbidden_in_task33_preflight")
    socket.create_connection = blocked
    socket.socket.connect = blocked
    socket.socket.connect_ex = blocked
    socket.getaddrinfo = blocked
    requests.sessions.Session.send = blocked
    logging.disable(logging.CRITICAL)
    config = load_config(ROOT / "config")
    config.app.database_url = f"sqlite:///{ROOT.joinpath('data/leads.sqlite3').as_posix()}"
    providers = load_provider_config(ROOT / "config")
    db = database_path(config)
    osm = ROOT / providers.providers["osm"].options["database"]
    protected = [db, osm, ROOT / ".env", ROOT / "config/provider_limits.yaml"]
    protected += list((ROOT / "data/diagnostics").glob("*real*json"))
    protected += list((ROOT / "data/diagnostics").glob("*claimed*json"))
    fingerprints = {p: hashlib.sha256(p.read_bytes()).digest() for p in protected}
    result = preflight(load_validation_plan(ROOT / "config"), providers, db, osm, pinned_bbox(db))
    reference = {}
    with sqlite3.connect(db.resolve().as_uri() + "?mode=ro", uri=True) as con:
        reference["overture_company_count"] = con.execute("SELECT count(*) FROM companies").fetchone()[0]
        reference["overture_source_count"] = con.execute("SELECT count(*) FROM source_records WHERE source_provider='overture'").fetchone()[0]
        reference["overture_scores"] = con.execute("SELECT match_score,count(*) FROM companies GROUP BY match_score").fetchall()
        reference["overture_source_licenses"] = con.execute("SELECT source_license,count(*) FROM source_records WHERE source_provider='overture' GROUP BY source_license").fetchall()
        reference["review_action_count"] = con.execute("SELECT count(*) FROM review_actions").fetchone()[0]
        reference["overture_contact_completeness"] = dict(zip(("website", "phone", "email"),
            con.execute("SELECT sum(website IS NOT NULL AND website!=''),sum(phone IS NOT NULL AND phone!=''),sum(email IS NOT NULL AND email!='') FROM companies").fetchone()))
    with sqlite3.connect(osm.resolve().as_uri() + "?mode=ro", uri=True) as con:
        records = [json.loads(row[0]) for row in con.execute("SELECT content_json FROM osm_records")]
        assessments = [json.loads(row[0]) for row in con.execute("SELECT assessment_json FROM osm_assessments")]
        reference["osm_element_count"] = len(records)
        reference["osm_industry_candidate_assessments"] = sum(a.get("status") in {"matched", "review"} for a in assessments)
        reference["osm_contact_completeness"] = {field: sum(bool(r.get(field)) for r in records) for field in ("website", "phone", "email")}
        reference["osm_industry_confirmed"] = con.execute("SELECT count(*) FROM osm_records WHERE industry_review='confirmed'").fetchone()[0]
    unchanged = all(hashlib.sha256(p.read_bytes()).digest() == value for p, value in fingerprints.items())
    evidence = {"diagnostic_task_id": str(uuid4()), "checked_at": datetime.now(timezone.utc).isoformat(),
        "stage": "offline_only", "real_google_requests": 0, "authorization_obtained": False,
        "preflight": result, "independent_reference": reference,
        "protected_database_key_budget_and_history_files_unchanged": unchanged,
        "network_blocked": True}
    output = ROOT / "data/diagnostics" / ("task3_3_preflight_" + evidence["diagnostic_task_id"] + ".json")
    with output.open("x", encoding="utf-8") as handle:
        json.dump(evidence, handle, indent=2)
    print(json.dumps({"output": str(output), **evidence}, indent=2))
    return 0 if result["checks_passed"] and unchanged else 2


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception:
        print(json.dumps({"stage": "offline_only", "real_google_requests": 0, "error_code": "offline_preflight_failed"}))
        raise SystemExit(2) from None
