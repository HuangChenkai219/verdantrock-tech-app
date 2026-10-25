"""D19 registration checks; no real upload or business approval is issued."""
import pytest
from verdantrock_leads.lead_collection import acra_csv as csv
from test_d19_csv_api import client_for, publication, environment


def test_registered_real_file_requires_exact_new_classification_and_metadata():
    assert hasattr(csv,'registered_asset'),'D19 needs an explicit registered asset contract'
    asset=csv.registered_asset()
    assert asset['sha256']=='f95687759df45b5fc1c1995953ba861294882f8f86d20852799c9f7de9afa547'
    metadata={k:asset[k] for k in ('dataset_id','source_url','source_version','downloaded_at','license_url','classification')}
    model=csv.CsvMetadata.model_validate(metadata)
    value={'synthetic':False,'metadata':model.model_dump(mode='json'),'file_sha256':asset['sha256'],'bytes':asset['size']}
    csv.validate_registered_asset(value)
    for key,bad in [('file_sha256','0'*64),('bytes',1),('synthetic',True)]:
        with pytest.raises(ValueError):csv.validate_registered_asset({**value,key:bad})
    for key,bad in [('source_version','unknown'),('downloaded_at','2026-10-25T05:14:00Z'),('classification','user_supplied_official_claim')]:
        with pytest.raises(ValueError):csv.validate_registered_asset({**value,'metadata':{**value['metadata'],key:bad}})


def test_registration_is_not_a_seal_or_worker_authorization():
    assert hasattr(csv,'registered_asset')
    asset=csv.registered_asset()
    assert asset['classification']=='real_official_csv'
    assert asset['business_seal_authorized'] is False and asset['worker_write_authorized'] is False


def test_api_rejects_unregistered_real_claim_before_creating_pending(publication):
    import json
    from uuid import uuid4
    client, headers = client_for(publication)
    asset = csv.registered_asset()
    metadata = {k: asset[k] for k in ('dataset_id', 'source_url', 'source_version', 'downloaded_at', 'license_url', 'classification')}
    for changes in ({'Content-Length': '1'}, {'X-Content-SHA256': '0' * 64},
                    {'X-ACRA-CSV-Metadata': json.dumps({**metadata, 'classification': 'user_supplied_official_claim'})}):
        response = client.post('/v1/experience/acra-csv/receive', content=b'x', headers={
            **headers, 'Content-Type': 'text/csv', 'Idempotency-Key': str(uuid4()),
            'Content-Length': str(asset['size']), 'X-Content-SHA256': asset['sha256'],
            'X-ACRA-CSV-Metadata': json.dumps(metadata), **changes})
        assert response.status_code == 422, response.text
    assert publication['m'].list('acra_csv_pending')['items'] == []
    assert publication['m'].list('acra_observation_seal')['items'] == []
