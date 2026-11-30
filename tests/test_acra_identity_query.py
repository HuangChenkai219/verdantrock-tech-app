"""Synthetic official-style P metadata and bounded Datastore results."""
from datetime import datetime, timezone
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from test_acra_c_metadata import response_data
from test_task5_2_acra_adapter import row
from verdantrock_leads.b2b_sources.acra.adapter import ACRAError
from verdantrock_leads.b2b_sources.acra.collection_plan import IndustryQuery, load_catalog
from verdantrock_leads.b2b_sources.acra.config import load_acra
from verdantrock_leads.b2b_sources.acra.filtered_download import CANDIDATE_COLUMNS
from verdantrock_leads.b2b_sources.acra.identity_query import DatastoreIdentityQuery, IdentityScope, response_structure
from verdantrock_leads.b2b_sources.acra.pinned_csv import CsvRejected
from verdantrock_leads.b2b_sources.acra.rights_revisions import RightsError


NOW = datetime(2026, 11, 30, tzinfo=timezone.utc)


def p_query(*, uen='202612345A', name=None):
    dataset = next(item for item in load_catalog(Path('config')).datasets if item.shard == 'P')
    payload = response_data()
    data = payload['data']
    data.update(datasetId=dataset.dataset_id, name=dataset.name)
    metadata = data['columnMetadata']
    column_ids = {name: f'column_{index}' for index, name in enumerate(metadata['order'])}
    for item in metadata['metaMapping'].values():
        item['dataType'] = 'Text (UEN)' if item['name'] == 'uen' else 'Text'
    metadata['order'] = [column_ids[name] for name in metadata['order']]
    for key in ('map', 'metaMapping'):
        metadata[key] = {column_ids[name]: value for name, value in metadata[key].items()}
    scope = IdentityScope(dataset=dataset, industry=IndustryQuery(side='primary', code='43904'),
                          uen=uen, legal_name=name)
    return DatastoreIdentityQuery(scope, load_acra('config'), json.dumps(payload).encode(), synthetic=True)


def response(query, *, total=1, **updates):
    entity = row(primary_ssic_code='43904', primary_ssic_description='Production of pre-cast components')
    allowed = {field: entity[field] for field in CANDIDATE_COLUMNS.values()}
    allowed.update(updates)
    return json.dumps(dict(success=True, result=dict(resource_id=query.scope.dataset.dataset_id,
        fields=[dict(id=field) for field in CANDIDATE_COLUMNS.values()], records=[allowed], total=total))).encode()


def test_p_exact_uses_public_wire_names_and_industry_guard():
    query = p_query()
    assert query.parameters()['fields'].split(',') == list(CANDIDATE_COLUMNS.values())
    assert json.loads(query.parameters()['filters']) == dict(uen='202612345A', primary_ssic_code='43904',
        entity_type_description='Local Company', entity_status_description='Live Company')
    entities, rows, proof = query.validate_projection(response(query), observed_at=NOW)
    assert entities[0].synthetic and rows[0]['secondary_ssic_code'] == ''
    assert proof['row_count'] == 1 and proof['request_sha256'] == query.request_digest()
    assert '202612345A' not in str(proof)
    with pytest.raises(CsvRejected, match='filter_unverified'):
        query.validate_projection(response(query, primary_ssic_code='23951'), observed_at=NOW)


def test_exact_query_has_no_silent_ambiguous_or_unverified_result():
    query = p_query(uen=None, name='SYNTHETIC CONCRETE PTE. LTD.')
    with pytest.raises(ACRAError, match='identity_ambiguous'):
        query.validate_projection(response(query, total=2), observed_at=NOW)
    with pytest.raises(ACRAError, match='identity_unverified'):
        query.validate_projection(response(query, total=None), observed_at=NOW)
    with pytest.raises(ACRAError, match='schema_changed'):
        query.validate_projection(response(query, address='EXCLUDED'), observed_at=NOW)
    with pytest.raises(ValueError, match='content_out_of_scope'):
        query.validate_projection(response(query, primary_ssic_description='Call +65 6123 4567'), observed_at=NOW)


def test_registered_p_configuration_does_not_grant_data_rights():
    query = p_query()
    rights = SimpleNamespace(permits=lambda industry: industry.code == '23951')
    registry = SimpleNamespace(for_dataset=lambda _: SimpleNamespace(require=lambda: rights))
    with pytest.raises(RightsError, match='source_rights'):
        query.scope.require_data_rights(registry)


def test_datastore_row_key_stays_out_of_committed_fields():
    query = p_query()
    payload = json.loads(response(query, _id=246))
    payload['result']['fields'].insert(0, {'id':'_id','type':'int'})
    _, rows, _ = query.validate_projection(json.dumps(payload).encode(), observed_at=NOW)
    assert set(rows[0]) == set(CANDIDATE_COLUMNS.values())
    payload['result']['records'][0]['_id'] = 'not an integer'
    with pytest.raises(ACRAError, match='schema_changed'):
        query.validate_projection(json.dumps(payload).encode(), observed_at=NOW)


def test_p_datastore_normalizes_known_missing_secondary_pair_before_adaptation():
    query = p_query()
    entities, rows, _ = query.validate_projection(response(query, secondary_ssic_code='na',
        secondary_ssic_description='na'), observed_at=NOW)
    assert entities[0].secondary_ssic_code is None
    assert rows[0]['secondary_ssic_code'] == rows[0]['secondary_ssic_description'] == ''
    with pytest.raises(ValueError, match='invalid_ssic'):
        query.validate_projection(response(query, secondary_ssic_code='???'), observed_at=NOW)


def test_datastore_application_error_has_stable_code_without_content():
    query = p_query()
    payload = b'{"success":false,"error":{"message":"not approved to retain"}}'
    with pytest.raises(ACRAError, match='^datastore_rejected$'):
        query.validate_projection(payload, observed_at=NOW)


def test_response_structure_retains_only_counts_known_keys_and_primitive_types():
    query = p_query()
    payload = json.loads(response(query, hidden_company_property='restricted', secondary_ssic_code=None))
    payload['result']['fields'].append({'id':'hidden_company_property'})
    shape = response_structure(json.dumps(payload).encode())
    assert shape['unrecognized_field_count'] == 1
    assert shape['row_shapes'][0]['extra_count'] == 1
    assert shape['row_shapes'][0]['known_field_types']['secondary_ssic_code'] == 'NoneType'
    assert all(private not in str(shape) for private in ('restricted','hidden_company_property','202612345A'))
    assert response_structure(b'{"success":true,"success":false}') == {'json_object':False}


def test_empty_gov_descriptors_require_independent_exact_row_projection():
    query = p_query()
    payload = json.loads(response(query))
    result = payload['result']
    result['fields'] = [{} for _ in CANDIDATE_COLUMNS]
    raw = json.dumps(payload).encode()
    assert response_structure(raw)['empty_field_descriptors'] == 9
    _, rows, _ = query.validate_projection(raw, observed_at=NOW)
    assert len(rows) == 1

    result['records'][0]['unauthorized'] = 'private'
    with pytest.raises(ACRAError, match='schema_changed'):
        query.validate_projection(json.dumps(payload).encode(), observed_at=NOW)

    result.update(records=[], total=0)
    with pytest.raises(ACRAError, match='schema_changed'):
        query.validate_projection(json.dumps(payload).encode(), observed_at=NOW)
