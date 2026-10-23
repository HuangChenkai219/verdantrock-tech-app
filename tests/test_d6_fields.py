"""D6 field commands use isolated synthetic stores and no provider transport."""
import json
from types import SimpleNamespace
from uuid import uuid4

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from verdantrock_leads.models import Base, Company, BusinessLocation, SourceRecord
from verdantrock_leads.enrichment.models import FieldAction, FieldEvidence, Proposal, WebsitePermission
from verdantrock_leads.api.auth import ApiError, Principal
from test_m3_api import api, headers
from test_m1_application import stores


@pytest.fixture
def review(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path / 'isolated.sqlite3'}")
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        company = Company(company_name='Synthetic concrete', normalized_name='synthetic concrete', country_code='SG')
        session.add(company);session.flush()
        loc = BusinessLocation(company_id=company.internal_id, latitude=1.3, longitude=103.8)
        session.add(loc);session.flush()
        session.add(SourceRecord(company_id=company.internal_id, location_id=loc.id, source_provider='overture',
            source_record_id='synthetic-source', source_version='2026-01-01', source_license='CDLA-Permissive-2.0',
            source_url='https://example.test/source',source_metadata_json='[{"property":"","license":"CDLA-Permissive-2.0"}]', dedupe_reason='no corroborated duplicate'))
        website = WebsitePermission(company_id=company.internal_id, website_url='https://synthetic.test/',
            discovery_provider='manual', identity_status='human_confirmed', access_status='permitted',
            storage_status='permitted', actor='permission-owner', rights_basis='Isolated first-party business reuse permission')
        session.add(website);session.flush()
        row = SimpleNamespace(id=str(uuid4()), company_id=None, provider='overture', source_record_id='synthetic-source',
            country_code='SG', fields={'company_name':'Synthetic concrete'}, permitted_destinations=['map_api:company_name'])
        actor = Principal(employee_id='researcher', role='researcher', countries=['SG'])
        from verdantrock_leads.enrichment.review_api import FieldReview
        service = FieldReview(session, row, actor)
        yield session, company, website, row, actor, service
    engine.dispose()


def proposal(c, w, **changes):
    return Proposal(**(dict(company_id=c.internal_id, field_name='email', field_value='sales@synthetic.test',
        source_provider='official_website', source_url='https://synthetic.test/contact', permission_id=w.id,
        license_status='permitted', rights_basis=w.rights_basis, confidence=0.9) | changes))


def command(service, operation, body, *, key=None, revision=None):
    return service.command(operation, body, key=key or str(uuid4()), revision=revision or service.read()['revision'])


def test_proposal_decision_undo_persist_audits_and_actor_scoped_receipts(review):
    s,c,w,row,actor,service=review
    result=command(service,'propose',dict(proposal=proposal(c,w).model_dump(mode='json'),reason='First party contact review'),key='proposal-key')
    evidence_id=result['evidence_id']
    assert c.email is None and result['status']=='committed'
    assert service.receipt('proposal-key')['receipt']['evidence_id']==evidence_id
    assert service.receipt('proposal-key')['operation_id']=='proposal-key'
    accepted=command(service,'accept',dict(evidence_id=evidence_id,reason='Confirmed published business contact',resolve_conflict=False))
    assert c.email=='sales@synthetic.test'
    undone=command(service,'undo',dict(action_id=accepted['action_id'],reason='Incorrect contact withdrawn'))
    assert c.email is None and undone['action_id']!=accepted['action_id']
    assert [a.action for a in s.scalars(select(FieldAction).order_by(FieldAction.created_at))]==['propose','accept','undo']
    assert service.read()['items'][0]['verification_status']=='pending'
    from verdantrock_leads.enrichment.review_api import FieldReview
    other=FieldReview(s,row,actor.model_copy(update={'employee_id':'other'}))
    assert other.receipt('proposal-key')['state']=='not_found'
    assert other.receipt('proposal-key')['operation_id']=='proposal-key'


def test_replay_before_revision_check_and_changed_payload_conflict(review):
    s,c,w,row,actor,service=review
    body=dict(proposal=proposal(c,w).model_dump(mode='json'),reason='Review published business contact')
    revision=service.read()['revision'];first=command(service,'propose',body,key='replay',revision=revision)
    replay=command(service,'propose',body,key='replay',revision=revision)
    assert replay['action_id']==first['action_id'] and replay['replayed']
    with pytest.raises(ApiError,match='operation_conflict'):
        command(service,'propose',dict(body,reason='Changed command'),key='replay',revision=revision)
    assert len(s.scalars(select(FieldAction)).all())==1


def test_company_aggregate_revision_rejects_sibling_evidence_and_direct_field_changes(review):
    s,c,w,row,actor,service=review
    original=service.read()['revision']
    command(service,'propose',dict(proposal=proposal(c,w).model_dump(mode='json'),reason='New evidence'))
    with pytest.raises(ApiError,match='revision_conflict'):
        command(service,'propose',dict(proposal=proposal(c,w,field_name='phone',field_value='+6561234567').model_dump(mode='json'),reason='Other field'),revision=original)
    current=service.read()['revision'];c.city='Changed externally';s.flush()
    with pytest.raises(ApiError,match='revision_conflict'):
        command(service,'propose',dict(proposal=proposal(c,w).model_dump(mode='json'),reason='Stale direct edit'),revision=current)


@pytest.mark.parametrize('provider', ['manual','google_places','osm'])
def test_client_license_claim_cannot_launder_restricted_field(review,provider):
    s,c,w,row,actor,service=review
    with pytest.raises(ApiError,match='rights_denied'):
        command(service,'propose',dict(proposal=proposal(c,w,source_provider=provider,reviewer='self').model_dump(mode='json'),reason='Claimed permission'))
    assert not s.scalars(select(FieldEvidence)).all() and not s.scalars(select(FieldAction)).all()


def test_scope_role_and_revoked_permission_gate_reads_writes_and_receipts(review):
    s,c,w,row,actor,service=review
    from verdantrock_leads.enrichment.review_api import FieldReview
    with pytest.raises(ApiError,match='scope_forbidden'):
        FieldReview(s,row,actor.model_copy(update={'countries':['MY']})).read()
    with pytest.raises(ApiError,match='forbidden'):
        command(FieldReview(s,row,actor.model_copy(update={'role':'sales'})),'propose',dict(proposal=proposal(c,w).model_dump(mode='json'),reason='Unauthorized'))
    first=command(service,'propose',dict(proposal=proposal(c,w).model_dump(mode='json'),reason='Proposed contact'),key='revoked')
    w.storage_status='denied';s.flush()
    assert service.read()['items']==[]
    with pytest.raises(ApiError,match='rights_denied'):
        command(service,'accept',dict(evidence_id=first['evidence_id'],reason='Revoked rights',resolve_conflict=False))
    assert service.receipt('revoked')['state']=='not_found'
    assert c.email is None


def test_hidden_evidence_from_other_company_never_selectable(review):
    s,c,w,row,actor,service=review
    with pytest.raises(ApiError,match='not_found'):
        command(service,'accept',dict(evidence_id=str(uuid4()),reason='Cross company evidence',resolve_conflict=False))


def test_proposal_rights_basis_must_match_stored_permission(review):
    s,c,w,row,actor,service=review
    with pytest.raises(ApiError,match='rights_denied'):
        command(service,'propose',dict(proposal=proposal(c,w,rights_basis='Invented broader permission').model_dump(mode='json'),reason='Invalid permission'))


def test_locations_are_owned_bounded_ids_only_after_field_permission_and_country_gates(review):
    s,c,w,row,actor,service=review
    own=s.scalar(select(BusinessLocation).where(BusinessLocation.company_id==c.internal_id))
    own.address='PROTECTED ORIGINAL ADDRESS'
    other=Company(company_name='Other company',normalized_name='other',country_code='SG')
    s.add(other);s.flush()
    foreign=BusinessLocation(company_id=other.internal_id,latitude=11.123456,longitude=22.654321,address='FOREIGN ADDRESS')
    s.add(foreign)
    for _ in range(104):s.add(BusinessLocation(company_id=c.internal_id,latitude=1.234567,longitude=103.876543))
    s.flush()
    result=service.read()
    assert len(result['locations'])==100
    assert all(set(location)=={'id'} for location in result['locations'])
    assert foreign.id not in {location['id'] for location in result['locations']}
    assert all(s.get(BusinessLocation,location['id']).company_id==c.internal_id for location in result['locations'])
    assert not any(secret in json.dumps(result['locations']) for secret in ('PROTECTED','FOREIGN','1.234567','103.876543'))
    w.storage_status='denied';s.flush()
    assert service.read()['locations']==[]
    from verdantrock_leads.enrichment.review_api import FieldReview
    with pytest.raises(ApiError,match='scope_forbidden'):
        FieldReview(s,row,actor.model_copy(update={'countries':['MY']})).read()


def test_owned_address_location_is_required_and_foreign_location_is_forbidden(review):
    s,c,w,row,actor,service=review
    own=service.read()['locations'][0]['id']
    other=Company(company_name='Other company',normalized_name='other',country_code='SG')
    s.add(other);s.flush()
    foreign=BusinessLocation(company_id=other.internal_id,latitude=1.3,longitude=103.8)
    s.add(foreign);s.flush()
    for location in (None,foreign.id):
        with pytest.raises(ApiError) as error:
            command(service,'propose',dict(proposal=proposal(c,w,field_name='address',field_value='1 Isolated Industrial Road',
                business_location_id=location).model_dump(mode='json'),reason='Scoped address evidence'))
        assert error.value.status==403
    assert not s.scalars(select(FieldEvidence)).all()
    proposed=command(service,'propose',dict(proposal=proposal(c,w,field_name='address',field_value='1 Isolated Industrial Road',
        business_location_id=own).model_dump(mode='json'),reason='Independent location-scoped address'))
    assert s.get(BusinessLocation,own).address is None
    accepted=command(service,'accept',dict(evidence_id=proposed['evidence_id'],reason='Confirmed this owned location',resolve_conflict=False))
    assert accepted['status']=='committed' and s.get(BusinessLocation,own).address=='1 Isolated Industrial Road'
    assert s.get(BusinessLocation,foreign.id).address is None
    assert len(s.scalars(select(BusinessLocation)).all())==2


@pytest.mark.parametrize('changes,code,status',[
    ({'field_name':'email','field_value':'named-person@synthetic.test'},'invalid_business_email',422),
    ({'field_name':'phone','field_value':'not a phone'},'invalid_phone_format',422),
    ({'field_name':'company_name','field_value':'a'*501},'field_value_too_long',422),
    ({'source_url':'https://localhost/'},'unsafe_url',422),
    ({'source_url':'https://synthetic.test/contact?token=DO_NOT_ECHO'},'unsafe_evidence_url',422),
    ({'field_name':'country_code','field_value':'MY'},'country_conflict_requires_entity_review',409),
])
def test_invalid_field_input_has_fixed_safe_error_and_zero_business_or_audit_writes(review,changes,code,status):
    s,c,w,row,actor,service=review
    from verdantrock_leads.models import ReviewItem
    revision=service.read()['revision'];before=(c.company_name,c.country_code,c.phone,c.email)
    with pytest.raises(ApiError) as error:
        command(service,'propose',dict(proposal=proposal(c,w,**changes).model_dump(mode='json'),reason='Invalid proposal'),key='invalid',revision=revision)
    assert error.value.code==code and error.value.status==status
    assert 'DO_NOT_ECHO' not in str(error.value)
    assert (c.company_name,c.country_code,c.phone,c.email)==before
    assert not s.scalars(select(FieldEvidence)).all()
    assert not s.scalars(select(FieldAction)).all()
    assert not s.scalars(select(ReviewItem)).all()
    assert service.read()['revision']==revision
    assert service.receipt('invalid')['state']=='not_found'


def test_unknown_validation_error_never_reflects_raw_details_or_becomes_input_permission(review,monkeypatch):
    s,c,w,row,actor,service=review
    revision=service.read()['revision']
    def unsafe_error(proposal):raise ValueError('invalid_business_email\nSECRET_INTERNAL_PATH_OR_TOKEN')
    monkeypatch.setattr(service.manager,'_validate',unsafe_error)
    with pytest.raises(ApiError) as error:
        command(service,'propose',dict(proposal=proposal(c,w).model_dump(mode='json'),reason='Unknown validation failure'),revision=revision)
    assert error.value.code=='rights_denied' and error.value.status==403
    assert 'SECRET_INTERNAL' not in str(error.value)
    assert not s.scalars(select(FieldEvidence)).all() and not s.scalars(select(FieldAction)).all()


def test_revision_and_receipt_survive_sqlite_session_reload(review):
    s,c,w,row,actor,service=review
    from verdantrock_leads.enrichment.review_api import FieldReview
    result=command(service,'propose',dict(proposal=proposal(c,w).model_dump(mode='json'),reason='Durable audit'),key='durable')
    s.commit()
    with Session(s.bind) as reopened:
        reloaded=FieldReview(reopened,row,actor)
        assert reloaded.read()['revision']==result['revision']
        assert reloaded.receipt('durable')['receipt']['action_id']==result['action_id']
        accepted=command(reloaded,'accept',dict(evidence_id=result['evidence_id'],reason='Reloaded review',resolve_conflict=False))
        reopened.commit()
    with Session(s.bind) as reopened:
        reloaded=FieldReview(reopened,row,actor)
        assert reloaded.read()['revision']==accepted['revision']
        command(reloaded,'undo',dict(action_id=accepted['action_id'],reason='Reloaded undo'))
        assert reopened.get(Company,c.internal_id).email is None


def test_overture_original_observation_remains_recoverable_without_relabelling_changed_company(review):
    from datetime import datetime,timezone,timedelta
    from verdantrock_leads.b2b_sources.models import RightsGrant
    from verdantrock_leads.lead_collection.overture_bridge import OvertureMapPermission
    s,c,w,row,actor,service=review
    grant=RightsGrant(provider_id='overture',product_id='places',dataset_id='2026-01-01',contract_reference='Synthetic grant',
        license_url='https://cdla.dev/permissive-2-0/',countries=['SG'],identity_kinds=['place'],fields=['company_name'],
        commercial_internal='permitted',b2b_prospecting='permitted',crm_storage='permitted',retention='permitted',
        reviewer='owner',reviewed_at=datetime.now(timezone.utc)-timedelta(minutes=1))
    service.permission=OvertureMapPermission(source_version='2026-01-01',grant=grant,map_api='permitted')
    p=proposal(c,w,field_name='company_name',field_value=c.company_name,source_provider='overture',permission_id=None,
        source_url='https://example.test/source')
    proposed=command(service,'propose',dict(proposal=p.model_dump(mode='json'),reason='Retained original observation'))
    accepted=command(service,'accept',dict(evidence_id=proposed['evidence_id'],reason='Existing name review',resolve_conflict=False),key='overture-accepted')
    # MapBridge intentionally closes the legacy company projection after an
    # update. The original audited field observation has independent provenance.
    row.fields={};row.permitted_destinations=[]
    assert service.receipt('overture-accepted')['state']=='persisted'
    assert service.read()['items'][0]['field_value']=='Synthetic concrete'
    command(service,'undo',dict(action_id=accepted['action_id'],reason='Undo reviewed observation'))
    service.permission.grant.crm_storage='denied'
    assert service.read()['items']==[]
    assert service.receipt('overture-accepted')['state']=='not_found'


def test_overture_source_version_cannot_relabel_a_previously_reviewed_observation(review):
    # Reuse the real grant model, never a client-submitted permission dictionary.
    from datetime import datetime,timezone,timedelta
    from verdantrock_leads.b2b_sources.models import RightsGrant
    from verdantrock_leads.lead_collection.overture_bridge import OvertureMapPermission
    s,c,w,row,actor,service=review
    grant=RightsGrant(provider_id='overture',product_id='places',dataset_id='2026-01-01',contract_reference='Fixture only',
        license_url='https://cdla.dev/permissive-2-0/',countries=['SG'],identity_kinds=['place'],fields=['company_name'],
        commercial_internal='permitted',b2b_prospecting='permitted',crm_storage='permitted',retention='permitted',
        reviewer='owner',reviewed_at=datetime.now(timezone.utc)-timedelta(minutes=1))
    service.permission=OvertureMapPermission(source_version='2026-01-01',grant=grant,map_api='permitted')
    p=proposal(c,w,field_name='company_name',field_value=c.company_name,source_provider='overture',permission_id=None,
        source_url='https://example.test/source')
    command(service,'propose',dict(proposal=p.model_dump(mode='json'),reason='Original release'),key='versioned')
    source=s.scalar(select(SourceRecord));source.source_version='2026-02-01';s.flush()
    service.permission.source_version='2026-02-01';service.permission.grant.dataset_id='2026-02-01'
    row.fields={};row.permitted_destinations=[]
    assert service.read()['items']==[]
    assert service.receipt('versioned')['state']=='not_found'


def test_failed_mutation_rolls_back_field_audit_and_receipt_together(review,monkeypatch):
    s,c,w,row,actor,service=review
    from verdantrock_leads.enrichment.review_api import FieldReview
    from verdantrock_leads.enrichment.evidence import EvidenceManager
    from verdantrock_leads.lead_collection.bridges import session_at
    evidence=command(service,'propose',dict(proposal=proposal(c,w).model_dump(mode='json'),reason='Before failed review'))
    revision=service.read()['revision'];company_id=c.internal_id;path=s.bind.url.database;s.commit()
    restore=EvidenceManager._restore
    def fail_after_business_write(manager,*args):
        restore(manager,*args)
        raise RuntimeError('Synthetic failure after business mutation')
    monkeypatch.setattr(EvidenceManager,'_restore',fail_after_business_write)
    with pytest.raises(RuntimeError,match='Synthetic failure'):
        with session_at(path,write=True) as isolated:
            FieldReview(isolated,row,actor).command('accept',dict(evidence_id=evidence['evidence_id'],reason='Synthetic failure',resolve_conflict=False),key='failed',revision=revision)
    with session_at(path) as isolated:
        assert isolated.get(Company,company_id).email is None
        assert len(isolated.scalars(select(FieldAction)).all())==1
        assert FieldReview(isolated,row,actor).receipt('failed')['state']=='not_found'


def test_parallel_sibling_proposals_cannot_both_use_one_revision(review):
    s,c,w,row,actor,service=review
    from concurrent.futures import ThreadPoolExecutor
    from verdantrock_leads.enrichment.review_api import FieldReview
    from verdantrock_leads.lead_collection.bridges import session_at
    bodies=[dict(proposal=proposal(c,w,field_value=value).model_dump(mode='json'),reason='Parallel review')
        for value in ('sales@synthetic.test','office@synthetic.test')]
    revision=service.read()['revision'];path=s.bind.url.database;s.commit()
    def mutate(index):
        try:
            with session_at(path,write=True) as isolated:
                FieldReview(isolated,row,actor).command('propose',bodies[index],key='parallel-'+str(index),revision=revision)
            return 'committed'
        except ApiError as exc:return exc.code
    with ThreadPoolExecutor(max_workers=2) as pool:results=list(pool.map(mutate,[0,1]))
    assert sorted(results)==['committed','revision_conflict']
    with session_at(path) as isolated:
        assert len(isolated.scalars(select(FieldEvidence)).all())==1
        assert len(isolated.scalars(select(FieldAction)).all())==1


def _http_company(api):
    from test_d5_quality import licensed
    identity,permission=licensed(api)
    with Session(api['stores']['engine']) as session,session.begin():
        company_id=session.scalar(select(SourceRecord.company_id).where(SourceRecord.source_record_id=='fixture-place'))
        website=WebsitePermission(company_id=company_id,website_url='https://synthetic.test/',discovery_provider='manual',
            identity_status='human_confirmed',access_status='permitted',storage_status='permitted',actor='permission-owner',
            rights_basis='Synthetic first party internal business use permission')
        session.add(website);session.flush()
        body=dict(field_name='email',field_value='sales@synthetic.test',source_provider='official_website',
            source_url='https://synthetic.test/contact',license_status='permitted',rights_basis=website.rights_basis,
            permission_id=website.id,confidence=0.9,reason='Published business email, isolated evidence')
    return '/v1/experience/fields/'+identity,body,company_id


def test_http_identity_default_closed_preconditions_and_no_client_actor(api):
    url,body,company_id=_http_company(api);client=api['client']
    assert client.get(url).status_code==401
    data=client.get(url,headers=headers(api,'researcher')).json()['data']
    assert not data['write_enabled'] and data['blocked_reason']=='review_writes_disabled'
    assert client.post(url+'/proposals',json=body,headers=headers(api,'researcher')).status_code==403
    api['settings'].review_writes=True
    assert client.post(url+'/proposals',json=body,headers=headers(api,'sales','x',data['revision'])).status_code==403
    assert client.post(url+'/proposals',json=body,headers=headers(api,'researcher')).status_code==428
    assert client.post(url+'/proposals',json=dict(body,actor='spoofed'),headers=headers(api,'researcher','actor',data['revision'])).status_code==422
    assert client.post(url+'/proposals',json=dict(body,company_id=company_id),headers=headers(api,'researcher','company',data['revision'])).status_code==422
    assert client.post(url+'/proposals',json=body,headers=headers(api,'researcher','bad','0')).status_code==422
    with Session(api['stores']['engine']) as session:
        assert not session.scalars(select(FieldAction)).all()


def test_http_full_field_lifecycle_durable_recovery_and_actor_audit(api):
    url,body,company_id=_http_company(api);client=api['client'];api['settings'].review_writes=True
    initial=client.get(url,headers=headers(api,'researcher')).json()['data'];revision=initial['revision']
    first=client.post(url+'/proposals',json=body,headers=headers(api,'researcher','proposal',revision))
    assert first.status_code==200,first.text
    proposed=first.json()['data']
    replay=client.post(url+'/proposals',json=body,headers=headers(api,'researcher','proposal',revision)).json()['data']
    assert replay['action_id']==proposed['action_id'] and replay['replayed']
    receipt=client.get(url+'/operations/proposal',headers=headers(api,'researcher')).json()['data']
    assert receipt['state']=='persisted' and receipt['receipt']['action_id']==proposed['action_id']
    assert client.get(url+'/operations/proposal',headers=headers(api)).json()['data']['state']=='not_found'
    assert client.post(url+'/proposals',json=dict(body,reason='Changed request'),headers=headers(api,'researcher','proposal',revision)).status_code==409
    evidence_id=proposed['evidence_id'];decisions=url+'/'+evidence_id+'/decisions'
    denied=client.post(decisions,json=dict(action='reject',reason='Rejected isolated evidence'),headers=headers(api,'researcher','reject',proposed['revision'])).json()['data']
    undone=client.post(url+'/actions/'+denied['action_id']+'/undo',json=dict(reason='Reopen isolated evidence'),headers=headers(api,'researcher','undo-reject',denied['revision'])).json()['data']
    accepted=client.post(decisions,json=dict(action='accept',reason='Confirmed published business email'),headers=headers(api,'researcher','accept',undone['revision']))
    assert accepted.status_code==200,accepted.text
    accepted=accepted.json()['data']
    # Discarding an HTTP response never changes the recovery operation: only GET
    # the original actor/key receipt, without issuing another business command.
    recovered=client.get(url+'/operations/accept',headers=headers(api,'researcher')).json()['data']['receipt']
    assert recovered['action_id']==accepted['action_id']
    persisted=client.get(url,headers=headers(api,'researcher')).json()['data']
    assert persisted['revision']==accepted['revision']
    assert persisted['items'][0]['verification_status']=='approved'
    assert {a['actor'] for a in persisted['items'][0]['actions']}=={'fixture-researcher'}
    undo=client.post(url+'/actions/'+accepted['action_id']+'/undo',json=dict(reason='Withdraw isolated contact'),headers=headers(api,'researcher','undo-accept',accepted['revision']))
    assert undo.status_code==200,undo.text
    with Session(api['stores']['engine']) as session:
        assert session.get(Company,company_id).email is None
        actions=session.scalars(select(FieldAction).order_by(FieldAction.created_at)).all()
        assert [a.action for a in actions]==['propose','reject','undo','accept','undo']


def test_http_country_permission_revocation_and_missing_storage_fail_closed(api):
    url,body,company_id=_http_company(api);client=api['client'];api['settings'].review_writes=True
    current=client.get(url,headers=headers(api,'researcher')).json()['data']
    proposed=client.post(url+'/proposals',json=body,headers=headers(api,'researcher','p',current['revision'])).json()['data']
    with Session(api['stores']['engine']) as session,session.begin():
        session.get(WebsitePermission,body['permission_id']).storage_status='denied'
    assert client.get(url,headers=headers(api,'researcher')).json()['data']['items']==[]
    assert client.get(url+'/operations/p',headers=headers(api,'researcher')).json()['data']['state']=='not_found'
    fresh=client.get(url,headers=headers(api,'researcher')).json()['data']['revision']
    assert client.post(url+'/'+proposed['evidence_id']+'/decisions',json=dict(action='accept',reason='Revoked rights'),headers=headers(api,'researcher','denied',fresh)).status_code==403
    for identity in api['identities']:
        if identity.principal.role=='researcher':identity.principal.countries=['MY']
    assert client.get(url,headers=headers(api,'researcher')).status_code==403
    assert client.get(url+'/operations/p',headers=headers(api,'researcher')).status_code==403
    import sqlite3
    with sqlite3.connect(api['settings'].database) as connection:connection.execute('DROP TABLE field_actions')
    result=client.get(url,headers=headers(api))
    assert result.status_code==503 and result.json()['error']['code']=='stored_results_unavailable'


def test_http_no_independent_company_and_no_field_permission_remain_closed(api):
    client=api['client'];api['settings'].review_writes=True
    registry=client.get('/v1/leads?provider=sg_acra',headers=headers(api)).json()['data']['items'][0]
    result=client.get('/v1/experience/fields/'+registry['id'],headers=headers(api))
    assert result.status_code==403 and result.json()['error']['code']=='independent_company_license_required'
    url,body,company_id=_http_company(api)
    with Session(api['stores']['engine']) as session,session.begin():
        session.get(WebsitePermission,body['permission_id']).storage_status='denied'
    api['app'].state.leads.overture.permission.grant.crm_storage='denied'
    result=client.get(url,headers=headers(api)).json()['data']
    assert not result['write_enabled'] and result['blocked_reason']=='field_permission_required'
    assert result['items']==[] and result['available_fields']==[]
