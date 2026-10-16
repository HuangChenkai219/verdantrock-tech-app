"""Offline-only Filtered Download preview and bounded CSV validation.

No transport or staging operation is exposed. The API column aliases and
server-side filter semantics need confirmation before a live adapter is added.
"""
from __future__ import annotations

import codecs
import csv
from datetime import datetime
from typing import Iterable

from ..adapter import field_allowed
from .adapter import ACRAAdapter, ACRAError, rights_for
from .config import ACRAConfig
from .models import ACRAEnterprise, DatasetSchema


DATASET_ID = 'd_c0650f23e94c42e7a20921f4c5b75c24'
# Candidate raw column names from the public dataset legend and naming pattern.
# They are NOT proven to be accepted by the Filtered Download API or actual CSV.
CANDIDATE_COLUMNS = {
    'uen': 'uen',
    'company_name': 'entity_name',
    'entity_type': 'entity_type_description',
    'registration_status': 'entity_status_description',
    'incorporation_date': 'registration_incorporation_date',
    'primary_ssic_code': 'primary_ssic_code',
    'primary_ssic_description': 'primary_ssic_description',
    'secondary_ssic_code': 'secondary_ssic_code',
    'secondary_ssic_description': 'secondary_ssic_description',
}
MAX_ROWS = 10
MAX_LINE_CHARS = 65536


class DownloadSafetyError(ValueError):
    """Only fixed error codes; never include a CSV value or returned URL."""


class FilteredDownloadOfflineAdapter:
    """Prepare a blocked protocol preview and validate synthetic projected CSV."""

    def __init__(self, config: ACRAConfig):
        if (config.dataset('C').dataset_id != DATASET_ID or config.pilot.code != '23951'
                or config.ssic_version != '2025'):
            raise DownloadSafetyError('dataset_scope')
        self.config = config
        self.max_download_bytes = min(config.limits.max_response_bytes, 2 * 1024 * 1024)

    def preview(self) -> dict:
        """Document the exact provisional body without providing a network call."""
        base = f'https://api-open.data.gov.sg/v1/public/api/datasets/{DATASET_ID}'
        return dict(provider=self.config.provider_id, dataset_id=DATASET_ID,
                    mode='offline_protocol_preview', network_ready=False, network_requests=0,
                    server_projection_confirmed=False,
                    server_filter_semantics_confirmed=False,
                    method='GET', initiate_url=base + '/initiate-download',
                    poll_url=base + '/poll-download',
                    body={'columnNames': list(CANDIDATE_COLUMNS.values()),
                          'filters': [
                              {'columnName': CANDIDATE_COLUMNS['primary_ssic_code'],
                               'type': 'EQ', 'value': '23951'},
                              {'columnName': CANDIDATE_COLUMNS['entity_type'],
                               'type': 'EQ', 'value': 'Local Company'}]},
                    max_download_bytes=self.max_download_bytes, max_rows=MAX_ROWS,
                    full_shard_download_allowed=False, enterprise_persistence=False)

    def check_content_length(self, length: int | None) -> None:
        """A future transport can reject an oversized response before streaming."""
        if length is not None and (type(length) is not int or length < 0 or length > self.max_download_bytes):
            raise DownloadSafetyError('byte_limit')

    def _lines(self, chunks: Iterable[bytes]):
        decoder = codecs.getincrementaldecoder('utf-8-sig')('strict')
        pending = ''
        received = 0
        try:
            for chunk in chunks:
                if not isinstance(chunk, bytes):
                    raise DownloadSafetyError('invalid_chunk')
                received += len(chunk)
                if received > self.max_download_bytes:
                    raise DownloadSafetyError('byte_limit')
                pending += decoder.decode(chunk)
                while '\n' in pending:
                    line, pending = pending.split('\n', 1)
                    if len(line) > MAX_LINE_CHARS:
                        raise DownloadSafetyError('line_limit')
                    yield line + '\n'
                if len(pending) > MAX_LINE_CHARS:
                    raise DownloadSafetyError('line_limit')
            pending += decoder.decode(b'', final=True)
            if pending:
                if len(pending) > MAX_LINE_CHARS:
                    raise DownloadSafetyError('line_limit')
                yield pending
        except UnicodeError:
            raise DownloadSafetyError('invalid_utf8') from None

    def validate_csv_chunks(self, chunks: Iterable[bytes], *, observed_at: datetime,
                            source_release_at: datetime | None = None) -> tuple[list[ACRAEnterprise], dict]:
        """Fail closed on extra columns, then reuse ACRA's identity/SSIC rules.

        Returned records are marked synthetic and cannot enter the formal
        staging service; this method has no file, network or database I/O.
        """
        if observed_at.tzinfo is None or (source_release_at is not None and source_release_at.tzinfo is None):
            raise DownloadSafetyError('timestamp_required')
        reader = csv.reader(self._lines(chunks), strict=True)
        try:
            header = next(reader)
            if header != list(CANDIDATE_COLUMNS.values()):
                raise DownloadSafetyError('unsafe_projection')
            rows = []
            for cells in reader:
                if len(rows) >= MAX_ROWS:
                    raise DownloadSafetyError('row_limit')
                if len(cells) != len(header):
                    raise DownloadSafetyError('malformed_csv')
                raw = dict(zip(header, cells))
                if raw[CANDIDATE_COLUMNS['primary_ssic_code']] != '23951':
                    raise DownloadSafetyError('filter_unverified')
                rows.append(raw)
        except StopIteration:
            raise DownloadSafetyError('missing_header') from None
        except csv.Error:
            raise DownloadSafetyError('malformed_csv') from None
        schema = DatasetSchema(dataset_id=DATASET_ID, name="ACRA Information on Corporate Entities ('C')",
                               release_at=source_release_at, columns=CANDIDATE_COLUMNS)
        payload = {'success': True, 'result': {'resource_id': DATASET_ID,
                   'fields': [{'id': name} for name in header],
                   'records': rows, 'limit': MAX_ROWS, 'total': len(rows)}}
        try:
            records, stats = ACRAAdapter(self.config, synthetic=True).parse_page(
                payload, schema, side='primary', code='23951', limit=MAX_ROWS,
                offset=0, observed_at=observed_at)
        except ACRAError as error:
            raise DownloadSafetyError(error.code) from None
        rights = rights_for(self.config, DATASET_ID)
        if any(not field_allowed(record, rights, 'company_name', 'crm') for record in records):
            raise DownloadSafetyError('rights_denied')
        return records, stats
