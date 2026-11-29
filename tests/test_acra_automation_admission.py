from pathlib import Path
import shutil

import pytest

from verdantrock_leads.b2b_sources.acra.automation_admission import profiles
from verdantrock_leads.b2b_sources.acra.collection_plan import load_catalog
from verdantrock_leads.worker.acra_standing import StandingScope


def test_data_registry_and_explicit_automation_admission_are_independent(tmp_path):
    config=Path('config')
    catalog=load_catalog(config)
    assert len(catalog.datasets)==27
    admitted=profiles(config)
    assert [dataset for dataset,_ in admitted.values()]==list(catalog.datasets)
    assert {dataset.shard for dataset,profile in admitted.values()
            if profile.registration_date_type!='discover_documented'}=={'A','C','Others'}
    assert StandingScope(shards=['B']).shards==['B']
    shard=next(row for row in catalog.datasets if row.shard=='B')
    shutil.copyfile(config/'acra_batch_catalog.yaml',tmp_path/'acra_batch_catalog.yaml')
    first=next(row for row in catalog.datasets if row.shard=='A')
    text=f'schema_version: 1\ndatasets:\n  {first.dataset_id}:\n    registration_date_type: Date (YYYY-MM-DD)\n'
    target=tmp_path/'acra_automation_admission.yaml'
    target.write_text(text,encoding='utf-8')
    assert shard.dataset_id not in profiles(tmp_path)
    target.write_text(text+f'  {shard.dataset_id}:\n    registration_date_type: Text\n',encoding='utf-8')
    assert profiles(tmp_path)[shard.dataset_id][0]==shard
    target.write_text(text+'  d_00000000000000000000000000000000:\n    registration_date_type: Text\n',encoding='utf-8')
    with pytest.raises(ValueError,match='unknown_acra_admission_dataset'):
        profiles(tmp_path)


def test_explicit_registration_date_discovery_records_actual_schema(monkeypatch):
    import json

    from test_acra_c_metadata import response_data
    from verdantrock_leads.b2b_sources.acra import automation_admission
    from verdantrock_leads.b2b_sources.acra.filtered_transport import download_body
    from verdantrock_leads.worker.acra_metadata import fingerprint_metadata

    dataset=next(row for row in load_catalog(Path('config')).datasets if row.shard=='B')
    profile=automation_admission.SchemaProfile(registration_date_type='discover_documented')
    monkeypatch.setattr(automation_admission,'profiles',lambda:{dataset.dataset_id:(dataset,profile)})
    body=response_data()
    body['data'].update(datasetId=dataset.dataset_id,name=dataset.name)
    mapping=body['data']['columnMetadata']['metaMapping']
    for field,item in mapping.items():
        item['dataType']='Text (UEN)' if field=='uen' else 'Text'
    columns=download_body(live_company_only=True)['columnNames']

    def observed():
        return fingerprint_metadata(json.dumps(body).encode(),columns,dataset=dataset)

    first=observed()
    mapping['registration_incorporation_date']['dataType']='Date (YYYY-MM-DD)'
    second=observed()
    assert first['full_source_schema_sha256']!=second['full_source_schema_sha256']
    assert first['projected_schema_sha256']!=second['projected_schema_sha256']
    mapping['registration_incorporation_date']['dataType']='Number'
    with pytest.raises(ValueError,match='metadata_projected_types_missing'):
        observed()


def test_all_verified_industry_codes_compile_for_both_exact_filter_sides():
    from datetime import date
    from uuid import uuid4

    from verdantrock_leads.b2b_sources.acra.collection_plan import INDUSTRIES
    from verdantrock_leads.worker.collection_live import LiveCollectionScope, _spec

    dataset=load_catalog(Path('config')).datasets[0]
    for side,position in [('primary',5),('secondary',7)]:
        for code in INDUSTRIES:
            scope=LiveCollectionScope(dataset=dataset,batch_id=uuid4(),daily_requests=30,code=code,side=side)
            spec=_spec(scope,date(2026,11,29))
            assert spec.acra_selection.code==code and spec.acra_selection.side==side
            assert scope.row_filters[position]==code
