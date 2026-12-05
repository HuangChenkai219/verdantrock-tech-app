"""Review a wider nine-column request and receive its bounded CSV locally.

This module cannot initiate a network request. The existing exact-query
authorization does not authorize receiving a wider file. A live caller must
separately establish authority for every row received, a bounded file transfer,
and the usual candidate intake and version checks.
"""

import csv
from collections import Counter
from dataclasses import dataclass, field
from hashlib import sha256
from io import BytesIO
import re
import time
from typing import BinaryIO

from pydantic import Field, model_validator
from requests.exceptions import RequestException
from urllib3.exceptions import HTTPError

from ...lead_collection.contracts import fingerprint
from ...response_diagnostics import ResponseFingerprint
from ..models import SafeModel
from .adapter import missing_registry_text
from .collection_plan import BatchLimits, DatasetProfile, IndustryQuery, ShardSchema, exact_queries
from .content_screening import require_screened_rows
from .filtered_transport import FileReceiveError, receive_file_chunks
from .network_errors import classify_network_error
from .pinned_csv import COLUMNS, CsvRejected, validate_registry_projection


LOCAL_LIVE_COMPANIES = {'entity_type_description': 'Local Company', 'entity_status_description': 'Live Company'}
CORPORATE_FILTERS = {COLUMNS.index(field): value for field, value in LOCAL_LIVE_COMPANIES.items()}
MAX_LINE_BYTES = 65_536
DEFAULT_RECEIVE_SECONDS = 360
MAX_FILE_READ_IDLE_SECONDS = 45
CSV_MEDIA = frozenset({'text/csv', 'application/csv', 'application/octet-stream'})
LEGACY_PARSER_VERSION = 'acra.wide_csv.v1'
PRIOR_PARSER_VERSION = 'acra.wide_csv.v2'
PARSER_VERSION = 'acra.wide_csv.v3'
REPLAYABLE_PARSER_VERSIONS = (LEGACY_PARSER_VERSION, PRIOR_PARSER_VERSION)
SSIC_EXCLUSIONS = {
    ('field_type', 'primary_ssic_code'): 'invalid_primary_ssic_code',
    ('field_type', 'secondary_ssic_code'): 'invalid_secondary_ssic_code',
    ('secondary_pair', 'secondary_ssic_description'): 'secondary_description_without_code',
}


def _bounded_code_token(value):
    """Allow discard of short code-like tokens and known markers without coercing them."""
    return missing_registry_text(value) or re.fullmatch(r'[A-Za-z0-9.-]{1,5}', value) is not None


class WideDatasetSchema(SafeModel):
    """Use the documented production ACRA schema discovery for an admitted shard."""

    dataset: DatasetProfile

    @property
    def columns(self):
        return COLUMNS

    @property
    def dataset_id(self):
        return self.dataset.dataset_id

    @property
    def allow_known_secondary_markers(self):
        return True


class WideProjectionScope(SafeModel):
    schema_profile: ShardSchema | WideDatasetSchema
    queries: tuple[IndustryQuery, ...]
    maximum_bytes: int = Field(ge=1, le=64 * 1024 * 1024)
    maximum_scanned_rows: int = Field(ge=1, le=500_000)
    maximum_matching_rows: int = Field(ge=1, le=5_000)
    receive_timeout_seconds: int = Field(default=DEFAULT_RECEIVE_SECONDS, ge=30, le=360)

    @model_validator(mode='after')
    def valid_scope(self):
        exact_queries(queries=self.queries)
        if self.maximum_matching_rows > self.maximum_scanned_rows:
            raise ValueError('wide_matching_limit')
        return self

    @property
    def file_read_idle_seconds(self):
        return min(MAX_FILE_READ_IDLE_SECONDS, self.receive_timeout_seconds)

    def review_preview(self):
        """Describe the wire and local scopes separately without issuing authority."""
        columns = self.schema_profile.columns
        volume = dict(maximum_bytes=self.maximum_bytes, maximum_scanned_rows=self.maximum_scanned_rows,
                      maximum_matching_rows=self.maximum_matching_rows, receive_timeout_seconds=self.receive_timeout_seconds,
                      file_read_idle_seconds=self.file_read_idle_seconds)
        per_task = BatchLimits().per_task
        plan = {
            'dataset_id': self.schema_profile.dataset_id,
            'parser_version': PARSER_VERSION,
            'schema_profile_sha256': fingerprint(self.schema_profile.model_dump(mode='json')),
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
    excluded_rows_by_reason: dict[str, int] = field(default_factory=dict)
    non_target_rows: int = 0
    duplicate_rows: int = 0
    # End-of-file establishes the file scan, not the completeness of a source shard.
    source_completeness: str = 'UNKNOWN'

    @property
    def measurement_status(self):
        return 'PARTIAL' if self.excluded_rows_by_reason else 'MEASURED'

    @property
    def review_required_rows(self):
        return sum(count for reason, count in self.excluded_rows_by_reason.items() if reason.endswith('_conflict'))


def receive_wide_projection(response, scope: WideProjectionScope, *, execution_id, usage_id, checkpoint,
                            ssic_rules=None, transport_diagnostic=None) -> WideProjectionScan:
    """Stream an already-authorized HTTP response into a bounded volatile buffer.

    The caller owns request authority, response closure and durable checkpoint
    storage. No on-disk copy of pre-approval row contents is created here.
    """
    status = response.status_code
    content_type = response.headers.get('Content-Type', '')
    byte_count = 0
    digest = sha256()

    def record(state):
        receipt = ResponseFingerprint.from_digest(execution_id=execution_id, usage_id=usage_id,
            format='csv', parser_version=PARSER_VERSION, http_status=status, content_type=content_type,
            byte_count=byte_count, sha256=digest.hexdigest() if state == 'complete' else None, body_state=state)
        checkpoint(receipt)
        return receipt

    def reject(code, state):
        record(state)
        raise CsvRejected(code, 'wide_receive') from None

    if status != 200:
        reject('api_http_error', 'not_captured')
    if response.headers.get('Content-Range') is not None:
        reject('unexpected_content_range', 'not_captured')
    if content_type.partition(';')[0].strip().lower() not in CSV_MEDIA:
        reject('non_csv_response', 'not_captured')
    if response.headers.get('Content-Encoding', '').strip().lower() not in {'', 'identity'}:
        reject('unsupported_encoding', 'unsupported_encoding')
    raw_length = response.headers.get('Content-Length')
    if raw_length is not None and not re.fullmatch(r'[0-9]{1,18}', raw_length):
        reject('invalid_content_length', 'not_captured')
    declared = int(raw_length) if raw_length is not None else None
    if declared is not None and declared > scope.maximum_bytes:
        reject('file_size_limit', 'too_large')

    started = time.monotonic()
    deadline = started + scope.receive_timeout_seconds

    def record_transport(code):
        if transport_diagnostic is not None:
            transport_diagnostic(dict(code=code, declared_bytes=declared, received_bytes=byte_count,
                body_elapsed_ms=round((time.monotonic() - started) * 1000), deadline_ms=scope.receive_timeout_seconds * 1000))

    with BytesIO() as volatile:
        try:
            for chunk in receive_file_chunks(response.raw, maximum_bytes=scope.maximum_bytes,
                    declared_bytes=declared, deadline=deadline):
                byte_count += len(chunk)
                digest.update(chunk)
                volatile.write(chunk)
        except FileReceiveError as error:
            byte_count = error.byte_count
            record_transport('local_body_deadline' if error.code == 'time_limit' else error.code)
            reject(error.code, 'too_large' if error.code == 'file_size_limit' else 'incomplete')
        except (OSError, RequestException, HTTPError) as error:
            record_transport(classify_network_error(error, http_status=status)['category'])
            reject('response_read', 'incomplete')
        received = record('complete')
        volatile.seek(0)
        return scan_wide_projection(volatile, scope, received=received, ssic_rules=ssic_rules)


def scan_wide_projection(stream: BinaryIO, scope: WideProjectionScope, *, received: ResponseFingerprint,
                         ssic_rules=None, replay_legacy_capture=False) -> WideProjectionScan:
    """Measure a live buffer or replay bytes already opened by an authorized caller.

    Replaying legacy capture evidence does not open a path or grant storage or write access.
    """
    parsers = REPLAYABLE_PARSER_VERSIONS if replay_legacy_capture else (PARSER_VERSION,)
    if (received.format, received.http_status, received.body_state) != ('csv', 200, 'complete') or received.parser_version not in parsers:
        raise CsvRejected('csv_evidence_mismatch', 'wide_checkpoint')
    if received.content_type not in CSV_MEDIA:
        raise CsvRejected('non_csv_response', 'wide_checkpoint')
    if received.body_bytes > scope.maximum_bytes:
        raise CsvRejected('file_size_limit', 'wide_checkpoint')
    if replay_legacy_capture:
        try:
            start = stream.tell()
            legacy_digest = sha256()
            for chunk in receive_file_chunks(stream, maximum_bytes=received.body_bytes,
                    declared_bytes=received.body_bytes, deadline=time.monotonic() + scope.receive_timeout_seconds):
                legacy_digest.update(chunk)
            stream.seek(start)
        except (OSError, FileReceiveError):
            raise CsvRejected('csv_evidence_mismatch', 'wide_checkpoint') from None
        if legacy_digest.hexdigest() != received.body_sha256:
            raise CsvRejected('csv_evidence_mismatch', 'wide_checkpoint')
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
    seen = {}
    scanned = 0
    non_target = duplicates = 0
    excluded = Counter()
    documented = isinstance(scope.schema_profile, WideDatasetSchema)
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
            try:
                row = validate_registry_projection(raw_row, line=line, filters=CORPORATE_FILTERS,
                                                   defer_ssic_errors=documented)
            except CsvRejected as error:
                reason = SSIC_EXCLUSIONS.get((error.rejection['stage'], error.rejection['field']))
                if (not documented or error.code != 'invalid_ssic' or reason is None
                        or not all(_bounded_code_token(raw_row[f'{side}_ssic_code']) for side in ('primary', 'secondary'))):
                    raise
                require_screened_rows([raw_row], line_numbers=[line], fixed_values=LOCAL_LIVE_COMPANIES,
                                      measured_activity_fields=set())
                excluded[reason] += 1
                continue
            matched = {f'primary:{row["primary_ssic_code"]}', f'secondary:{row["secondary_ssic_code"]}'} & selected_keys
            if not matched:
                non_target += 1
                continue
            if not documented and len(matches) >= scope.maximum_matching_rows:
                raise CsvRejected('row_limit', 'wide_matches', line=line)
            if row['uen'] in seen:
                if documented and row == seen[row['uen']]:
                    duplicates += 1
                    continue
                raise CsvRejected('duplicate_uen', 'wide_matches', line=line, field='uen')
            measured = {f'{key.split(":", 1)[0]}_ssic_description' for key in matched} if documented else None
            try:
                require_screened_rows([row], ssic_rules=ssic_rules, line_numbers=[line], fixed_values=LOCAL_LIVE_COMPANIES,
                                      measured_activity_fields=measured)
            except CsvRejected as error:
                if (not documented or error.code != 'content_review_required'
                        or error.rejection.get('reason') != 'activity_description_conflict'):
                    raise
                excluded[f"{error.rejection['field']}_conflict"] += 1
                continue
            if len(matches) >= scope.maximum_matching_rows:
                raise CsvRejected('row_limit', 'wide_matches', line=line)
            seen[row['uen']] = row
            matches.append(row)
            for key in matched:
                per_query[key] += 1
    except csv.Error:
        raise CsvRejected('invalid_csv_syntax', 'wide_scan', line=reader.line_num or None) from None
    body_digest = digest.hexdigest()
    if (bytes_read, body_digest) != (received.body_bytes, received.body_sha256):
        raise CsvRejected('csv_evidence_mismatch', 'wide_checkpoint')
    return WideProjectionScan(bytes_read, body_digest, scanned, per_query, tuple(matches),
                              excluded_rows_by_reason=dict(excluded), non_target_rows=non_target, duplicate_rows=duplicates)
