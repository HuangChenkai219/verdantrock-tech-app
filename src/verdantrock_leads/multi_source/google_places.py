"""Google Places New: temporary DTOs and IDs only; no CRM/derived content storage."""
import re
from pathlib import Path
from pydantic import ValidationError
from ..environment import EnvironmentReadError, read_credential
from .types import Candidate, SearchBatch, SearchRequest, ProviderError


# Reviewed 2026-10-09; USD first paid tier per request, no free caps assumed.
# Search IDs-only is free; displayName triggers Pro; contacts trigger Enterprise.
MASKS = {
    ("search", "ids"): ("places.id,nextPageToken", "text_search_ids", 0),
    ("search", "discovery"): ("places.id,places.displayName,places.types,places.formattedAddress,places.location,places.attributions,nextPageToken", "text_search_pro", 32000),
    ("search", "verification"): ("places.id,places.displayName,places.types,places.attributions,nextPageToken", "text_search_pro", 32000),
    # Checked against official Text Search field/SKU list on 2026-10-11.
    ("search", "pro_validation"): ("places.id,places.displayName,places.types,places.primaryType,places.businessStatus,places.attributions,nextPageToken", "text_search_pro", 32000),
    ("search", "contacts"): ("places.id,places.displayName,places.types,places.formattedAddress,places.location,places.websiteUri,places.internationalPhoneNumber,places.attributions,nextPageToken", "text_search_enterprise", 35000),
    ("details", "ids"): ("id,attributions", "details_ids", 0),
    ("details", "discovery"): ("id,displayName,types,formattedAddress,location,attributions", "details_pro", 17000),
    ("details", "verification"): ("id,displayName,types,attributions", "details_pro", 17000),
    ("details", "contacts"): ("id,displayName,types,formattedAddress,location,websiteUri,internationalPhoneNumber,attributions", "details_enterprise", 20000),
}


def field_mask(operation: str, profile: str) -> tuple[str, str, int]:
    try:
        return MASKS[operation, profile]
    except KeyError:
        raise ProviderError("invalid_field_profile") from None


def adapt_google(raw: dict, request: SearchRequest) -> Candidate:
    identity = raw.get("id")
    if not isinstance(identity, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,200}", identity):
        raise ProviderError("invalid_place_id")
    location = raw.get("location") or {}
    return Candidate(source_provider="google_places", source_record_id=identity,
        country_code=request.country_code, region=request.region,
        company_name=(raw.get("displayName") or {}).get("text"), address=raw.get("formattedAddress"),
        latitude=location.get("latitude"), longitude=location.get("longitude"),
        website=raw.get("websiteUri"), phone=raw.get("internationalPhoneNumber"),
        taxonomy=raw.get("types") or [], attributions=raw.get("attributions") or [],
        primary_type=raw.get("primaryType"), business_status=raw.get("businessStatus"),
        metadata={"attribution": "Google Maps", "country_is_query_hint": True,
                  "display_requires_google_logo": True, "no_persistent_content": True})


class GooglePlaces:
    def __init__(self, transport, options: dict | None = None, *, dotenv_path: str | Path | None = None):
        self.transport, self.options = transport, options or {}
        self.dotenv_path = dotenv_path

    def _headers(self, operation: str, profile: str):
        try:
            key = read_credential(self.options.get("api_key_env", "GOOGLE_MAPS_API_KEY"), self.dotenv_path)
        except EnvironmentReadError:
            raise ProviderError("dotenv_read_error") from None
        if not key:
            raise ProviderError("missing_api_key")
        mask, sku, cost = field_mask(operation, profile)
        return {"X-Goog-Api-Key": key, "X-Goog-FieldMask": mask}, sku, cost

    def search(self, request: SearchRequest) -> SearchBatch:
        if request.profile == "pro_validation":
            # Catch mutation of an already validated model before any HTTP attempt.
            try:
                request = SearchRequest.model_validate(request.model_dump())
            except ValidationError:
                raise ProviderError("adapter_configuration_error") from None
            if getattr(getattr(self.transport, "limits", None), "retries", 0) != 0:
                raise ProviderError("adapter_configuration_error")
        headers, sku, cost = self._headers("search", request.profile)
        w, s, e, n = request.bbox
        rectangle = {"low": {"latitude": s, "longitude": w}, "high": {"latitude": n, "longitude": e}}
        batch = SearchBatch(scope="google_rectangular_restriction" if request.geo_mode == "restriction" else "google_location_bias_not_boundary")
        identities = set()
        for query_index, query in enumerate(request.queries):
            body = {"textQuery": query + " " + request.region, "languageCode": request.language,
                    "regionCode": request.country_code, "pageSize": request.page_size,
                    ("locationRestriction" if request.geo_mode == "restriction" else "locationBias"): {"rectangle": rectangle}}
            tokens = set()
            batch.queries += 1
            count_for_query = 0
            for page in range(request.max_pages):
                try:
                    response = self.transport.request("POST", "https://places.googleapis.com/v1/places:searchText",
                        operation="search", sku=sku, cost=cost, headers=headers, json=dict(body))
                except ProviderError as exc:
                    # Partial successful pages retain only allowed IDs; mark incomplete explicitly.
                    batch.error_code, batch.truncated = exc.code, True
                    batch.error_diagnostics = exc.diagnostics
                    return batch
                places = response.get("places", [])
                if not isinstance(places, list):
                    raise ProviderError("response_format")
                if len(places) > request.page_size:
                    raise ProviderError("response_page_limit")
                batch.returned += len(places)
                count_for_query += len(places)
                discarded_for_cap = False
                for raw in places:
                    try:
                        candidate = adapt_google(raw, request)
                    except (ProviderError, ValidationError, TypeError, AttributeError):
                        batch.invalid += 1
                        continue
                    if candidate.source_record_id not in identities:
                        if len(batch.candidates) < request.max_records:
                            identities.add(candidate.source_record_id)
                            batch.candidates.append(candidate)
                        else:
                            discarded_for_cap = True
                token = response.get("nextPageToken")
                if token is not None and not isinstance(token, str):
                    raise ProviderError("pagination_token_invalid")
                batch.has_next_page = bool(token)
                if len(batch.candidates) >= request.max_records:
                    batch.truncated = bool(discarded_for_cap or token or query_index + 1 < len(request.queries) or len(places) >= request.page_size)
                    return batch
                if count_for_query >= 60:
                    batch.truncated = True
                    break
                if not token:
                    break
                if not isinstance(token, str) or token in tokens:
                    raise ProviderError("pagination_token_invalid")
                tokens.add(token)
                if page + 1 == request.max_pages:
                    batch.truncated = True
                    break
                body["pageToken"] = token
        # Ranked results never prove exhaustive area coverage, even without nextPageToken.
        return batch

    def details(self, place_id: str, request: SearchRequest) -> Candidate:
        if not re.fullmatch(r"[A-Za-z0-9_-]{1,200}", place_id):
            raise ProviderError("invalid_place_id")
        headers, sku, cost = self._headers("details", request.profile)
        raw = self.transport.request("GET", f"https://places.googleapis.com/v1/places/{place_id}",
                                     operation="details", sku=sku, cost=cost, headers=headers)
        try:
            candidate = adapt_google(raw, request)
            if candidate.source_record_id != place_id:
                raise ProviderError("details_id_mismatch")
            return candidate
        except (ValidationError, TypeError, AttributeError):
            raise ProviderError("response_format") from None
