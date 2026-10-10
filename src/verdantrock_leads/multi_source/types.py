"""Memory-only provider interchange. Repr intentionally omits source contents."""
from typing import Literal, Protocol
import re
from pydantic import BaseModel, ConfigDict, Field, model_validator


class ProviderError(Exception):
    """Only application-controlled codes may cross a source exception boundary."""
    def __init__(self, code: str):
        codes = {"adapter_error", "invalid_price", "run_quota", "daily_quota", "monthly_budget", "invalid_usage_status",
                 "response_limit", "response_format", "api_access_denied", "api_quota", "network_error", "request_failed",
                 "invalid_field_profile", "invalid_place_id", "missing_api_key", "response_page_limit", "pagination_token_invalid",
                 "details_id_mismatch", "osm_mapping_invalid", "osm_element_invalid", "osm_area_limit", "insecure_endpoint",
                 "overpass_incomplete_response", "overture_extract_failed", "provider_disabled", "adapter_configuration_error",
                 "adapter_interface_error", "central_storage_denied", "derived_comparison_denied", "odbl_storage_denied",
                 "sqlite_required", "backup_integrity_failed", "unknown_provider", "provider_region_disabled", "run_init_db_first",
                 "odbl_database_must_be_separate", "adapter_source_mismatch", "content_storage_denied", "provider_policy_unreviewed",
                 "invalid_stats_limit", "invalid_request_limit", "missing_language_keywords", "rate_limit_busy", "cancelled",
                 "source_processing_error", "field_storage_denied", "output_exists"}
        self.code = code if code in codes or re.fullmatch(r"api_http_[1-5][0-9]{2}", code) else "adapter_error"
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
    profile: Literal["ids", "discovery", "contacts"] = "ids"
    @model_validator(mode="after")
    def bounds(self):
        w, s, e, n = self.bbox
        if not (-180 <= w < e <= 180 and -90 <= s < n <= 90):
            raise ValueError("Invalid bounding box")
        return self


class SearchBatch(BaseModel):
    candidates: list[Candidate] = Field(default_factory=list, repr=False)
    returned: int = 0
    invalid: int = 0
    queries: int = 0
    truncated: bool = False
    exhaustive: bool = False
    source_version: str = "live"
    scope: str = "bounded_query"
    error_code: str | None = None


class SourceAdapter(Protocol):
    def search(self, request: SearchRequest) -> SearchBatch: ...
