import csv
from hashlib import sha256
from io import BytesIO, StringIO
from pathlib import Path
from types import SimpleNamespace

import pytest

from test_acra_collection import shard_fixture
from verdantrock_leads.b2b_sources.acra.collection_plan import IndustryQuery, load_catalog
from verdantrock_leads.b2b_sources.acra.pinned_csv import CsvRejected
from verdantrock_leads.b2b_sources.acra import wide_projection
from verdantrock_leads.b2b_sources.acra.wide_projection import PARSER_VERSION, WideProjectionScope, scan_wide_projection
from verdantrock_leads.response_diagnostics import ResponseFingerprint


@pytest.fixture
def scope():
    dataset = next(profile for profile in load_catalog(Path('config')).datasets if profile.shard == 'Others')
    schema, _ = shard_fixture(dataset, variation=True)
    return WideProjectionScope(schema_profile=schema,
        queries=(IndustryQuery(code='23951'), IndustryQuery(code='43904', side='secondary')),
        maximum_bytes=8_192, maximum_scanned_rows=8, maximum_matching_rows=3)


def make_csv(scope, *rows, columns=None):
    output = StringIO(newline='')
    writer = csv.writer(output)
    writer.writerow(columns if columns is not None else scope.schema_profile.columns)
    writer.writerows(rows)
    return output.getvalue().encode('utf-8-sig')


def company(number=1, primary='23951', secondary='43904'):
    return [f'2026{number:05d}A', 'SYNTHETIC CONCRETE PTE LTD', 'Local Company', 'Live Company', '2026-01-02',
            primary, 'Production of concrete', secondary, 'Manufacture of concrete' if secondary != 'N.A.' else 'N.A.']


def receive(body):
    return ResponseFingerprint.from_body(execution_id='wide-fixture', usage_id=1, format='csv',
        parser_version=PARSER_VERSION, http_status=200, content_type='text/csv; charset=utf-8', body=body)


def test_wide_receive_checkpoints_actual_bytes_before_csv_decode(scope, monkeypatch):
    raw = make_csv(scope, company())
    fingerprints = []
    original_scan = wide_projection.scan_wide_projection

    def scan(*args, **kwargs):
        assert fingerprints == [receive(raw)]
        return original_scan(*args, **kwargs)

    class Chunked(BytesIO):
        def read(self, size):
            assert size > 0
            return super().read(min(size, 11))

    response = SimpleNamespace(status_code=200, raw=Chunked(raw), headers={
        'Content-Type': 'text/csv; filename=PRIVATE.csv', 'Content-Length': str(len(raw)),
    })
    monkeypatch.setattr(wide_projection, 'scan_wide_projection', scan)
    result = wide_projection.receive_wide_projection(response, scope, execution_id='wide-fixture', usage_id=1,
                                                      checkpoint=fingerprints.append)
    assert result.scanned_rows == 1
    assert result.source_completeness == 'UNKNOWN'
    assert 'PRIVATE' not in str(fingerprints)


@pytest.mark.parametrize(('adjust', 'error', 'body_state', 'received_bytes'), [
    ({'Content-Length': '9000'}, 'file_size_limit', 'too_large', 0),
    ({'Content-Length': '1'}, 'invalid_content_length', 'incomplete', None),
    ({'Content-Length': 'bad-length'}, 'invalid_content_length', 'not_captured', 0),
    ({'Content-Range': 'bytes 0-149/500'}, 'unexpected_content_range', 'not_captured', 0),
    ({'Content-Encoding': 'gzip'}, 'unsupported_encoding', 'unsupported_encoding', 0),
    ({'Content-Type': 'text/html'}, 'non_csv_response', 'not_captured', 0),
])
def test_wide_receive_rejects_unsafe_http_evidence(scope, adjust, error, body_state, received_bytes):
    raw = make_csv(scope, company())
    fingerprints = []
    response = SimpleNamespace(status_code=200, raw=BytesIO(raw), headers={
        'Content-Type': 'text/csv', 'Content-Length': str(len(raw)), **adjust,
    })
    with pytest.raises(CsvRejected, match=error):
        wide_projection.receive_wide_projection(response, scope, execution_id='wide-fixture', usage_id=1,
                                                checkpoint=fingerprints.append)
    assert fingerprints[0].body_state == body_state
    assert fingerprints[0].body_bytes == (len(raw) if received_bytes is None else received_bytes)
    assert fingerprints[0].body_sha256 is None


def test_wide_receive_checkpoints_unknown_break_with_no_digest(scope):
    fingerprints = []

    class Interrupted:
        def __init__(self):
            self.first = True

        def read(self, _):
            if self.first:
                self.first = False
                return b'prefix'
            raise TimeoutError('private diagnostic')

    response = SimpleNamespace(status_code=200, raw=Interrupted(), headers={'Content-Type': 'text/csv'})
    with pytest.raises(CsvRejected, match='response_read') as error:
        wide_projection.receive_wide_projection(response, scope, execution_id='wide-fixture', usage_id=1,
                                                checkpoint=fingerprints.append)
    assert len(fingerprints) == 1
    assert fingerprints[0].body_state == 'incomplete'
    assert fingerprints[0].body_bytes == 6
    assert fingerprints[0].body_sha256 is None
    assert 'private' not in str(error.value)


def test_wide_receive_uses_reviewed_deadline_and_preserves_safe_partial_metrics(scope, monkeypatch):
    from verdantrock_leads.b2b_sources.acra import filtered_transport

    now = [100.0]
    monkeypatch.setattr(filtered_transport.time, 'monotonic', lambda: now[0])
    measured = type(scope).model_validate(scope.model_dump() | {'receive_timeout_seconds': 360})
    received, diagnostics = [], []

    class SlowBody:
        def read(self, _):
            now[0] += 181.0
            return b'123'

    response = SimpleNamespace(status_code=200, raw=SlowBody(), headers={'Content-Type': 'text/csv', 'Content-Length': '50'})
    with pytest.raises(CsvRejected, match='time_limit'):
        wide_projection.receive_wide_projection(response, measured, execution_id='bounded', usage_id=1,
            checkpoint=received.append, transport_diagnostic=diagnostics.append)
    assert received[0].body_state == 'incomplete' and received[0].body_bytes == 6
    assert diagnostics == [{'code': 'local_body_deadline', 'declared_bytes': 50, 'received_bytes': 6,
                            'body_elapsed_ms': 362000, 'deadline_ms': 360000}]


def test_preview_separates_received_scope_from_local_union(scope):
    preview = scope.review_preview()
    assert preview['request_body']['columnNames'] == list(scope.schema_profile.columns)
    assert preview['request_body']['filters'] == [
        {'columnName':'entity_type_description','type':'EQ','value':'Local Company'},
        {'columnName':'entity_status_description','type':'EQ','value':'Live Company'},
    ]
    assert preview['worst_case_requests'] == {'wide':6, 'one_eq_per_industry_and_side':12}
    assert preview['volume']['file_read_idle_seconds'] == 45
    short = scope.model_copy(update={'receive_timeout_seconds': 30})
    assert short.review_preview()['volume']['file_read_idle_seconds'] == 30
    assert preview['requires_separate_wide_receive_authority'] and not preview['can_execute']
    assert scope.model_copy(update={'queries':tuple(reversed(scope.queries))}).review_preview() == preview


def test_stream_selects_local_union_once_without_retaining_nonmatches(scope):
    rows = [company(1), company(2, '41001', '43904'), company(3, '41001', 'N.A.'), company(4, '23951', 'N.A.')]
    raw = make_csv(scope,*rows)

    class ReadLineOnly(BytesIO):
        def read(self,*args):
            pytest.fail('wide scan attempted to materialize the entire file')

    result = scan_wide_projection(ReadLineOnly(raw), scope, received=receive(raw))
    assert result.scanned_rows == 4
    assert result.received_sha256 == sha256(raw).hexdigest()
    assert result.received_bytes == len(raw)
    assert result.matches_by_query == {'primary:23951':2, 'secondary:43904':2}
    assert [row['uen'] for row in result.rows] == [rows[n][0] for n in (0,1,3)]
    assert result.rows[-1]['secondary_ssic_code'] == ''
    assert result.source_completeness == 'UNKNOWN'
    assert rows[0][0] not in repr(result)


def test_documented_wide_scope_excludes_only_inconsistent_secondary_pair(scope):
    from verdantrock_leads.b2b_sources.acra.wide_projection import WideDatasetSchema

    documented = scope.model_copy(update={'schema_profile': WideDatasetSchema(dataset=scope.schema_profile.dataset)})
    discarded = company(1, '23951', 'N.A.')
    discarded[8] = 'UNVERIFIED SECONDARY DESCRIPTION'
    kept = company(2)
    raw = make_csv(documented, discarded, kept)
    result = scan_wide_projection(BytesIO(raw), documented, received=receive(raw))
    assert result.scanned_rows == 2 and result.source_completeness == 'UNKNOWN'
    assert result.measurement_status == 'PARTIAL'
    assert result.excluded_rows_by_reason == {'secondary_description_without_code': 1}
    assert result.matches_by_query == {'primary:23951': 1, 'secondary:43904': 1}
    assert [row['uen'] for row in result.rows] == [kept[0]]
    assert result.received_sha256 == sha256(raw).hexdigest()
    assert discarded[8] not in repr(result)
    with pytest.raises(CsvRejected, match='csv_evidence_mismatch'):
        scan_wide_projection(BytesIO(raw), documented, received=receive(raw.replace(b'UNVERIFIED', b'UNOBSERVED')))

    strict_raw = make_csv(scope, discarded, kept)
    with pytest.raises(CsvRejected, match='invalid_ssic'):
        scan_wide_projection(BytesIO(strict_raw), scope, received=receive(strict_raw))

    discarded[4] = 'invalid-date'
    corrupt = make_csv(documented, discarded, kept)
    with pytest.raises(CsvRejected, match='invalid_registry_date'):
        scan_wide_projection(BytesIO(corrupt), documented, received=receive(corrupt))


def test_wide_scan_fails_closed_on_unknown_fields_and_unbound_or_over_budget_body(scope):
    raw = make_csv(scope, company(), columns=(*scope.schema_profile.columns,'extra'))
    with pytest.raises(CsvRejected,match='unsafe_projection'):
        scan_wide_projection(BytesIO(raw),scope,received=receive(raw))
    raw = make_csv(scope, company())
    with pytest.raises(CsvRejected,match='file_size_limit'):
        scan_wide_projection(BytesIO(raw),scope.model_copy(update={'maximum_bytes':1}),received=receive(raw))
    with pytest.raises(CsvRejected,match='csv_evidence_mismatch'):
        scan_wide_projection(BytesIO(raw),scope,received=receive(raw.replace(b'SYNTHETIC',b'SIMULATED')))
    with pytest.raises(CsvRejected,match='row_limit'):
        scan_wide_projection(BytesIO(raw + raw.splitlines(keepends=True)[1]),scope.model_copy(
            update={'maximum_matching_rows':1}),received=receive(raw + raw.splitlines(keepends=True)[1]))


def test_wide_scope_quarantines_bounded_malformed_ssic_without_coercion(scope):
    documented = scope.model_copy(update={'schema_profile': wide_projection.WideDatasetSchema(dataset=scope.schema_profile.dataset)})
    incomplete_primary = company(1, primary='3951')
    incomplete_secondary = company(2, secondary='3904')
    kept = company(3)
    body = make_csv(documented, incomplete_primary, incomplete_secondary, kept)
    result = scan_wide_projection(BytesIO(body), documented, received=receive(body))

    assert result.scanned_rows == 3 and result.measurement_status == 'PARTIAL'
    assert result.excluded_rows_by_reason == {'invalid_primary_ssic_code': 1, 'invalid_secondary_ssic_code': 1}
    assert [row['uen'] for row in result.rows] == [kept[0]]
    assert result.matches_by_query == {'primary:23951': 1, 'secondary:43904': 1}
    strict_body = make_csv(scope, incomplete_primary, incomplete_secondary, kept)
    with pytest.raises(CsvRejected, match='invalid_ssic'):
        scan_wide_projection(BytesIO(strict_body), scope, received=receive(strict_body))


def test_current_wide_revision_reports_description_layout_rejection_without_content(scope):
    documented = scope.model_copy(update={'schema_profile': wide_projection.WideDatasetSchema(dataset=scope.schema_profile.dataset)})
    wrapped = company(1)
    wrapped[6] = 'MANUFACTURE OF READY-MIX\r\nCONCRETE'
    kept = company(2)
    body = make_csv(documented, wrapped, kept)
    with pytest.raises(CsvRejected, match='invalid_registry_row') as caught:
        scan_wide_projection(BytesIO(body), documented, received=receive(body))
    assert caught.value.rejection['field']=='primary_ssic_description'
    assert caught.value.rejection['value_shape']['anomalous_whitespace']
    assert 'MANUFACTURE OF READY-MIX' not in repr(caught.value.rejection)

    wrapped[6] = 'MANUFACTURE\001OF READY-MIX CONCRETE'
    body = make_csv(documented, wrapped, kept)
    with pytest.raises(CsvRejected, match='invalid_registry_row'):
        scan_wide_projection(BytesIO(body), documented, received=receive(body))
    wrapped[6] = 'CONTROLLED\r\nmail@example.invalid'
    body = make_csv(documented, wrapped, kept)
    with pytest.raises(CsvRejected, match='invalid_registry_row'):
        scan_wide_projection(BytesIO(body), documented, received=receive(body))


def test_current_wide_revision_reports_possible_address_without_content(scope):
    documented = scope.model_copy(update={'schema_profile': wide_projection.WideDatasetSchema(dataset=scope.schema_profile.dataset)})
    ambiguous = company(1)
    ambiguous[6] = 'MANUFACTURING IN SINGAPORE 123456'
    kept = company(2)
    body = make_csv(documented, ambiguous, kept)
    with pytest.raises(CsvRejected, match='content_review_required') as caught:
        scan_wide_projection(BytesIO(body), documented, received=receive(body))
    assert caught.value.rejection['field']=='primary_ssic_description'
    assert caught.value.rejection['reason']=='possible_address'
    assert '123456' not in repr(caught.value.rejection)

    kept[6] = 'address: RESTRICTED'
    body = make_csv(documented, kept)
    with pytest.raises(CsvRejected, match='content_out_of_scope'):
        scan_wide_projection(BytesIO(body), documented, received=receive(body))


@pytest.mark.parametrize(('index','value','code'), [
    (1, 'SYNTHETIC CONTACT +65 6123 4567', 'content_out_of_scope'),
    (2, 'Sole Proprietorship', 'filter_unverified'),
    (4, '2026-02-31', 'invalid_registry_date'),
    (7, 'hidden@example.invalid', 'invalid_ssic'),
])
def test_wide_scope_keeps_other_checks_when_primary_ssic_is_invalid(scope, index, value, code):
    documented = scope.model_copy(update={'schema_profile': wide_projection.WideDatasetSchema(dataset=scope.schema_profile.dataset)})
    row = company(primary='3951')
    row[index] = value
    body = make_csv(documented, row, company(2))
    with pytest.raises(CsvRejected, match=code) as caught:
        scan_wide_projection(BytesIO(body), documented, received=receive(body))
    assert value not in str(caught.value.rejection)


@pytest.mark.parametrize('previous_version', wide_projection.REPLAYABLE_PARSER_VERSIONS)
def test_explicit_replay_verifies_legacy_capture_before_parsing(scope, previous_version):
    raw = make_csv(scope, company())
    previous = receive(raw).model_copy(update={'parser_version': previous_version})
    with pytest.raises(CsvRejected, match='csv_evidence_mismatch'):
        scan_wide_projection(BytesIO(raw), scope, received=previous)

    result = scan_wide_projection(BytesIO(raw), scope, received=previous, replay_legacy_capture=True)
    assert result.scanned_rows == 1 and result.received_sha256 == previous.body_sha256

    class CannotParse(BytesIO):
        def readline(self, *_):
            pytest.fail('modified evidence was handed to the CSV decoder')

    with pytest.raises(CsvRejected, match='csv_evidence_mismatch'):
        scan_wide_projection(CannotParse(raw.replace(b'SYNTHETIC', b'SIMULATED')), scope,
                             received=previous, replay_legacy_capture=True)


def test_documented_wide_scan_counts_independent_row_dispositions(scope):
    from verdantrock_leads.b2b_sources.acra.wide_projection import WideDatasetSchema

    documented = scope.model_copy(update={'schema_profile': WideDatasetSchema(dataset=scope.schema_profile.dataset)})
    # A valid official companion code and title can miss the legacy lexical heuristics.
    official_companion = company(1, '56111', '43904')
    official_companion[6] = 'Restaurants'
    ambiguous = company(2)
    ambiguous[6] = 'Unverified company description'
    secondary_pair = company(3, '23951', 'N.A.')
    secondary_pair[8] = 'Unverified secondary description'
    non_target = company(4, '41001', 'N.A.')
    kept = company(5)
    body = make_csv(documented, official_companion, ambiguous, secondary_pair, non_target, kept, kept)

    result = scan_wide_projection(BytesIO(body), documented, received=receive(body))

    assert result.scanned_rows == 6
    assert result.non_target_rows == 1
    assert result.duplicate_rows == 1
    assert result.excluded_rows_by_reason == {'secondary_description_without_code': 1,
                                           'primary_ssic_description_conflict': 1}
    assert result.review_required_rows == 1
    assert [row['uen'] for row in result.rows] == [official_companion[0], kept[0]]
    assert result.matches_by_query == {'primary:23951': 1, 'secondary:43904': 2}
    assert result.measurement_status == 'PARTIAL' and result.source_completeness == 'UNKNOWN'
    assert result.scanned_rows == result.non_target_rows + result.duplicate_rows + len(result.rows) + sum(result.excluded_rows_by_reason.values())


def test_documented_wide_scan_stops_on_sensitive_content_and_conflicting_duplicate(scope):
    from verdantrock_leads.b2b_sources.acra.wide_projection import WideDatasetSchema

    documented = scope.model_copy(update={'schema_profile': WideDatasetSchema(dataset=scope.schema_profile.dataset)})
    sensitive = company(1)
    sensitive[6] = 'Unverified company description'
    sensitive[7] = '56111'
    sensitive[8] = 'OFFICE ADDRESS: CONCEALED TEST CONTACT'
    body = make_csv(documented, company(2), sensitive)
    with pytest.raises(CsvRejected, match='content_out_of_scope'):
        scan_wide_projection(BytesIO(body), documented, received=receive(body))

    changed = company(3)
    changed[1] = 'ANOTHER SYNTHETIC PTE LTD'
    body = make_csv(documented, company(3), changed)
    with pytest.raises(CsvRejected, match='duplicate_uen'):
        scan_wide_projection(BytesIO(body), documented, received=receive(body))


def test_matched_rows_keep_existing_content_and_company_checks(scope):
    row = company()
    row[1] = 'SYNTHETIC CONTACT +65 6123 4567'
    raw = make_csv(scope,row)
    with pytest.raises(CsvRejected,match='content_out_of_scope') as caught:
        scan_wide_projection(BytesIO(raw),scope,received=receive(raw))
    assert '6123' not in str(caught.value.rejection)

    row[1] = 'SYNTHETIC CONCRETE PTE LTD'
    row[2] = 'Foreign Company'
    raw = make_csv(scope,row)
    with pytest.raises(CsvRejected,match='filter_unverified'):
        scan_wide_projection(BytesIO(raw),scope,received=receive(raw))
