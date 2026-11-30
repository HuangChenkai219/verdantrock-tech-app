import csv
from hashlib import sha256
from io import BytesIO, StringIO
from pathlib import Path

import pytest

from test_acra_collection import shard_fixture
from verdantrock_leads.b2b_sources.acra.collection_plan import IndustryQuery, load_catalog
from verdantrock_leads.b2b_sources.acra.pinned_csv import CsvRejected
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


def test_preview_separates_received_scope_from_local_union(scope):
    preview = scope.review_preview()
    assert preview['request_body']['columnNames'] == list(scope.schema_profile.columns)
    assert preview['request_body']['filters'] == [
        {'columnName':'entity_type_description','type':'EQ','value':'Local Company'},
        {'columnName':'entity_status_description','type':'EQ','value':'Live Company'},
    ]
    assert preview['worst_case_requests'] == {'wide':6, 'one_eq_per_industry_and_side':12}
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
