"""Synthetic file ingress demonstrates the offline business path, not live coverage."""
from datetime import datetime, timezone
from hashlib import sha256
import json

import pytest
from sqlalchemy import select,func
from sqlalchemy.orm import Session

from test_m1_application import stores
from test_m1_3_overture import grant,service
from verdantrock_leads.lead_collection.map_sample import MapSampleManifest
from verdantrock_leads.lead_collection.errors import LeadError
from verdantrock_leads.lead_collection.contracts import LeadQuery
from verdantrock_leads.models import Company, SourceRecord


def sample(stores,tmp_path,**changes):
    item=dict(id='fixture-poi',version=1,names={'primary':'SYNTHETIC CONCRETE PTE. LTD.'},
        bbox=dict(xmin=103.76,xmax=103.76,ymin=1.35,ymax=1.35),
        sources=[dict(property='',dataset='meta',license='CDLA-Permissive-2.0')],
        addresses=[dict(country='SG',freeform='SYNTHETIC ADDRESS')],basic_category='concrete_manufacturer')
    item.update(changes)
    raw=json.dumps([item]).encode();file=tmp_path/'sample.json';file.write_bytes(raw)
    manifest=MapSampleManifest(source_version='fixture-release',
        source_url='https://overturemaps-us-west-2.s3.amazonaws.com/release/fixture-release/theme=places/type=place/fixture.parquet',
        sha256=sha256(raw).hexdigest(),received_at=datetime.now(timezone.utc),synthetic=True,
        source_authorization_reference='SYNTHETIC OFFLINE FILE ONLY')
    return file,manifest


def test_bounded_sample_adapts_v2_and_duplicate_import_has_no_new_subject(stores,tmp_path):
    app=service(stores);file,manifest=sample(stores,tmp_path)
    assert app.import_map_sample(file,manifest)['outcomes']['new']==1
    before=app.query(LeadQuery(provider='overture')).items[0]
    result=app.import_map_sample(file,manifest)
    after=app.query(LeadQuery(provider='overture')).items[0]
    assert result['network_requests']==0 and result['synthetic'] is True
    assert result['outcomes']['duplicate']==1 and result['regional_coverage']=='unknown'
    assert before==after and after.geometry and after.kind=='map_place'
    assert app.suggestions(stores['candidate_id'])[-1]['place_provider']=='overture'
    with Session(stores['engine']) as s:
        assert s.scalar(select(func.count()).select_from(Company))==1


@pytest.mark.parametrize('extra',[{'phones':['UNAPPROVED']},
    {'addresses':[dict(country='MY')]},
    {'bbox':dict(xmin=103.76,xmax=103.77,ymin=1.35,ymax=1.36)},
    {'sources':[dict(property='',dataset='unknown',license='unknown')]}])
def test_unapproved_fields_country_geometry_or_rights_reject_before_staging(stores,tmp_path,extra):
    app=service(stores);file,manifest=sample(stores,tmp_path,**extra)
    with pytest.raises(LeadError):app.import_map_sample(file,manifest)
    assert app.query(LeadQuery(provider='overture')).items==[]


def test_hash_record_byte_and_revision_limits_fail_closed(stores,tmp_path):
    app=service(stores);file,manifest=sample(stores,tmp_path)
    with pytest.raises(LeadError,match='invalid_input'):
        app.import_map_sample(file,manifest.model_copy(update={'sha256':'0'*64}))
    original=file.read_bytes(); data=json.loads(original)
    file.write_text(json.dumps(data*101),encoding='utf8')
    with pytest.raises(LeadError,match='resource_limit'):
        app.import_map_sample(file,manifest.model_copy(update={'sha256':sha256(file.read_bytes()).hexdigest()}))
    file.write_bytes(b' '*1048577)
    with pytest.raises(LeadError,match='resource_limit'):app.import_map_sample(file,manifest)
    file.write_bytes(original);app.import_map_sample(file,manifest)
    item=json.loads(original); item[0]['names']['primary']='DIFFERENT SYNTHETIC ENTITY'
    file.write_text(json.dumps(item),encoding='utf8')
    with pytest.raises(LeadError,match='source_version_changed'):
        app.import_map_sample(file,manifest.model_copy(update={'sha256':sha256(file.read_bytes()).hexdigest()}))


def test_formal_and_readonly_stores_cannot_receive_samples(stores,tmp_path):
    from verdantrock_leads.lead_collection.service import LeadCollectionService
    file,manifest=sample(stores,tmp_path)
    readonly=LeadCollectionService(stores['database'],stores['osm_database'],overture_permission=grant())
    with pytest.raises(LeadError,match='read_only'):readonly.import_map_sample(file,manifest)
    with pytest.raises(LeadError,match='protected_database'):
        LeadCollectionService('data/leads.sqlite3','data/osm_leads.sqlite3',allow_writes=True,overture_permission=grant())
