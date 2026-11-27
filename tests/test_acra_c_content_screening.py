"""Local screening fixtures for the exact ACRA C candidate projection."""

import pytest

from verdantrock_leads.b2b_sources.acra.pinned_csv import COLUMNS, CsvRejected, validate_rows
from test_acra_c_observed_binding import forbid_external_http, observed
from test_task5_2_5_batch import payload


@pytest.mark.parametrize('name', [
    'SYNTHETIC READY-MIX CONCRETE PTE LTD',
    "Tan & O’Connor ® Concrete (Singapore) Pte. Ltd.",
    'MR TAN GROUP PRIVATE LIMITED',
    '8 Marina Boulevard Holdings Pte Ltd',
])
def test_lawful_company_names_are_not_flagged_for_founder_names_or_brands(name):
    from verdantrock_leads.b2b_sources.acra.content_screening import require_screened_rows

    rows = validate_rows(payload(name=name), COLUMNS, 2048, 20)
    assert require_screened_rows(rows) is None


@pytest.mark.parametrize('field,value,outcome,reason', [
    ('entity_name', 'Director: Example Ann', 'out_of_scope', 'individual_detail'),
    ('entity_name', 'TEST ENTITY NRIC: S0000000A', 'out_of_scope', 'identity_document'),
    ('entity_name', 'S0000000A TEST PTE LTD', 'review_required', 'possible_identity_document'),
    ('entity_name', 'Example Ann <unit.test@example.invalid>', 'out_of_scope', 'contact_detail'),
    ('entity_name', 'TEST GROUP PTE LTD +65 8123-0000', 'out_of_scope', 'contact_detail'),
    ('entity_name', 'HOME ADDRESS: 8 EXAMPLE ROAD', 'out_of_scope', 'address_detail'),
    ('entity_name', 'MR EXAMPLE ANN', 'review_required', 'ambiguous_registrant'),
    ('entity_name', 'Example Pte Ltd\u200b', 'review_required', 'obscured_value'),
    ('primary_ssic_description', 'CONCRETE SUPPLY \u00a9 Example Publisher', 'review_required', 'third_party_notice'),
    ('primary_ssic_description', 'Photographic services', 'review_required', 'activity_description_conflict'),
    ('primary_ssic_description', 'Manufacture of ready-mixed concrete', 'pass', None),
    ('secondary_ssic_description', 'Manufacture of cement and lime', 'pass', None),
    ('secondary_ssic_description', 'Private mobile 8123 0000', 'out_of_scope', 'contact_detail'),
    ('home_address', 'example', 'out_of_scope', 'unapproved_field'),
    ('primary_ssic_code', '23959', 'out_of_scope', 'outside_scope'),
])
def test_field_outcomes_are_specific_without_containing_values(field,value,outcome,reason):
    from verdantrock_leads.b2b_sources.acra.content_screening import screen_value

    code='23940' if field.startswith('secondary_') else '23951'
    assert screen_value(field,value,ssic_code=code)==(outcome,reason)


def test_unverified_value_blocks_entire_batch_and_exposes_only_fixed_diagnostics():
    from verdantrock_leads.b2b_sources.acra.content_screening import require_screened_rows

    valid = validate_rows(payload(), COLUMNS, 2048, 20)[0]
    restricted = {**valid, 'uen': '202612346B', 'entity_name': 'TEST ANN (nr ic at example.invalid)'}
    restricted['primary_ssic_description'] = 'Manufacture of concrete. All rights reserved by Example Publisher'
    with pytest.raises(CsvRejected) as result:
        require_screened_rows([valid,restricted])
    rejection=result.value.rejection
    assert rejection['code']=='content_review_required'
    assert rejection['stage']=='content_screening'
    assert rejection['field']=='primary_ssic_description'
    assert rejection['reason']=='third_party_notice'
    text=str(result.value)+str(rejection)
    assert 'Example Publisher' not in text and '202612346B' not in text and 'example.invalid' not in text


def test_extra_raw_value_cannot_hide_in_a_mapping():
    from verdantrock_leads.b2b_sources.acra.content_screening import require_screened_rows

    row = validate_rows(payload(), COLUMNS, 2048, 20)[0]
    with pytest.raises(CsvRejected) as result:
        require_screened_rows([{**row,'owner_unit_test@example.invalid':'excluded'}])
    assert result.value.code=='content_out_of_scope'
    assert result.value.rejection['field'] is None
    assert 'example.invalid' not in str(result.value.rejection)


def test_secondary_keeps_independent_activity_without_overriding_primary_scope():
    from verdantrock_leads.b2b_sources.acra.config import load_acra
    from verdantrock_leads.b2b_sources.acra.content_screening import screen_value

    config=load_acra('config')
    rules=config.ssic.versions[config.ssic_version]
    assert screen_value('secondary_ssic_description','Manufacture of cement, lime and plaster',
                        ssic_code='23940', ssic_rules=rules)==('pass',None)
    assert screen_value('secondary_ssic_description','Wholesale of groceries',
                        ssic_code='23940', ssic_rules=rules)==('review_required','activity_description_conflict')
    assert screen_value('secondary_ssic_description','Wholesale of groceries',
                        ssic_code='46301', ssic_rules=rules)==('pass',None)


@pytest.mark.parametrize('name,code', [
    ('TEST LTD unit.test@example.invalid', 'content_out_of_scope'),
    ('DR EXAMPLE NAME', 'content_review_required'),
])
def test_observed_worker_rejects_the_whole_batch_before_dpapi_or_candidate_write(observed, name, code):
    from verdantrock_leads.b2b_sources.acra.isolated_candidates import CandidateStore
    from verdantrock_leads.worker.observed_acra import read_receipt
    from verdantrock_leads.worker.runtime import Worker

    e = observed
    raw = payload() + payload(uen='202612346B', name=name).splitlines(keepends=True)[1]
    wire = list(e['transport'].responses)
    wire[-2] = (200, raw, {'Content-Type': 'text/csv'})
    e['transport'].replace([(status, content, *([headers['Content-Type']] if headers else []))
                            for status, content, headers in wire])
    store = CandidateStore.initialize_fixture(e['adapter'].database, clock=lambda:e['now'][0])
    identity = e['run']['execution_id']

    assert Worker(e['service'], lease_seconds=90).run_once(execution_id=identity)
    result = e['service'].run(identity)
    assert result['status']=='blocked' and result['error_code']==code
    assert len(e['transport'].calls)==e['service'].budget()['requests']==5
    assert read_receipt(e['store'], identity) is None
    assert not (e['store'].path.parent / 'acra-c-file-evidence').exists()
    with store.connect() as con:
        for table in ('acra_candidates','acra_observations','review_queue','acra_c_candidate_receipts'):
            assert con.execute(f'SELECT count(*) FROM {table}').fetchone()[0]==0
