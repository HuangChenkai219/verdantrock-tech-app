"""Strict diagnostics for the fixed C projection without logging source values."""
import csv
from datetime import date
import io
import re
from unicodedata import category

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


def _projected_rows(content, columns, maximum_bytes, maximum_rows, *, media=None, encoding='', summary=None,
                    wire_columns=None):
    expected = COLUMNS if wire_columns is None else tuple(wire_columns)
    if len(content) > maximum_bytes:
        raise CsvRejected('file_size_limit', 'file_transfer')
    if encoding not in ('', 'identity'):
        raise CsvRejected('unsupported_encoding', 'http_encoding')
    if media in ('text/html', 'application/xhtml+xml', 'application/json') or (media or '').endswith('+json'):
        raise CsvRejected('non_csv_response', 'content_type')
    try:
        decoded = content.decode('utf-8-sig', 'strict')
    except UnicodeError:
        if summary is not None:
            summary['encoding'] = 'invalid_utf8'
        raise CsvRejected('invalid_encoding', 'decode') from None
    if summary is not None:
        summary['encoding'] = 'utf-8-bom' if content.startswith(b'\xef\xbb\xbf') else 'utf-8'
    if decoded.lstrip().startswith(('<', '{', '[')):
        raise CsvRejected('non_csv_response', 'content_type')
    reader = csv.reader(io.StringIO(decoded, newline=''), strict=True)
    try:
        header = next(reader, [])
        if summary is not None:
            wire_to_canonical = dict(zip(expected, COLUMNS))
            visible = set(header) & wire_to_canonical.keys()
            summary.update(header='invalid', header_columns=len(header),
                           known_field_types={wire_to_canonical[name]:'str' for name in sorted(visible)},
                           missing_fields=[column for name,column in wire_to_canonical.items() if name not in visible],
                           unrecognized_field_count=sum(name not in wire_to_canonical for name in header))
        if (not header or not set(header).intersection(expected)
                or any(not name for name in header) or len(set(header)) != len(header)):
            raise CsvRejected('invalid_header', 'header', line=reader.line_num or None, count=len(header))
        if tuple(header) != expected or tuple(columns) != COLUMNS:
            if summary is not None:
                summary['header'] = 'projection_mismatch'
            raise CsvRejected('unsafe_projection', 'header', line=reader.line_num, count=len(header))
        if summary is not None:
            summary['header'] = 'matched'
        count = 0
        while True:
            line = reader.line_num + 1
            cells = next(reader, None)
            if cells is None:
                if summary is not None:
                    summary['actual_rows'] = count
                return
            if summary is not None:
                summary['observed_rows'] = count + 1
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


def inspect_csv_structure(content, columns, maximum_bytes, maximum_rows, **response):
    """Count only bounded, structurally readable records, without retaining values."""
    summary = dict(encoding='not_checked', header='not_checked', header_columns=None, actual_rows=None,
                   observed_rows=0, known_field_types={}, missing_fields=None, unrecognized_field_count=None)
    try:
        for _ in _projected_rows(content, columns, maximum_bytes, maximum_rows, summary=summary, **response):
            pass
    except CsvRejected:
        pass
    return summary


def csv_value_shape(field, value):
    blank = not value.strip()
    marker = not blank and missing_registry_text(value)
    five_digits = re.fullmatch(r'[0-9]{5}', value) is not None
    ssic = field in {'primary_ssic_code', 'secondary_ssic_code'}
    return dict(length=len(value), empty=value=='', blank=blank, known_missing_marker=marker,
                five_ascii_digits=five_digits,
                anomalous_whitespace=(value!=value.strip() or any(
                    category(char)=='Cf' or char.isspace() and (ssic or char!=' ') for char in value)),
                unknown_format=not (blank or marker or five_digits) if ssic else None)


def validate_rows(content, columns, maximum_bytes, maximum_rows, *, media=None, encoding='',
                  allow_missing_secondary_markers=False, line_numbers=None, filters=None, wire_columns=None):
    rows = []
    seen = set()
    for line, cells in _projected_rows(content,columns,maximum_bytes,maximum_rows,media=media,encoding=encoding,
                                       wire_columns=wire_columns):
        _validate_cells(cells, line, seen, allow_missing_secondary_markers=allow_missing_secondary_markers,
                        filters=filters)
        if allow_missing_secondary_markers and missing_registry_text(cells[7]):
            cells[7]=cells[8]=''
        seen.add(cells[0])
        rows.append(dict(zip(COLUMNS, cells)))
        if line_numbers is not None:
            line_numbers.append(line)
    return rows


def _validate_filters(cells, line, filters=None):
    for index, expected in (FILTERS if filters is None else filters).items():
        if cells[index] != expected:
            raise _field_error('filter_unverified', 'filters', cells, line, index)


def validate_registry_projection(row, *, line, filters, defer_ssic_errors=False):
    """Validate a single nine-field observation, optionally checking other fields before reporting SSIC errors."""
    if set(row) != set(COLUMNS) or any(not isinstance(value, str) for value in row.values()):
        raise CsvRejected('unsafe_projection', 'fields', line=line, count=len(row))
    cells = [row[field] for field in COLUMNS]
    _validate_cells(cells, line, set(), allow_missing_secondary_markers=True, filters=filters,
                    defer_ssic_errors=defer_ssic_errors)
    if missing_registry_text(cells[7]):
        cells[7] = cells[8] = ''
    return dict(zip(COLUMNS, cells))


def _field_error(code, stage, cells, line, index):
    field = COLUMNS[index]
    error = CsvRejected(code, stage, line=line, field=field, count=len(cells))
    error.rejection['value_shape'] = csv_value_shape(field, cells[index])
    if index in (7, 8):
        error.rejection['secondary_pair_missing'] = all(missing_registry_text(value) for value in cells[7:9])
    return error


def _validate_cells(cells, line, seen, *, allow_missing_secondary_markers, filters=None, defer_ssic_errors=False):
    def reject(code, stage, index):
        raise _field_error(code, stage, cells, line, index)

    if not valid_uen(cells[0]):
        reject('invalid_registry_row', 'identity', 0)
    if not cells[1].strip():
        reject('invalid_registry_row', 'identity', 1)
    if cells[0] in seen:
        reject('duplicate_uen', 'deduplication', 0)
    _validate_filters(cells, line, filters)
    invalid_code = None
    if filters is not None and not re.fullmatch(r'[0-9]{5}', cells[5]):
        if not defer_ssic_errors:
            reject('invalid_ssic', 'field_type', 5)
        invalid_code = 5
    invalid_secondary_pair = False
    if allow_missing_secondary_markers and missing_registry_text(cells[7]):
        invalid_secondary_pair = not missing_registry_text(cells[8])
        if invalid_secondary_pair and not defer_ssic_errors:
            reject('invalid_ssic', 'secondary_pair', 8)
    elif cells[7] and not re.fullmatch(r'[0-9]{5}', cells[7]):
        if not defer_ssic_errors:
            reject('invalid_ssic', 'field_type', 7)
        invalid_code = invalid_code or 7
    if cells[4]:
        try:
            if not re.fullmatch(r'[0-9]{4}-[0-9]{2}-[0-9]{2}', cells[4]):
                raise ValueError
            date.fromisoformat(cells[4])
        except ValueError:
            raise _field_error('invalid_registry_date', 'field_type', cells, line, 4) from None
    for index, value in enumerate(cells):
        # The existing registry adapter rejects large values and control characters.
        value = value.strip()
        if len(value) > (500 if index == 1 else 1000) or any(ord(char) < 32 for char in cells[index]):
            reject('invalid_registry_row', 'field_type', index)
    if invalid_code is not None:
        reject('invalid_ssic', 'field_type', invalid_code)
    if invalid_secondary_pair:
        reject('invalid_ssic', 'secondary_pair', 8)
