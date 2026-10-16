"""Bridge existing bounded Arrow source without changing its retained provenance."""
from ..providers import OvertureAdapter
from .types import Candidate, SearchBatch, SearchRequest, ProviderError


def adapt_record(record) -> Candidate:
    fields = {key:value for key,value in record.model_dump(mode="json").items() if key in Candidate.model_fields}
    return Candidate(**fields, metadata={"independent_record":record.model_dump(mode="json")})


class OvertureSource:
    def __init__(self, transport, options: dict | None = None):
        self.transport, self.options = transport, options or {}

    def search(self, request: SearchRequest) -> SearchBatch:
        source = OvertureAdapter(timeout=self.transport.limits.timeout_seconds,
                                 user_agent=self.transport.user_agent, release=self.options.get("release"),
                                 profile=self.options.get('projection_profile','legacy'))
        # One logical extraction reservation; Arrow S3 internal GET count is unavailable.
        ticket = self.transport.ledger.reserve("overture", self.transport.run_id, "extract", "arrow_extraction", 0, self.transport.limits)
        self.transport.sleeper(self.transport.ledger.wait_seconds(ticket))
        try:
            batch = SearchBatch(scope="overture_bounded_rectangle")
            batch.candidates = [adapt_record(item) for item in source.iter_places(request.bbox, request.country_code,
                request.region, request.max_records, self.options.get("batch_size", 250), self.options.get("max_read_mb", 16))]
            batch.returned, batch.invalid = source.scanned_records, source.invalid_records
            batch.source_version, batch.exhaustive = source.version(), source.exhausted
            batch.decoded_bytes = source.decoded_bytes
            batch.truncated, batch.queries = not source.exhausted, 1
            self.transport.ledger.finish(ticket, "ok")
            return batch
        except Exception:
            self.transport.ledger.finish(ticket, "network_error")
            raise ProviderError("overture_extract_failed") from None
