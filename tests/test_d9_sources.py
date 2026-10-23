"""Historical REAL map data, memory-only pending-admission DTOs, no transport."""
from pathlib import Path
import pytest
ROOT=Path(__file__).resolve().parents[1]


def sources():
    from verdantrock_leads.lead_collection.retained_places import RetainedPlaces
    return RetainedPlaces(ROOT/'data/leads.sqlite3',ROOT/'data/osm_leads.sqlite3')


@pytest.mark.parametrize('provider,count',[('overture',5),('osm',27)])
def test_real_retained_dto_origin_version_and_permission_separation(provider,count):
    source=sources();batch=source.batch(provider,country_code='MY')
    assert batch.synthetic is False and len(batch.records)==count and batch.network_requests==0
    assert len({r.source_record_id for r in batch.records})==count
    for r in batch.records:
        assert not r.synthetic and r.retained_place.source_provider==provider
        assert r.source_version==r.retained_place.source_version and r.country_code=='MY'
        assert r.fields=={} and r.geometry is None and r.permitted_destinations==[]
        assert r.grant is None and r.evidence_reference and 'business_admission_missing' in r.quality_flags
        if provider=='overture':assert 'field_version_binding_unverified' in r.quality_flags
    assert source.batch(provider,country_code='SG').records==[]


def test_pending_map_dto_cannot_be_relabelled_or_ingested(tmp_path):
    from test_d8_retained import prepared
    from verdantrock_leads.lead_collection.provider_protocol import ProviderBatch
    source,store=prepared(tmp_path);batch=sources().batch('overture',country_code='MY')
    with pytest.raises(ValueError,match='real_retained_required'):store.persist(batch,execution_id='illegal',plan_id='p',actor='w',countries=['MY'])
    payload=batch.model_dump();payload['records'][0]['fields']={'company_name':'fabricated permission'}
    with pytest.raises(ValueError):ProviderBatch.model_validate(payload)
    payload=batch.model_dump();payload['synthetic']=True
    for r in payload['records']:r['synthetic']=True
    with pytest.raises(ValueError):ProviderBatch.model_validate(payload)
    assert store.receipt('sg_acra','illegal') is None


def test_scope_size_and_metadata_only_summary():
    source=sources()
    with pytest.raises(ValueError):source.batch('google_places',country_code='MY')
    with pytest.raises(ValueError,match='record_limit'):source.batch('osm',country_code='MY',max_records=1)
    summary=source.summary(country_code='SG')
    assert summary['business_admission'] is False and summary['network_requests']==0
    assert all(r['allowed_fields']==[] and r['retained_count'] is None for r in summary['providers'])
    assert all('records' not in r for r in summary['providers'])


def test_google_ready_plan_is_not_an_execution_or_billing_authority():
    from verdantrock_leads.lead_collection.collection_readiness import readiness
    from verdantrock_leads.multi_source.google_places import field_mask
    from verdantrock_leads.multi_source.policy import allowed
    result=readiness('SG');google=next(r for r in result['routes'] if r['provider']=='google_places')
    assert google['field_mask']==field_mask('search','ids')[0]=='places.id,nextPageToken'
    assert google['can_execute'] is False and google['max_requests']==1
    assert google['permitted_save_fields']==['source_record_id']
    assert not allowed('google_places','company_name','central',{'google_places':{'central':['*']}})


def test_oversized_retained_input_rejected_before_deserialization(tmp_path,monkeypatch):
    import sqlite3
    from verdantrock_leads.lead_collection.retained_places import RetainedPlaces
    from verdantrock_leads.lead_collection import retained_places
    original=retained_places.read
    def memory_sort(path):
        c=original(path);c.execute('PRAGMA temp_store=MEMORY');return c
    monkeypatch.setattr(retained_places,'read',memory_sort)
    path=tmp_path/'osm.sqlite3'
    with sqlite3.connect(path) as c:
        c.execute('CREATE TABLE osm_records(source_record_id TEXT,content_json TEXT)')
        c.execute('INSERT INTO osm_records VALUES(?,?)',('node/oversized','x'*2097153))
    with pytest.raises(ValueError,match='byte_limit'):
        RetainedPlaces(tmp_path/'unused',path).batch('osm',country_code='MY')
