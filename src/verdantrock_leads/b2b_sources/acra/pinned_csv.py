"""Strict diagnostics for the fixed C projection without logging source values."""
import csv
from datetime import date
import io
import re

from .adapter import missing_registry_text, valid_uen
from .filtered_download import CANDIDATE_COLUMNS
from .filtered_transport import FilteredDownloadError


COLUMNS = tuple(CANDIDATE_COLUMNS.values())
FILTERS = {2: 'Local Company', 3: 'Live Company', 5: '23951'}
PINNED_CSV_CODES = frozenset({
    'invalid_encoding', 'invalid_csv_syntax', 'invalid_header', 'unsafe_projection',
    'invalid_row_shape', 'filter_unverified', 'duplicate_uen', 'row_limit',
    'file_size_limit', 'invalid_registry_row', 'invalid_ssic', 'invalid_registry_date',
    'non_csv_response', 'invalid_content_length', 'unsupported_encoding',
    'csv_evidence_unavailable', 'csv_evidence_mismatch', 'csv_evidence_expired',
    'content_out_of_scope', 'content_review_required',
})


class CsvRejected(FilteredDownloadError):
    def __init__(self, code, stage, *, line=None, field=None, count=None):
        super().__init__(code)
        self.rejection = dict(code=code, stage=stage, line=line, field=field,
                              actual_fields=count, expected_fields=len(COLUMNS))


def _projected_rows(content, columns, maximum_bytes, maximum_rows, *, media=None, encoding=''):
    if len(content) > maximum_bytes:
        raise CsvRejected('file_size_limit', 'file_transfer')
    if encoding not in ('', 'identity'):
        raise CsvRejected('unsupported_encoding', 'http_encoding')
    if media in ('text/html', 'application/xhtml+xml', 'application/json') or (media or '').endswith('+json'):
        raise CsvRejected('non_csv_response', 'content_type')
    try:
        decoded = content.decode('utf-8-sig', 'strict')
    except UnicodeError:
        raise CsvRejected('invalid_encoding', 'decode') from None
    if decoded.lstrip().startswith(('<', '{', '[')):
        raise CsvRejected('non_csv_response', 'content_type')
    reader = csv.reader(io.StringIO(decoded, newline=''), strict=True)
    try:
        header = next(reader, [])
        if (not header or not set(header).intersection(COLUMNS)
                or any(not name for name in header) or len(set(header)) != len(header)):
            raise CsvRejected('invalid_header', 'header', line=reader.line_num or None, count=len(header))
        if tuple(header) != COLUMNS or tuple(columns) != COLUMNS:
            raise CsvRejected('unsafe_projection', 'header', line=reader.line_num, count=len(header))
        count = 0
        while True:
            line = reader.line_num + 1
            cells = next(reader, None)
            if cells is None:
                return
            if count == maximum_rows:
                raise CsvRejected('row_limit', 'row', line=line, count=len(cells))
            if len(cells) != len(COLUMNS):
                raise CsvRejected('invalid_row_shape', 'row', line=line, count=len(cells))
            count += 1
            yield line, cells
    except csv.Error:
        raise CsvRejected('invalid_csv_syntax', 'csv_syntax', line=reader.line_num or None) from None


def validate_capture_projection(content, columns, maximum_bytes, maximum_rows, **response):
    """Admit only a proven corporate projection before retaining the raw bytes."""
    for line, cells in _projected_rows(content, columns, maximum_bytes, maximum_rows, **response):
        _validate_filters(cells, line)


def validate_rows(content, columns, maximum_bytes, maximum_rows, *, media=None, encoding='',
                  allow_missing_secondary_markers=False):
    rows = []
    seen = set()
    for line, cells in _projected_rows(content,columns,maximum_bytes,maximum_rows,media=media,encoding=encoding):
        _validate_cells(cells, line, seen,allow_missing_secondary_markers=allow_missing_secondary_markers)
        if allow_missing_secondary_markers and missing_registry_text(cells[7]):
            cells[7]=cells[8]=''
        seen.add(cells[0])
        rows.append(dict(zip(COLUMNS, cells)))
    return rows


def _validate_filters(cells, line):
    for index, expected in FILTERS.items():
        if cells[index] != expected:
            raise CsvRejected('filter_unverified','filters',line=line,field=COLUMNS[index],count=len(cells))


def _validate_cells(cells, line, seen, *, allow_missing_secondary_markers):
    def reject(code, stage, index):
        raise CsvRejected(code, stage, line=line, field=COLUMNS[index], count=len(cells))

    if not valid_uen(cells[0]):
        reject('invalid_registry_row', 'identity', 0)
    if not cells[1].strip():
        reject('invalid_registry_row', 'identity', 1)
    if cells[0] in seen:
        reject('duplicate_uen', 'deduplication', 0)
    _validate_filters(cells, line)
    if allow_missing_secondary_markers and missing_registry_text(cells[7]):
        if not missing_registry_text(cells[8]):
            reject('invalid_ssic', 'secondary_pair', 8)
    elif cells[7] and not re.fullmatch(r'[0-9]{5}', cells[7]):
        reject('invalid_ssic', 'field_type', 7)
    if cells[4]:
        try:
            if not re.fullmatch(r'[0-9]{4}-[0-9]{2}-[0-9]{2}', cells[4]):
                raise ValueError
            date.fromisoformat(cells[4])
        except ValueError:
            raise CsvRejected('invalid_registry_date', 'field_type', line=line,
                              field=COLUMNS[4], count=len(cells)) from None
    for index, value in enumerate(cells):
        # The existing registry adapter rejects large values and control characters.
        value = value.strip()
        if len(value) > (500 if index == 1 else 1000) or any(ord(char) < 32 for char in cells[index]):
            reject('invalid_registry_row', 'field_type', index)
