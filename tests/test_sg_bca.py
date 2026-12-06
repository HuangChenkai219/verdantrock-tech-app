from datetime import date
import json

import pytest

from verdantrock_leads.lead_collection.sg_bca import (
    DATASET_ID, FIELDS, DirectoryProjectionError, request_plan, validate_response,
)


UEN = '203099999A'


def document(*records, total=None):
    result = dict(resource_id=DATASET_ID, fields=[{'id': column} for column in (*FIELDS, '_id')],
                  limit=10, records=list(records))
    if total is not None:
        result['total'] = total
    return {'success': True, 'result': result}


def record(**update):
    return dict({'uen_no': UEN, 'workhead': 'CR06', 'grade': 'Single Grade',
                 'expiry_date': '01/07/2030', '_id': 1}, **update)


def encode(value):
    return json.dumps(value).encode('utf-8')


def test_query_is_fixed_to_one_dataset_one_uen_and_four_fields():
    plan = request_plan(UEN)
    assert plan['method'] == 'GET'
    assert plan['endpoint'] == 'https://data.gov.sg/api/action/datastore_search'
    assert plan['parameters'] == dict(resource_id=DATASET_ID, limit=10, offset=0,
        fields='uen_no,workhead,grade,expiry_date', filters=json.dumps({'uen_no': UEN}, separators=(',', ':')))
    assert plan['maximum_requests'] == 1 and plan['can_execute'] is False
    assert plan['retries'] == 0 and plan['redirects'] is False and plan['pagination'] is False
    with pytest.raises(ValueError, match='bca_invalid_uen'):
        request_plan(UEN + '&limit=200')


def test_retains_multiple_workheads_and_open_ended_scope_as_directory_evidence():
    content = document(record(), record(workhead='CW01', grade='A1', _id=2), total=14)
    page = validate_response(encode(content), uen=UEN)
    assert page.records[0].expiry_date == date(2030, 7, 1)
    assert page.records[0].grade == 'Single Grade'
    assert page.records[1].workhead == 'CW01'
    assert page.possibly_truncated is True
    assert not hasattr(page.records[0], '_id')
    assert validate_response(encode(document(total=0)), uen=UEN).records == ()


def test_zero_records_accepts_openapi_empty_descriptors_without_inventing_records():
    response = document(total=0)
    response['result']['fields'] = []
    page = validate_response(encode(response), uen=UEN)
    assert page.records == () and not page.possibly_truncated
    response['result']['total'] = 1
    with pytest.raises(ValueError, match='bca_descriptor_scope'):
        validate_response(encode(response), uen=UEN)
    response['result']['total'] = 0
    response['result']['records'] = [record()]
    with pytest.raises(ValueError):
        validate_response(encode(response), uen=UEN)


@pytest.mark.parametrize('total', [None, 0])
def test_empty_page_with_four_opaque_descriptors_does_not_claim_projected_columns(total):
    # The real response diagnostic records four invalid descriptor IDs and no rows;
    # raw descriptor contents were not retained.
    response = document(total=total)
    response['result']['fields'] = [{'type':'text'} for _ in FIELDS]
    page = validate_response(encode(response), uen=UEN)
    assert page.records == () and not page.possibly_truncated
    assert page.descriptor_projection_verified is False
    response['result']['total'] = 1
    with pytest.raises(ValueError, match='bca_descriptor_id_invalid'):
        validate_response(encode(response), uen=UEN)
    response['result'].update(total=1, records=[record()])
    with pytest.raises(ValueError, match='bca_descriptor_id_invalid'):
        validate_response(encode(response), uen=UEN)


def test_projected_descriptors_may_omit_system_row_number_but_rows_remain_strict():
    response = document(record())
    response['result']['fields'].pop()
    page = validate_response(encode(response), uen=UEN)
    assert len(page.records) == 1 and not hasattr(page.records[0], '_id')
    response['result']['records'][0]['_id'] = True
    with pytest.raises(DirectoryProjectionError, match='bca_row_system_id'):
        validate_response(encode(response), uen=UEN)


def test_actual_four_empty_projected_descriptors_require_exact_nonempty_rows():
    row = record(workhead='SY01B', grade='L6')
    row.pop('_id')
    response = document(row, total=1)
    response['result']['fields'] = [{}, {}, {}, {}]
    page = validate_response(encode(response), uen=UEN)
    assert [(value.uen_no, value.workhead, value.grade) for value in page.records] == [(UEN, 'SY01B', 'L6')]
    assert page.descriptor_projection_verified is False
    row['contact'] = 'unapproved'
    with pytest.raises(DirectoryProjectionError, match='bca_row_scope'):
        validate_response(encode(response), uen=UEN)
    del row['contact']
    row['uen_no'] = '203099999B'
    with pytest.raises(ValueError, match='bca_response_scope'):
        validate_response(encode(response), uen=UEN)


@pytest.mark.parametrize('changed', [
    {'uen_no':'203099999B'}, {'additional_info':'UNAPPROVED_BCA_FIXTURE'},
    {'expiry_date':'31/02/2030'}, {'workhead':'\u0000extra'}, {'grade':None},
])
def test_unapproved_or_malformed_business_response_is_rejected(changed):
    with pytest.raises(ValueError) as error:
        validate_response(encode(document(record(**changed))), uen=UEN)
    assert 'UNAPPROVED_BCA_FIXTURE' not in str(error.value)


@pytest.mark.parametrize(('change', 'error'), [
    ('descriptor_id', 'bca_descriptor_id_invalid'),
    ('descriptor_duplicate', 'bca_descriptor_duplicate'),
    ('descriptor_scope', 'bca_descriptor_scope'),
    ('row_scope', 'bca_row_scope'),
    ('row_system_id', 'bca_row_system_id'),
])
def test_projection_diagnostics_distinguish_shapes_without_retaining_provider_names_or_values(change, error):
    payload = document(record())
    fields = payload['result']['fields']
    fields[0]['type'] = 'private_faked_type'
    row = payload['result']['records'][0]
    if change == 'descriptor_id':
        fields[-1]['id'] = None
    elif change == 'descriptor_duplicate':
        fields.append({'id': fields[0]['id']})
    elif change == 'descriptor_scope':
        fields[-2]['id'] = 'private_faked_column'
    elif change == 'row_scope':
        row['private_faked_column'] = 'private_faked_value'
    else:
        row['_id'] = 'private_faked_id'

    with pytest.raises(DirectoryProjectionError, match=error) as failure:
        validate_response(encode(payload), uen=UEN)
    structure = failure.value.structure
    assert structure['descriptor_count'] == len(fields) and structure['record_count'] == 1
    assert 'private_faked_' not in str(structure) and UEN not in str(structure)
    if change == 'row_scope':
        assert structure['rejected_row']['unknown_field_count'] == 1
    if change == 'descriptor_scope':
        assert structure['unknown_descriptor_count'] == 1
        assert structure['missing_required_descriptors'] == ['expiry_date']


def test_fails_closed_on_invalid_envelope_and_duplicate_rows():
    wrong_dataset = document(record())
    wrong_dataset['result']['resource_id'] = 'unapproved-fixture'
    for raw in (encode(wrong_dataset), b'{"success": true, "success": false}',
                encode(document(record(), record(_id=2))), encode(document(*[record()] * 11)),
                b' ' * (262144 + 1)):
        with pytest.raises(ValueError):
            validate_response(raw, uen=UEN)
