"""Review a wider nine-column request and scan an already-received CSV locally.

This module has no transport or database access. The existing exact-query
authorization does not authorize receiving a wider file. A live caller must
separately establish authority for every row received, a bounded file transfer,
and the usual candidate intake and version checks.
"""

import csv
from dataclasses import dataclass, field
from hashlib import sha256
from typing import BinaryIO

from pydantic import Field, model_validator

from ...lead_collection.contracts import fingerprint
from ...response_diagnostics import ResponseFingerprint
from ..models import SafeModel
from .adapter import missing_registry_text
from .collection_plan import BatchLimits, IndustryQuery, ShardSchema, exact_queries
from .content_screening import require_screened_rows
from .pinned_csv import COLUMNS, CsvRejected, validate_registry_projection


LOCAL_LIVE_COMPANIES = {'entity_type_description': 'Local Company', 'entity_status_description': 'Live Company'}
CORPORATE_FILTERS = {COLUMNS.index(field): value for field, value in LOCAL_LIVE_COMPANIES.items()}
MAX_LINE_BYTES = 65_536
PARSER_VERSION = 'acra.wide_csv.v1'


class WideProjectionScope(SafeModel):
    schema_profile: ShardSchema
    queries: tuple[IndustryQuery, ...]
    maximum_bytes: int = Field(ge=1, le=64 * 1024 * 1024)
    maximum_scanned_rows: int = Field(ge=1, le=500_000)
    maximum_matching_rows: int = Field(ge=1, le=5_000)

    @model_validator(mode='after')
    def valid_scope(self):
        exact_queries(queries=self.queries)
        if self.maximum_matching_rows > self.maximum_scanned_rows:
            raise ValueError('wide_matching_limit')
        return self

    def review_preview(self):
        """Describe the wire and local scopes separately without issuing authority."""
        columns = self.schema_profile.columns
        volume = dict(maximum_bytes=self.maximum_bytes, maximum_scanned_rows=self.maximum_scanned_rows,
                      maximum_matching_rows=self.maximum_matching_rows)
        per_task = BatchLimits().per_task
        plan = {
            'dataset_id': self.schema_profile.dataset_id,
            'request_body': {'columnNames': list(columns), 'filters': [
                {'columnName': columns[position], 'type': 'EQ', 'value': value}
                for position, value in CORPORATE_FILTERS.items()]},
            'local_matches': [query.model_dump() for query in exact_queries(queries=self.queries)],
            'requires_separate_wide_receive_authority': True,
            'can_execute': False,
            'worst_case_requests': {'wide': per_task, 'one_eq_per_industry_and_side': per_task * len(self.queries)},
            'volume': volume,
        }
        return {**plan, 'scope_sha256': fingerprint(plan)}


@dataclass(frozen=True)
class WideProjectionScan:
    received_bytes: int
    received_sha256: str
    scanned_rows: int
    matches_by_query: dict[str, int]
    rows: tuple[dict[str, str], ...] = field(repr=False)
    # End-of-file establishes the file scan, not the completeness of a source shard.
    source_completeness: str = 'UNKNOWN'


def scan_wide_projection(stream: BinaryIO, scope: WideProjectionScope, *, received: ResponseFingerprint,
                         ssic_rules=None) -> WideProjectionScan:
    """Apply local industry union with bounded work and no unmatched row retention."""
    if (received.format, received.parser_version, received.http_status, received.body_state) != (
            'csv', PARSER_VERSION, 200, 'complete'):
        raise CsvRejected('csv_evidence_mismatch', 'wide_checkpoint')
    if received.content_type not in {'text/csv', 'application/csv', 'application/octet-stream'}:
        raise CsvRejected('non_csv_response', 'wide_checkpoint')
    if received.body_bytes > scope.maximum_bytes:
        raise CsvRejected('file_size_limit', 'wide_checkpoint')
    digest = sha256()
    bytes_read = 0

    def lines():
        nonlocal bytes_read
        encoding = 'utf-8-sig'
        while True:
            budget = min(MAX_LINE_BYTES, scope.maximum_bytes - bytes_read)
            raw = stream.readline(budget + 1)
            if not raw:
                return
            if len(raw) > budget:
                raise CsvRejected('file_size_limit' if budget < MAX_LINE_BYTES else 'invalid_csv_syntax', 'wide_scan')
            bytes_read += len(raw)
            digest.update(raw)
            try:
                yield raw.decode(encoding, 'strict')
            except UnicodeError:
                raise CsvRejected('invalid_encoding', 'wide_scan') from None
            encoding = 'utf-8'

    selected = exact_queries(queries=scope.queries)
    selected_keys = {f'{query.side}:{query.code}' for query in selected}
    per_query = dict.fromkeys(sorted(selected_keys), 0)
    matches = []
    seen = set()
    scanned = 0
    reader = csv.reader(lines(), strict=True)
    try:
        if tuple(next(reader, ())) != scope.schema_profile.columns:
            raise CsvRejected('unsafe_projection', 'wide_header')
        while True:
            line = reader.line_num + 1
            cells = next(reader, None)
            if cells is None:
                break
            scanned += 1
            if scanned > scope.maximum_scanned_rows:
                raise CsvRejected('row_limit', 'wide_scan', line=line)
            if len(cells) != len(COLUMNS):
                raise CsvRejected('invalid_row_shape', 'wide_scan', line=line, count=len(cells))
            raw_row = dict(zip(COLUMNS, cells))
            marker = raw_row['secondary_ssic_code']
            if marker.strip() and missing_registry_text(marker) and not scope.schema_profile.allow_known_secondary_markers:
                raise CsvRejected('invalid_ssic', 'wide_scan', line=line, field='secondary_ssic_code')
            row = validate_registry_projection(raw_row, line=line, filters=CORPORATE_FILTERS)
            matched = {f'primary:{row["primary_ssic_code"]}', f'secondary:{row["secondary_ssic_code"]}'} & selected_keys
            if not matched:
                continue
            if len(matches) >= scope.maximum_matching_rows:
                raise CsvRejected('row_limit', 'wide_matches', line=line)
            if row['uen'] in seen:
                raise CsvRejected('duplicate_uen', 'wide_matches', line=line, field='uen')
            require_screened_rows([row], ssic_rules=ssic_rules, line_numbers=[line], fixed_values=LOCAL_LIVE_COMPANIES)
            seen.add(row['uen'])
            matches.append(row)
            for key in matched:
                per_query[key] += 1
    except csv.Error:
        raise CsvRejected('invalid_csv_syntax', 'wide_scan', line=reader.line_num or None) from None
    body_digest = digest.hexdigest()
    if (bytes_read, body_digest) != (received.body_bytes, received.body_sha256):
        raise CsvRejected('csv_evidence_mismatch', 'wide_checkpoint')
    return WideProjectionScan(bytes_read, body_digest, scanned, per_query, tuple(matches))
