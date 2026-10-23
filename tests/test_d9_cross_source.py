"""Permission-first suggestions. Synthetic examples do not prove a real match."""
from test_m1_application import stores,permission,command,evidence
from test_m1_3_overture import seed,service,grant
from verdantrock_leads.lead_collection.contracts import LeadQuery


def test_permission_before_matching_and_no_automatic_relationship(stores):
    from verdantrock_leads.lead_collection.cross_source import assess
    seed(stores);app=service(stores,False)
    denied=assess(app,stores['candidate_id'])
    assert denied['status']=='not_confirmed' and denied['suggestions']==[]
    assert denied['providers']['osm']['status']=='blocked' and denied['providers']['overture']['status']=='blocked'
    app=service(stores);result=assess(app,stores['candidate_id'])
    assert len(result['suggestions'])==1 and result['suggestions'][0]['identity_confirmed'] is False
    assert result['suggestions'][0]['automatic_merge'] is False and result['persisted_relationships']==[]
    assert result['suggestions'][0]['synthetic'] is True and result['suggestions'][0]['real_relationship_eligible'] is False
    assert app.relationships()==[]


def test_conflicting_registration_is_retained_as_conflict_not_confirmation():
    from verdantrock_leads.lead_collection.cross_source import pair
    from verdantrock_leads.lead_collection.contracts import LeadView
    base=LeadView(review_status='pending',confirmations={},attribution='synthetic fixture',permitted_destinations=[],id='lead',provider='sg_acra',source_record_id='a',source_version='1',country_code='SG',kind='registry_candidate',fields={'company_name':'SYNTHETIC PTE LTD'},registration={'uen':'202612345A'})
    other=LeadView(review_status='pending',confirmations={},attribution='synthetic fixture',id='place',provider='overture',source_record_id='p',source_version='1',country_code='SG',kind='map_place',fields={'company_name':'SYNTHETIC PTE LTD'},registration={'uen':'202612346B'},permitted_destinations=['map_api:association','map_api:company_name','map_api:registration'])
    result=pair(base,other)
    assert result['status']=='conflict' and result['automatic_merge'] is False and result['identity_confirmed'] is False
    assert result['reasons']==['registration_identifier_conflict']
    assert pair(base,other.model_copy(update={'country_code':'MY'})) is None
    assert pair(base,other.model_copy(update={'permitted_destinations':[]})) is None


def test_existing_review_undo_and_receipt_remain_authoritative(stores):
    from verdantrock_leads.lead_collection.cross_source import assess
    seed(stores);app=service(stores);place=app.query(LeadQuery(provider='overture')).items[0]
    link=app.propose_relationship(stores['candidate_id'],place.id,permission().model_copy(update={'place_provider':'overture'}))
    cmd=command(link,'confirm',evidence=evidence(link));receipt=app.review_relationship(cmd)
    assert receipt['status']=='confirmed' and app.review_relationship(cmd)['replayed']
    result=assess(app,stores['candidate_id']);assert result['persisted_relationships'][0]['status']=='confirmed'
    assert result['status']=='isolated_reviewed_relationships_present' and result['real_relationships_confirmed'] is False
    link=app.relationships()[0];app.review_relationship(command(link,'undo'))
    assert assess(app,stores['candidate_id'])['persisted_relationships'][0]['status']=='proposed'
    app.overture.permission=grant(association='denied')
    assert assess(app,stores['candidate_id'])['persisted_relationships']==[]


def test_source_permission_revoked_requires_generic_recheck_without_place_disclosure(stores):
    from verdantrock_leads.lead_collection.cross_source import assess
    seed(stores);app=service(stores);place=app.query(LeadQuery(provider='overture')).items[0]
    link=app.propose_relationship(stores['candidate_id'],place.id,permission().model_copy(update={'place_provider':'overture'}))
    app.review_relationship(command(link,'confirm',evidence=evidence(link)))
    app.overture.permission=grant(association='denied')
    result=assess(app,stores['candidate_id'])
    assert result['status']=='requires_recheck'
    assert result['suggestions']==result['persisted_relationships']==[]
    assert place.id not in str(result)


def test_recorded_confirmation_with_changed_source_support_requires_recheck(stores):
    from verdantrock_leads.lead_collection.cross_source import assess
    from verdantrock_leads.models import ReviewItem
    from sqlalchemy.orm import Session
    import json
    seed(stores);app=service(stores);place=app.query(LeadQuery(provider='overture')).items[0]
    link=app.propose_relationship(stores['candidate_id'],place.id,permission().model_copy(update={'place_provider':'overture'}))
    app.review_relationship(command(link,'confirm',evidence=evidence(link)))
    with Session(stores['engine']) as s,s.begin():
        item=s.get(ReviewItem,link['review_id']);refs=json.loads(item.evidence_json)
        refs['source_versions'][1]='older-observation';item.evidence_json=json.dumps(refs)
    result=assess(app,stores['candidate_id'])
    assert result['status']=='requires_recheck' and result['real_relationships_confirmed'] is False
    assert result['persisted_relationships'][0]['recorded_status']=='confirmed'
    assert app.relationships()[0]['status']=='confirmed' # read doesn't overwrite audit
