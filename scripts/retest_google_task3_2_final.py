"""One newly authorised final trial; preserve every earlier acceptance guard."""
import hashlib
import json
import logging
import os
from pathlib import Path
import re
import sys

from dotenv import dotenv_values
from verdantrock_leads.environment import DEFAULT_ENV_PATH, read_credential
from verdantrock_leads.multi_source.config import load_provider_config

import retest_google_task3_2 as trial

ROOT = Path(__file__).resolve().parents[1]
AUTHORIZATION = ROOT / "data/diagnostics/task3_2_final_real_authorization.json"
EVIDENCE = ROOT / "data/diagnostics/task3_2_final_real_evidence.json"
PREFLIGHT = ROOT / "data/diagnostics/task3_2_final_credential_preflight.json"
PRESERVATION = ROOT / "data/diagnostics/task3_2_final_history_preservation.json"


def credential_preflight() -> dict:
    """Return only safe states; credential text and digests never leave memory."""
    providers = load_provider_config(ROOT / "config")
    variable = providers.providers["google_places"].options["api_key_env"]
    process = os.getenv(variable)
    file_value = dotenv_values(DEFAULT_ENV_PATH, encoding="utf-8-sig", interpolate=False).get(variable)
    key = read_credential(variable)
    conflict = process is not None and file_value is not None and process.strip() != file_value.strip()
    shape_ok = bool(key) and re.fullmatch(r"AIza[A-Za-z0-9_-]{35}", key) is not None
    return {
        "stage": "offline_only", "real_http_requests": 0,
        "credential_source": "process_environment" if process is not None else "project_dotenv",
        "process_variable_present": process is not None,
        "dotenv_variable_present": file_value is not None,
        "process_overrides_dotenv": process is not None and file_value is not None,
        "conflicting_credentials": conflict, "key_nonempty": bool(key),
        "common_key_shape_matches_heuristic": shape_ok,
        "variable_is_expected": variable == "GOOGLE_MAPS_API_KEY",
        "user_confirmed_credential_review_or_update": True,
        "offline_checks_pass": shape_ok and not conflict and variable == "GOOGLE_MAPS_API_KEY",
        "cloud_authentication_verified": False,
        "monthly_budget_usd": str(providers.limits["google_places"].monthly_budget_usd),
    }


def main() -> int:
    # Arbitrary parser/library messages must never disclose credential text.
    logging.disable(logging.CRITICAL)
    audit = credential_preflight()
    if "--execute-authorized-once" not in sys.argv:
        print(json.dumps(audit, indent=2))
        return 0 if audit["offline_checks_pass"] else 2
    if AUTHORIZATION.exists() or EVIDENCE.exists() or PREFLIGHT.exists():
        print(json.dumps({"error_code": "final_trial_already_claimed", "new_requests": 0}))
        return 2
    if not audit["offline_checks_pass"]:
        print(json.dumps({"status": "stopped", "new_requests": 0, "credential_check": audit}))
        return 2
    protected = [ROOT / ".env", ROOT / "config/providers.yaml", ROOT / "config/provider_limits.yaml"]
    protected += list((ROOT / "data/diagnostics").glob("*real*json"))
    protected += list((ROOT / "data/diagnostics").glob("*claimed*json"))
    digests = {p: hashlib.sha256(p.read_bytes()).digest() for p in protected}
    PREFLIGHT.parent.mkdir(parents=True, exist_ok=True)
    with PREFLIGHT.open("x", encoding="utf-8") as handle:
        json.dump(audit, handle, indent=2)
    # The existing guarded executor creates a fresh UUID, backup and exclusive
    # authorisation record before sending. Only this newly authorised trial's
    # file destinations change; earlier markers remain fully effective.
    trial.AUTHORIZATION, trial.EVIDENCE = AUTHORIZATION, EVIDENCE
    outcome = trial.main()
    preservation = {
        "historical_markers_and_evidence_unchanged": all(
            hashlib.sha256(p.read_bytes()).digest() == digest for p, digest in digests.items()),
        "new_authorization_record": str(AUTHORIZATION),
        "new_real_evidence": str(EVIDENCE),
    }
    with PRESERVATION.open("x", encoding="utf-8") as handle:
        json.dump(preservation, handle, indent=2)
    print(json.dumps(preservation, indent=2))
    return outcome


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception:
        print(json.dumps({"status": "stopped", "error_code": "local_final_trial_error",
                          "retry_forbidden": PREFLIGHT.exists()}))
        raise SystemExit(2) from None
