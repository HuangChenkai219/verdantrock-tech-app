"""Allowlisted Google error diagnostics, never messages, metadata or content."""
import json
import re

STATUSES = frozenset("CANCELLED UNKNOWN INVALID_ARGUMENT DEADLINE_EXCEEDED NOT_FOUND ALREADY_EXISTS PERMISSION_DENIED RESOURCE_EXHAUSTED FAILED_PRECONDITION ABORTED OUT_OF_RANGE UNIMPLEMENTED INTERNAL UNAVAILABLE DATA_LOSS UNAUTHENTICATED".split())
DOMAINS = frozenset({"googleapis.com", "places.googleapis.com", "serviceusage.googleapis.com"})
# code, category, application-controlled repair hint (never copied from Google text).
REASONS = {
    "API_KEY_INVALID": ("api_key_invalid", "api_key", "check_key_in_correct_project"),
    "SERVICE_DISABLED": ("api_service_disabled", "service_enablement", "enable_places_api_new_in_key_project"),
    "BILLING_DISABLED": ("api_billing_disabled", "billing", "check_project_billing_account"),
    "IAM_PERMISSION_DENIED": ("api_access_denied", "permissions", "check_project_permissions_without_relaxing_restrictions"),
    "USER_PROJECT_DENIED": ("api_access_denied", "permissions", "check_project_permissions_without_relaxing_restrictions"),
    "RATE_LIMIT_EXCEEDED": ("api_quota", "quota", "check_quota_do_not_retry_or_raise_budget"),
    "QUOTA_EXCEEDED": ("api_quota", "quota", "check_quota_do_not_retry_or_raise_budget"),
}
for restriction in ("SERVICE", "IP_ADDRESS", "HTTP_REFERRER", "ANDROID_APP", "IOS_APP"):
    REASONS[f"API_KEY_{restriction}_BLOCKED"] = ("api_key_restricted", "permissions", "check_key_application_and_api_restrictions_without_removing_them")

FIELDS = {"textQuery", "pageSize", "pageToken", "languageCode", "regionCode", "includedType", "strictTypeFiltering", "fieldMask", "X-Goog-FieldMask"}
for mode in ("locationRestriction", "locationBias"):
    FIELDS.update({mode, f"{mode}.rectangle"})
    for corner in ("low", "high"):
        FIELDS.add(f"{mode}.rectangle.{corner}")
        for coordinate in ("latitude", "longitude"):
            FIELDS.add(f"{mode}.rectangle.{corner}.{coordinate}")
FIELDS |= {re.sub(r"(?<!^)([A-Z])", r"_\1", field).lower() for field in FIELDS if "-" not in field}


def safe_diagnostics(value: object) -> dict:
    """Revalidate every output boundary; ignore arbitrary fields and repair hints."""
    data = value if isinstance(value, dict) else {}
    http = data.get("http_status")
    http = http if type(http) is int and 100 <= http <= 599 else None
    status = data.get("google_status")
    status = status if isinstance(status, str) and status in STATUSES else "unknown"
    infos, fields = [], []
    raw_infos = data.get("error_info")
    for item in raw_infos[:8] if isinstance(raw_infos, list) else []:
        if not isinstance(item, dict):
            continue
        reason, domain = item.get("reason"), item.get("domain")
        info = {"reason": reason if isinstance(reason, str) and reason in REASONS else "unknown",
                "domain": domain if isinstance(domain, str) and domain in DOMAINS else "unknown"}
        if info not in infos:
            infos.append(info)
    raw_fields = data.get("field_violations")
    for field in raw_fields[:16] if isinstance(raw_fields, list) else []:
        if isinstance(field, str) and field in FIELDS and field not in fields:
            fields.append(field)
    classifications = {REASONS[info["reason"]] for info in infos if info["reason"] in REASONS}
    if len(classifications) == 1:
        _, category, suggestion = next(iter(classifications))
    elif classifications:
        category, suggestion = "unknown", "inspect_conflicting_safe_error_evidence"
    elif fields or status in {"INVALID_ARGUMENT", "OUT_OF_RANGE"}:
        category, suggestion = "request_parameters", "check_safe_field_paths_and_official_request_schema"
    elif status == "PERMISSION_DENIED":
        category, suggestion = "permissions", "check_error_info_and_project_permissions"
    elif status == "UNAUTHENTICATED":
        category, suggestion = "authentication", "check_authentication_without_assuming_key_invalid"
    elif status == "RESOURCE_EXHAUSTED":
        category, suggestion = "quota", "check_quota_do_not_retry_or_raise_budget"
    elif status in {"INTERNAL", "UNAVAILABLE", "DATA_LOSS", "DEADLINE_EXCEEDED"}:
        category, suggestion = "server", "inspect_service_status_wait_for_new_request_authorization"
    else:
        category, suggestion = "unknown", "obtain_safe_server_diagnostics_after_new_authorization"
    return {"http_status": http, "google_status": status, "error_info": infos,
            "field_violations": fields, "category": category, "fix_suggestion": suggestion}


def diagnostic_code(diagnostic: dict, fallback: str) -> str:
    classifications = {REASONS[info["reason"]][0] for info in diagnostic["error_info"] if info["reason"] in REASONS}
    if len(classifications) == 1:
        return next(iter(classifications))
    if classifications:
        return fallback
    return {"request_parameters": "api_invalid_argument", "permissions": "api_access_denied",
            "quota": "api_quota"}.get(diagnostic["category"], fallback)


def parse_google_error(response, fallback: str, max_bytes: int) -> tuple[str, dict]:
    """Read at most 8 KB in memory, excluding free-text messages and metadata."""
    data = {"http_status": response.status_code}
    try:
        content = bytearray()
        for chunk in response.iter_content(chunk_size=4096):
            if len(content) + len(chunk) > min(max_bytes, 8192):
                diagnostic = safe_diagnostics(data)
                return fallback, diagnostic
            content.extend(chunk)
        value = json.loads(content)
        error = value.get("error") if isinstance(value, dict) else None
        if isinstance(error, dict):
            data["google_status"] = error.get("status")
            infos, fields = [], []
            details = error.get("details")
            for detail in details[:16] if isinstance(details, list) else []:
                if not isinstance(detail, dict):
                    continue
                if detail.get("@type") == "type.googleapis.com/google.rpc.ErrorInfo":
                    infos.append({"reason": detail.get("reason"), "domain": detail.get("domain")})
                elif detail.get("@type") == "type.googleapis.com/google.rpc.BadRequest":
                    violations = detail.get("fieldViolations")
                    if isinstance(violations, list):
                        fields.extend(item.get("field") for item in violations[:16] if isinstance(item, dict))
            data.update(error_info=infos, field_violations=fields)
    except Exception:
        # Any malformed body or decoder exception remains private.
        pass
    diagnostic = safe_diagnostics(data)
    return diagnostic_code(diagnostic, fallback), diagnostic
