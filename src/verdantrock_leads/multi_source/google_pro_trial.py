"""Bounded Task 3.3 authorisation guard and safe Pro response observations."""
from datetime import datetime, timezone
from decimal import Decimal
import json
from pathlib import Path
import re
from typing import Callable
from uuid import uuid4

from .google_places import field_mask
from .google_validation import ValidationPlan
from .types import ProviderError, SearchRequest, PRO_VALIDATION_QUERIES


class CheckedProTransport:
    """Allow only this request once; observations never contain source contents."""
    def __init__(self, transport, request: SearchRequest, observed: dict):
        self.transport, self.request_data, self.observed = transport, request, observed
        self.calls = 0
        self.limits = getattr(transport, "limits", None)

    def request(self, method: str, url: str, **kwargs) -> dict:
        if self.calls:
            raise ProviderError("run_quota")
        mask, sku, cost = field_mask("search", "pro_validation")
        w, s, e, n = self.request_data.bbox
        expected = {"textQuery": self.request_data.queries[0] + " Kuala Lumpur", "languageCode": "en",
            "regionCode": "MY", "pageSize": 20,
            "locationRestriction": {"rectangle": {"low": {"latitude": s, "longitude": w},
                                                   "high": {"latitude": n, "longitude": e}}}}
        if (method != "POST" or url != "https://places.googleapis.com/v1/places:searchText"
            or kwargs.get("headers", {}).get("X-Goog-FieldMask") != mask or kwargs.get("json") != expected
            or kwargs.get("operation") != "search" or kwargs.get("sku") != sku or kwargs.get("cost") != cost):
            raise ProviderError("adapter_configuration_error")
        self.calls += 1
        try:
            value = self.transport.request(method, url, **kwargs)
        except ProviderError as exc:
            if exc.diagnostics:
                self.observed["http_status"] = exc.diagnostics["http_status"]
            raise
        self.observed["http_status"] = 200  # Existing Transport only returns on 200 + valid JSON.
        places = value.get("places", [])
        if not isinstance(places, list) or len(places) > 20:
            raise ProviderError("response_format")
        identities = []
        for place in places:
            if not isinstance(place, dict):
                raise ProviderError("response_format")
            identity = place.get("id")
            if not isinstance(identity, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,200}", identity):
                raise ProviderError("response_format")
            if "displayName" in place and (not isinstance(place["displayName"], dict)
                or not isinstance(place["displayName"].get("text", ""), str)):
                raise ProviderError("response_format")
            if "types" in place and (not isinstance(place["types"], list)
                or any(not isinstance(t, str) for t in place["types"])):
                raise ProviderError("response_format")
            if any(field in place and not isinstance(place[field], str) for field in ("primaryType", "businessStatus")):
                raise ProviderError("response_format")
            if "attributions" in place and (not isinstance(place["attributions"], list)
                or any(not isinstance(a, dict) for a in place["attributions"])):
                raise ProviderError("response_format")
            identities.append(identity)
        token = value.get("nextPageToken", "")
        if not isinstance(token, str):
            raise ProviderError("response_format")
        self.observed.update(response_structure_valid=True, returned_id_count=len(identities),
            unique_id_count=len(set(identities)), has_next_page=bool(token),
            page_size_reached=len(places) == 20, first_page_only=True)
        return value


def _exclusive_json(path: Path, value: dict) -> None:
    with path.open("x", encoding="utf-8") as handle:
        json.dump(value, handle, indent=2)


def execute_batch(plan: ValidationPlan, bbox: tuple[float, float, float, float], folder: Path,
                  check: Callable[[int], dict], run: Callable[[SearchRequest, dict], dict]) -> dict:
    """Consume this explicit authorisation once; stop at the first failed call.

    Callers must supply the production atomic usage ledger transport. Tests supply
    synthetic callbacks. No retry/resume option exists; historical guards survive.
    """
    folder.mkdir(parents=True, exist_ok=True)
    guard = folder / "task3_3_pro_batch_authorization.json"
    if guard.exists():
        raise ProviderError("run_quota")
    # Do not let an edited YAML change the authorised order or scope.
    if tuple(plan.queries) != PRO_VALIDATION_QUERIES:
        raise ProviderError("adapter_configuration_error")
    batch_id = str(uuid4())
    mask = field_mask("search", "pro_validation")[0]
    _exclusive_json(guard, {"batch_id": batch_id, "recorded_at": datetime.now(timezone.utc).isoformat(),
        "authorization_source": "explicit_user_message_task3_3_pro_real_acceptance",
        "max_requests": 3, "max_cost_usd": "0.096", "monthly_budget_not_increased": True,
        "queries": [q + " Kuala Lumpur" for q in plan.queries], "bbox": bbox, "field_mask": mask,
        "pages_per_keyword": 1, "retries": 0, "details_allowed": False,
        "claim_state": "claimed_before_network_do_not_delete_or_reuse"})
    results, attempts, reserved = [], 0, Decimal(0)
    error_code = None
    for index, request in enumerate(plan.requests(bbox)):
        if attempts >= 3 or reserved + Decimal("0.032") > Decimal("0.096"):
            error_code = "run_quota"
            break
        try:
            budget = check(index)  # Fresh per-request check; Transport reserves atomically too.
        except Exception:
            budget = {"allowed": False, "error_code": "source_processing_error"}
        if not budget.get("allowed") or budget.get("cost_microusd") != 32000:
            error_code = ProviderError(budget.get("error_code", "invalid_price")).code
            break
        task_id = str(uuid4())
        authorization = {"batch_id": batch_id, "diagnostic_task_id": task_id,
            "recorded_at": datetime.now(timezone.utc).isoformat(), "authorization_obtained": True,
            "authorization_source": "explicit_user_message_task3_3_pro_real_acceptance",
            "text_query": request.queries[0] + " Kuala Lumpur", "bbox": bbox, "field_mask": mask,
            "max_requests": 1, "max_pages": 1, "retries": 0, "details_allowed": False,
            "estimated_usd": "0.032", "quota_check": budget}
        _exclusive_json(folder / f"task3_3_pro_{task_id}_authorization.json", authorization)
        try:
            result = run(request, authorization)
        except Exception:
            # The runner's ledger/evidence must be checked locally if interrupted;
            # never use an unknown outcome as permission to try another keyword.
            result = {"requests": 0, "estimated_usd": 0, "error_code": "source_processing_error",
                      "http_status": None, "attempt_count_requires_ledger_check": True}
        result = {"diagnostic_task_id": task_id, "text_query": authorization["text_query"], **result}
        _exclusive_json(folder / f"task3_3_pro_{task_id}_evidence.json", result)
        results.append(result)
        attempts += result["requests"]
        reserved += Decimal(str(result["estimated_usd"]))
        if (result.get("error_code") or result.get("http_status") != 200
            or not result.get("response_structure_valid") or result["requests"] != 1):
            error_code = result.get("error_code") or "response_format"
            break
    final = {"batch_id": batch_id, "finished_at": datetime.now(timezone.utc).isoformat(),
        "requests": attempts, "estimated_usd": float(reserved), "results": results,
        "error_code": error_code, "stopped_on_error": bool(error_code),
        "all_requests_passed": not error_code and len(results) == 3,
        "remaining_keywords_not_executed": 3 - len(results),
        "retry_forbidden": True}
    _exclusive_json(folder / "task3_3_pro_batch_evidence.json", final)
    return final
