"""Read-only Pro validation planning: no HTTP send, quota reservation or writes."""
from datetime import datetime, timezone
from decimal import Decimal
import json
import os
from pathlib import Path
import re
import sqlite3
from typing import Literal

from dotenv import dotenv_values
from pydantic import BaseModel, ConfigDict, Field, model_validator
import requests
import yaml

from ..environment import DEFAULT_ENV_PATH, read_credential
from .config import ProviderConfig
from .google_places import GooglePlaces, field_mask
from .policy import allowed
from .types import PRO_VALIDATION_QUERIES, SearchRequest, ProviderError


class ValidationPlan(BaseModel):
    """Explicitly bounded to the three queries approved for offline preparation."""
    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)
    country_code: Literal["MY"] = "MY"
    region: Literal["Kuala Lumpur"] = "Kuala Lumpur"
    language: Literal["en"] = "en"
    queries: list[str] = Field(min_length=3, max_length=3)
    profile: Literal["pro_validation"] = "pro_validation"
    page_size: Literal[20] = 20
    max_pages: Literal[1] = 1
    max_records: Literal[20] = 20
    max_requests: Literal[3] = 3
    retries: Literal[0] = 0
    allow_details: Literal[False] = False
    boundary_source: Literal["task3_2_final_authorization"] = "task3_2_final_authorization"

    @model_validator(mode="after")
    def fixed_queries(self):
        if len(set(self.queries)) != 3 or set(self.queries) != set(PRO_VALIDATION_QUERIES):
            raise ValueError("Only the three approved validation queries are allowed")
        return self

    def requests(self, bbox: tuple[float, float, float, float]) -> list[SearchRequest]:
        """Each future keyword has its own one-page request/run, never a batch query."""
        return [SearchRequest(country_code=self.country_code, region=self.region, language=self.language,
            bbox=bbox, queries=[query], profile=self.profile, page_size=self.page_size,
            max_pages=self.max_pages, max_records=self.max_records) for query in self.queries]


def load_validation_plan(directory: str | Path) -> ValidationPlan:
    path = Path(directory) / "google_validation.yaml"
    return ValidationPlan.model_validate(yaml.safe_load(path.read_text(encoding="utf-8")))


def _readonly(path: Path) -> sqlite3.Connection:
    return sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)


def pinned_bbox(database: Path) -> tuple[float, float, float, float]:
    """Use only the successful Task 3.2 authorisation/evidence, never fetch a boundary."""
    folder = database.parent / "diagnostics"
    auth = json.loads((folder / "task3_2_final_real_authorization.json").read_text(encoding="utf-8"))
    evidence = json.loads((folder / "task3_2_final_real_evidence.json").read_text(encoding="utf-8"))
    if (not evidence.get("connectivity_passed") or evidence.get("observed_response", {}).get("http_status") != 200
        or evidence.get("diagnostic_task_id") != auth.get("diagnostic_task_id")
        or auth.get("text_query") != "ready mix concrete Kuala Lumpur"):
        raise ProviderError("adapter_configuration_error")
    return SearchRequest(country_code="MY", region="Kuala Lumpur", bbox=auth["bbox"],
                         queries=["ready mix concrete"]).bbox


def preflight(plan: ValidationPlan, providers: ProviderConfig, database: Path, osm_database: Path,
              bbox: tuple[float, float, float, float], *, dotenv_path: Path | None = None) -> dict:
    """Inspect actual credentials in memory and prepare headers without sending them.

    Only safe booleans, user-defined query parameters and own usage statistics are
    returned. No credential fragments/digests or Google company content are output.
    """
    spec, limits = providers.providers["google_places"], providers.limits["google_places"]
    variable = spec.options.get("api_key_env", "GOOGLE_MAPS_API_KEY")
    process = os.getenv(variable)
    env_path = dotenv_path if dotenv_path is not None else DEFAULT_ENV_PATH
    file_value = dotenv_values(env_path, encoding="utf-8-sig", interpolate=False).get(variable)
    key = read_credential(variable, env_path)
    conflict = process is not None and file_value is not None and process.strip() != file_value.strip()
    key_ok = bool(key) and re.fullmatch(r"AIza[A-Za-z0-9_-]{35}", key) is not None
    credential = {"source": "process_environment" if process is not None else "project_dotenv",
        "process_variable_present": process is not None, "dotenv_variable_present": file_value is not None,
        "process_overrides_dotenv": process is not None and file_value is not None,
        "conflicting_values": conflict, "nonempty": bool(key), "common_format_heuristic_passed": key_ok,
        "cloud_authentication_tested_this_stage": False}
    now = datetime.now(timezone.utc).isoformat()
    with _readonly(database) as con:
        integrity = con.execute("PRAGMA integrity_check").fetchone()[0]
        spent = con.execute("SELECT coalesce(sum(cost_microusd),0) FROM provider_usage WHERE provider='google_places' AND substr(created_at,1,7)=?", (now[:7],)).fetchone()[0]
        daily = con.execute("SELECT count(*) FROM provider_usage WHERE provider='google_places' AND substr(created_at,1,10)=?", (now[:10],)).fetchone()[0]
        historical = con.execute("SELECT count(*) FROM provider_usage WHERE provider='google_places'").fetchone()[0]
        ids = con.execute("SELECT count(*) FROM provider_identifiers WHERE provider='google_places'").fetchone()[0]
    with _readonly(osm_database) as con:
        osm_integrity = con.execute("PRAGMA integrity_check").fetchone()[0]
    mask, sku, price = field_mask("search", plan.profile)
    planned = Decimal(price * plan.max_requests) / 1000000
    remaining = limits.monthly_budget_usd - Decimal(spent) / 1000000
    daily_remaining = max(0, limits.max_requests_per_day - daily)
    policy_ok = (allowed("google_places", "source_record_id", "identifiers", providers.field_policies)
        and all(not allowed("google_places", field, destination, providers.field_policies)
            for field in ("company_name", "taxonomy", "primary_type", "business_status", "attributions")
            for destination in ("central", "csv", "log")))
    prepared_requests = []

    class PrepareOnly:
        """This object has no session or HTTP method; prepare() does not send."""
        def request(self, method, url, **kwargs):
            prepared = requests.Request(method, url, headers=kwargs["headers"], json=kwargs["json"]).prepare()
            body = json.loads(prepared.body)
            prepared_requests.append({"method": prepared.method, "url": prepared.url,
                "field_mask": prepared.headers.get("X-Goog-FieldMask"),
                "content_type": prepared.headers.get("Content-Type"),
                "authentication_header_matches_loaded_key": prepared.headers.get("X-Goog-Api-Key") == key,
                "json": body, "initial_page_only": "pageToken" not in body})
            return {}  # Local empty fixture, never a real connectivity result.

    if key_ok and not conflict:
        adapter = GooglePlaces(PrepareOnly(), spec.options, dotenv_path=env_path)
        for request in plan.requests(bbox):
            adapter.search(request)
    checks_passed = (key_ok and not conflict and variable == "GOOGLE_MAPS_API_KEY"
        and integrity == osm_integrity == "ok" and policy_ok and remaining >= planned
        and daily_remaining >= plan.max_requests and limits.max_requests_per_run >= plan.max_requests
        and limits.retries == 0 and len(prepared_requests) == plan.max_requests
        and all(p["authentication_header_matches_loaded_key"] for p in prepared_requests))
    return {"stage": "offline_preflight", "authorization_obtained": False, "real_requests": 0,
        "checks_passed": checks_passed, "status": "awaiting_authorization" if checks_passed else "blocked_offline",
        "credential": credential, "field_mask": mask, "sku": sku,
        "price_checked": "2026-10-11", "price_basis": "first_paid_tier_no_free_cap_assumed",
        "cost_per_request_usd": str(Decimal(price) / 1000000), "planned_cost_usd": str(planned),
        "monthly_budget_usd": str(limits.monthly_budget_usd), "monthly_reserved_usd": str(Decimal(spent)/1000000),
        "monthly_remaining_usd": str(remaining), "remaining_after_plan_usd": str(remaining-planned),
        "daily_attempts_utc": daily, "daily_remaining_requests": daily_remaining,
        "configured_per_run_limit": limits.max_requests_per_run, "max_planned_requests": plan.max_requests,
        "future_per_keyword_request_limit": 1, "retries": 0, "details_allowed": False,
        "historical_google_attempts": historical, "google_ids_retained": ids,
        "database_integrity": integrity, "osm_database_integrity": osm_integrity,
        "google_content_storage_blocked": policy_ok, "google_crm_derivative_analysis": "not_performed",
        "live_display_status": "not_performed_cli_emits_no_google_content",
        "prepared_requests": prepared_requests}
