"""Memory-only provider interchange. Repr intentionally omits source contents."""
from typing import Literal, Protocol
import re
from pydantic import BaseModel, ConfigDict, Field, model_validator
from .google_errors import safe_diagnostics

PRO_VALIDATION_QUERIES = (
    "ready mix concrete", "precast concrete manufacturer", "cement grinding plant",
)


def legacy_network_client(value) -> bool:
    """Reject default/standard live clients; fixture injection is not authority.

    A compatibility guard, not a sandbox for arbitrary Python callbacks.
    Runtime entrypoints cannot supply an injected fixture transport.
    """
    from types import ModuleType
    from requests.sessions import Session
    from functools import partial
    if value is None or isinstance(value,(Session,ModuleType)):
        return True
    operation=getattr(value,'request',None)
    while isinstance(operation,partial):operation=operation.func
    module=getattr(operation,'__module__','')
    return (isinstance(getattr(operation,'__self__',None),Session)
            or module.split('.')[0] in {'requests','urllib3','urllib','httpx','http','aiohttp'})


class ProviderError(Exception):
    """Only application-controlled codes may cross a source exception boundary."""
    def __init__(self, code: str, *, diagnostics: dict | None = None):
        codes = {"worker_execution_required", "adapter_error", "invalid_price", "run_quota", "daily_quota", "monthly_budget", "invalid_usage_status",
                 "response_limit", "response_format", "api_access_denied", "api_quota", "network_error", "request_failed",
                 "invalid_field_profile", "invalid_place_id", "missing_api_key", "response_page_limit", "pagination_token_invalid",
                 "details_id_mismatch", "osm_mapping_invalid", "osm_element_invalid", "osm_area_limit", "insecure_endpoint",
                 "overpass_incomplete_response", "overture_extract_failed", "provider_disabled", "adapter_configuration_error",
                 "adapter_interface_error", "central_storage_denied", "derived_comparison_denied", "odbl_storage_denied",
                 "sqlite_required", "backup_integrity_failed", "unknown_provider", "provider_region_disabled", "run_init_db_first",
                 "odbl_database_must_be_separate", "adapter_source_mismatch", "content_storage_denied", "provider_policy_unreviewed",
                 "invalid_stats_limit", "invalid_request_limit", "missing_language_keywords", "rate_limit_busy", "cancelled",
                 "source_processing_error", "field_storage_denied", "output_exists", "dotenv_read_error",
                 "api_key_invalid", "api_service_disabled", "api_billing_disabled", "api_key_restricted", "api_invalid_argument",
                 "network_dns_error", "network_timeout", "network_connection_interrupted", "network_connection_error",
                 "local_manifest_invalid", "local_file_limit", "local_hash_mismatch", "local_pbf_invalid", "local_country_mismatch",
                 "local_dependency_missing", "local_pbf_parse_failed", "local_time_limit", "local_memory_limit", "synthetic_import_denied",
                 "local_boundary_required",
                 "sg_roads_scan_limit", "sg_roads_render_limit", "sg_roads_no_geometry", "sg_roads_parse_failed",
                 "pbf_sg_provenance_required", "pbf_file_denied", "sg_pbf_config_missing",
                 "usage_governance_unconfigured","usage_governed_writer_required","invalid_budget_input","budget_scope_denied",
                 "budget_policy_missing","request_budget","cost_budget","concurrency_budget",
                 "price_unapproved","budget_definition_conflict","operation_conflict",
                 "request_already_recorded","unresolved_request","usage_not_found",
                 "usage_transition_denied","release_evidence_required","usage_evidence_required"}
        self.code = code if code in codes or re.fullmatch(r"api_http_[1-5][0-9]{2}", code) else "adapter_error"
        self.diagnostics = safe_diagnostics(diagnostics) if diagnostics is not None else None
        super().__init__(self.code)


class Candidate(BaseModel):
    model_config = ConfigDict(hide_input_in_errors=True)
    source_provider: str
    source_record_id: str = Field(repr=False)
    source_version: str = "live"
    source_license: str | None = None
    source_url: str | None = Field(default=None, repr=False)
    country_code: str
    region: str | None = None
    company_name: str | None = Field(default=None, repr=False)
    address: str | None = Field(default=None, repr=False)
    latitude: float | None = Field(default=None, ge=-90, le=90, repr=False)
    longitude: float | None = Field(default=None, ge=-180, le=180, repr=False)
    website: str | None = Field(default=None, repr=False)
    phone: str | None = Field(default=None, repr=False)
    email: str | None = Field(default=None, repr=False)
    basic_category: str | None = Field(default=None, repr=False)
    primary_type: str | None = Field(default=None, repr=False, strict=True)
    business_status: str | None = Field(default=None, repr=False, strict=True)
    taxonomy: list[str] = Field(default_factory=list, repr=False)
    description: str | None = Field(default=None, repr=False)
    metadata: dict = Field(default_factory=dict, repr=False)
    attributions: list[dict] = Field(default_factory=list, repr=False)


class SearchRequest(BaseModel):
    country_code: str = Field(pattern=r"^[A-Z]{2}$")
    region: str
    bbox: tuple[float, float, float, float]
    queries: list[str] = Field(min_length=1, max_length=20)
    language: str = "en"
    geo_mode: Literal["restriction", "bias"] = "restriction"
    page_size: int = Field(default=20, ge=1, le=20)
    max_pages: int = Field(default=3, ge=1, le=3)
    max_records: int = Field(default=100, ge=1, le=5000)
    profile: Literal["ids", "discovery", "contacts", "verification", "pro_validation"] = "ids"
    @model_validator(mode="after")
    def bounds(self):
        w, s, e, n = self.bbox
        if not (-180 <= w < e <= 180 and -90 <= s < n <= 90):
            raise ValueError("Invalid bounding box")
        if self.profile == "pro_validation" and (
            self.country_code != "MY" or self.region != "Kuala Lumpur" or self.language != "en"
            or self.geo_mode != "restriction" or self.max_pages != 1 or self.max_records > 20
            or len(self.queries) != 1 or self.queries[0] not in PRO_VALIDATION_QUERIES
        ):
            raise ValueError("Pro validation requires one approved Kuala Lumpur query and first page only")
        return self


class SearchBatch(BaseModel):
    candidates: list[Candidate] = Field(default_factory=list, repr=False)
    returned: int = 0
    invalid: int = 0
    queries: int = 0
    decoded_bytes: int = Field(default=0,ge=0)
    truncated: bool = False
    has_next_page: bool = False
    exhaustive: bool = False
    source_version: str = "live"
    scope: str = "bounded_query"
    error_code: str | None = None
    error_diagnostics: dict | None = Field(default=None, repr=False)


class SourceAdapter(Protocol):
    def search(self, request: SearchRequest) -> SearchBatch: ...
