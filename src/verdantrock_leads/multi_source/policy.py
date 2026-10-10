"""Hard ceilings cannot be loosened by YAML, aliases or legacy runners."""
from .types import ProviderError


class PolicyError(ProviderError):
    pass


def allowed(provider: str, field: str, destination: str, configured: dict | None = None) -> bool:
    if provider == "google_places":
        ceiling = destination == "identifiers" and field == "source_record_id"
    elif provider == "osm":
        ceiling = destination == "odbl"
    elif provider == "overture":
        ceiling = destination in {"central", "csv", "log"}
    else:
        # New providers require an explicit policy implementation after licensing review.
        ceiling = False
    if configured is not None:
        entries = configured.get(provider, {}).get(destination, [])
        return ceiling and (field in entries or "*" in entries)
    return ceiling


def require_central(provider: str) -> None:
    if not allowed(provider, "company_name", "central"):
        raise PolicyError("central_storage_denied")


def require_fields(provider: str, fields: set[str], destination: str, configured: dict) -> None:
    """Fail closed for whole-record stores; never silently keep denied nested evidence."""
    if any(not allowed(provider,field,destination,configured) for field in fields):
        raise PolicyError("field_storage_denied")


def require_comparison(providers: set[str]) -> None:
    if not providers <= {"overture", "osm"}:
        raise PolicyError("derived_comparison_denied")
