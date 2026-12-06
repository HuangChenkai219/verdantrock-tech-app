from datetime import date
import json

import pytest

from verdantrock_leads.lead_collection.sg_bca import DATASET_ID, FIELDS, request_plan, validate_response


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


@pytest.mark.parametrize('changed', [
    {'uen_no':'203099999B'}, {'additional_info':'UNAPPROVED_BCA_FIXTURE'},
    {'expiry_date':'31/02/2030'}, {'workhead':'\u0000extra'}, {'grade':None},
])
def test_unapproved_or_malformed_business_response_is_rejected(changed):
    with pytest.raises(ValueError) as error:
        validate_response(encode(document(record(**changed))), uen=UEN)
    assert 'UNAPPROVED_BCA_FIXTURE' not in str(error.value)


def test_fails_closed_on_invalid_envelope_and_duplicate_rows():
    wrong_dataset = document(record())
    wrong_dataset['result']['resource_id'] = 'unapproved-fixture'
    for raw in (encode(wrong_dataset), b'{"success": true, "success": false}',
                encode(document(record(), record(_id=2))), encode(document(*[record()] * 11)),
                b' ' * (262144 + 1)):
        with pytest.raises(ValueError):
            validate_response(raw, uen=UEN)
