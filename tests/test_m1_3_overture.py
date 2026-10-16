"""Offline integration only. All map/company/evidence examples here are synthetic."""
from datetime import datetime, timedelta, timezone
import json

import pytest
from sqlalchemy import select, func
from sqlalchemy.orm import Session

from test_m1_application import stores, command, evidence, permission
from verdantrock_leads.models import Company, SourceRecord, PlaceRecord, MatchResult
from verdantrock_leads.storage import persist
from verdantrock_leads.lead_collection.contracts import LeadQuery
from verdantrock_leads.lead_collection.service import LeadCollectionService
from verdantrock_leads.lead_collection.errors import LeadError


def grant(**changes):
    from verdantrock_leads.lead_collection.overture_bridge import OvertureMapPermission
    value = dict(source_version='fixture-release', synthetic=True, map_api='permitted', map_display='permitted',
        geometry='permitted', association='permitted',
        grant=dict(provider_id='overture',product_id='places',dataset_id='fixture-release',
            contract_reference='ISOLATED FIXTURE ONLY - not a real source grant',
            license_url='https://cdla.dev/permissive-2-0/',countries=['SG'],identity_kinds=['place'],
            fields=['company_name','address','industry_category'],commercial_internal='permitted',
            b2b_prospecting='permitted',crm_storage='permitted',retention='permitted',csv_export='permitted',
            reviewer='Fixture reviewer',reviewed_at=datetime.now(timezone.utc)-timedelta(minutes=1)))
    value.update(changes)
    return OvertureMapPermission.model_validate(value)


def seed(stores):
    place = PlaceRecord(source_provider='overture',source_record_id='fixture-poi',
        source_version='fixture-release',source_dataset='meta',source_license='CDLA-Permissive-2.0',
        source_url='https://explore.overturemaps.org/?id=fixture-poi',company_name='SYNTHETIC CONCRETE PTE. LTD.',
        country_code='SG',region='sg_west_tile8',address='SYNTHETIC PLACE ADDRESS',latitude=1.35,longitude=103.76,
        taxonomy=['concrete_manufacturer'],source_metadata=[dict(property='',dataset='meta',license='CDLA-Permissive-2.0')])
    with Session(stores['engine']) as s, s.begin():
        persist(s,place,MatchResult(match_score=42,status='review',industry_category='ready_mix_concrete_manufacturer'))
    return place


def service(stores, rights=True):
    return LeadCollectionService(stores['database'],stores['osm_database'],allow_writes=True,
        overture_permission=grant() if rights else None)


def test_overture_enters_existing_query_as_place_not_legal_entity(stores):
    seed(stores)
    row=service(stores).query(LeadQuery(provider='overture')).items[0]
    assert row.kind=='map_place' and row.entity_id is None and row.company_id is None
    assert row.fields['company_name'].startswith('SYNTHETIC') and row.geometry['coordinates']==[103.76,1.35]
    assert row.confirmations['production']=='unknown' and row.confirmations['sales']=='pending'
    assert row.coordinate_kind=='source_observation_accuracy_unknown'
    assert 'CDLA' in row.attribution and 'meta' in row.attribution


def test_missing_expired_and_wrong_version_permissions_fail_closed(stores):
    seed(stores)
    app=service(stores,False)
    assert app.query(LeadQuery(provider='overture')).items[0].fields=={}
    for right in (grant(source_version='other'), grant()):
        if right.source_version=='fixture-release':
            right.grant.expires_at=datetime.now(timezone.utc)-timedelta(seconds=1)
        app.overture.permission=right
        row=app.query(LeadQuery(provider='overture')).items[0]
        assert not row.fields and row.geometry is None


@pytest.mark.parametrize('metadata', [[],[dict(property='',license='ODbL-1.0')],
    [dict(property='',license='CDLA-Permissive-2.0'),dict(property='/properties/addresses',license='unknown')]])
def test_unknown_or_mixed_license_not_promoted_to_map_rights(stores,metadata):
    seed(stores)
    with Session(stores['engine']) as s,s.begin():
        row=s.scalar(select(SourceRecord)); row.source_metadata_json=json.dumps(metadata)
    row=service(stores).query(LeadQuery(provider='overture')).items[0]
    assert row.fields=={} and row.geometry is None


def test_reused_matcher_suggestion_is_advisory_and_provider_specific(stores):
    seed(stores); app=service(stores)
    suggestions=app.suggestions(stores['candidate_id'])
    item=next(x for x in suggestions if x.get('place_provider')=='overture')
    assert item['automatic_merge'] is False and item['independent_evidence_required']
    assert item['confidence_kind']=='name_similarity_only' and item['identity_confirmed'] is False
    assert app.relationships()==[]


def test_relationship_reuses_review_undo_and_requires_independent_evidence(stores):
    seed(stores); app=service(stores)
    place=app.query(LeadQuery(provider='overture')).items[0]
    p=permission().model_copy(update={'place_provider':'overture'})
    link=app.propose_relationship(stores['candidate_id'],place.id,p)
    assert app.propose_relationship(stores['candidate_id'],place.id,p)['review_id']==link['review_id']
    with pytest.raises(LeadError,match='independent_evidence_required'):
        app.review_relationship(command(link,'confirm'))
    result=app.review_relationship(command(link,'confirm',evidence=evidence(link)))
    assert result['status']=='confirmed'
    link=app.relationships()[0]
    assert app.review_relationship(command(link,'undo'))['status']=='proposed'
    assert app.detail(place.id).confirmations['production']=='unknown'
    assert app.query(LeadQuery(provider='sg_acra')).items[0].confirmations['sales']=='pending'


def test_wrong_provider_permission_and_map_source_as_independent_evidence_rejected(stores):
    from verdantrock_leads.lead_collection.contracts import RelationshipEvidence
    seed(stores); app=service(stores); place=app.query(LeadQuery(provider='overture')).items[0]
    with pytest.raises(LeadError,match='rights_denied'):
        app.propose_relationship(stores['candidate_id'],place.id,permission())
    with pytest.raises(ValueError):
        RelationshipEvidence.model_validate(evidence({'place_id':place.id}).model_copy(
            update={'url':'https://docs.overturemaps.org/places'}).model_dump())


def test_duplicate_import_reuses_original_source_and_place_id(stores):
    place=seed(stores); app=service(stores)
    before=app.query(LeadQuery(provider='overture')).items[0].id
    with Session(stores['engine']) as s,s.begin():
        persist(s,place,MatchResult(match_score=42,status='review'))
    assert app.query(LeadQuery(provider='overture')).total==1
    assert app.query(LeadQuery(provider='overture')).items[0].id==before
    with Session(stores['engine']) as s:
        assert s.scalar(select(func.count()).select_from(Company))==1


def test_review_export_is_separate_from_sales_and_denied_fields(stores,tmp_path):
    seed(stores); app=service(stores)
    out=tmp_path/'places.csv'
    result=app.export(LeadQuery(provider='overture'),out,mode='review')
    assert result['exported_records']==1 and 'CDLA' in out.read_text(encoding='utf-8-sig')
    assert 'phone' not in out.read_text(encoding='utf-8-sig')
    with pytest.raises(LeadError,match='export_denied'):
        app.export(LeadQuery(provider='overture'),tmp_path/'sales.csv',mode='sales')


def test_mixed_company_provenance_is_not_falsely_assigned_to_overture(stores):
    seed(stores)
    with Session(stores['engine']) as s,s.begin():
        original=s.scalar(select(SourceRecord))
        s.add(SourceRecord(company_id=original.company_id,location_id=original.location_id,
            source_provider='another_source',source_record_id='different',source_version='v1',dedupe_reason='fixture'))
    assert service(stores).query(LeadQuery(provider='overture')).items[0].fields=={}


def test_legacy_refresh_does_not_relabel_old_location_as_current_version(stores):
    place=seed(stores);app=service(stores)
    with Session(stores['engine']) as s,s.begin():
        persist(s,place,MatchResult(match_score=42,status='review'))
    assert app.query(LeadQuery(provider='overture')).items[0].fields=={}


def test_narrow_field_grant_blocks_review_export_and_api_field_evidence(stores,tmp_path):
    seed(stores);app=service(stores)
    app.overture.permission.grant.fields=['address']
    row=app.query(LeadQuery(provider='overture')).items[0]
    assert 'company_name' not in row.fields and 'map_association' not in row.permitted_destinations
    with pytest.raises(LeadError,match='rights_denied'):
        app.export(LeadQuery(provider='overture'),tmp_path/'denied.csv')


def test_overture_projection_profile_is_fixed_and_legacy_compatible():
    from verdantrock_leads.providers import OvertureAdapter,PLACE_COLUMNS,PLACE_DISCOVERY_COLUMNS
    assert OvertureAdapter().columns==PLACE_COLUMNS
    minimal=OvertureAdapter(profile='minimal_map').columns
    assert minimal==PLACE_DISCOVERY_COLUMNS and not set(minimal)&{'websites','phones','emails','confidence'}
    with pytest.raises(ValueError):OvertureAdapter(profile='arbitrary')
