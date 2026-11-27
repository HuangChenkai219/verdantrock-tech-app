"""Use temporary databases exclusively; fixtures never enter the formal registry."""
import hashlib
import json
from datetime import datetime,timezone,timedelta
import pytest
from sqlalchemy import select,func
from sqlalchemy.orm import Session
from verdantrock_leads.config import load_config
from verdantrock_leads.storage import make_engine
from verdantrock_leads.models import Company,ReviewItem,CompanyVerification,BusinessLocation
from verdantrock_leads.multi_source.service import migrate
from verdantrock_leads.b2b_sources.acra.config import load_acra
from verdantrock_leads.b2b_sources.acra.service import ACRAService,pilot_plan,execute_pilot,Authorization,config_hash
from verdantrock_leads.b2b_sources.acra.db import ACRACandidate,ACRAObservation,ACRARun,ACRACall,ACRAAction
from verdantrock_leads.b2b_sources.acra.adapter import ACRAAdapter,parse_metadata,rights_for
from verdantrock_leads.enrichment.service import EnrichmentService
from test_task5_2_acra_adapter import row,page,metadata,DATASET,NOW,Wire,Response

def setup_db(tmp_path, database='test.sqlite3'):
    config=load_config('config');config.app.database_url=f'sqlite:///{(tmp_path/database).as_posix()}'
    result=migrate(config);engine=make_engine(config.app.database_url)
    return engine,load_acra('config'),result

def record(*,synthetic=True,**changes):
    a=ACRAAdapter(load_acra('config'),synthetic=synthetic)
    records,_=a.parse_page(page([row(**changes)]),parse_metadata(metadata(),DATASET),side='primary',code='23951',limit=10,offset=0,observed_at=NOW)
    return records[0]

def auth(config):
    return Authorization(authorization_id='offline-test-authorization',actor='Test operator',
        reference='EXPLICIT SYNTHETIC NETWORK FIXTURE ONLY',issued_at=NOW,config_hash=config_hash(config),
        maximum_requests=3,maximum_records=20)

def test_additive_migration_keeps_legacy_rows_and_creates_staging(tmp_path):
    engine,c,result=setup_db(tmp_path)
    assert result['revision']=='0007'
    with Session(engine) as s:
        assert s.scalar(select(func.count()).select_from(ACRACandidate))==0

def test_synthetic_records_rejected_in_formal_store(tmp_path):
    engine,c,_=setup_db(tmp_path)
    with Session(engine) as s,s.begin():
        svc=ACRAService(s,c)
        with pytest.raises(ValueError,match='synthetic'):svc.stage(record(),rights_for(c,DATASET),run_id=None)
        assert s.scalar(select(func.count()).select_from(Company))==0

def test_uen_idempotency_distinct_uen_and_immutable_observations(tmp_path):
    engine,c,_=setup_db(tmp_path)
    with Session(engine) as s,s.begin():
        svc=ACRAService(s,c,allow_synthetic=True)
        a=svc.stage(record(),rights_for(c,DATASET),run_id=None)
        b=svc.stage(record(),rights_for(c,DATASET),run_id=None)
        d=svc.stage(record(uen='202612346B'),rights_for(c,DATASET),run_id=None)
        assert a['candidate_id']==b['candidate_id'] and a['candidate_id']!=d['candidate_id']
        assert b['duplicate'] and s.scalar(select(func.count()).select_from(ACRACandidate))==2
        assert s.scalar(select(func.count()).select_from(ACRAObservation))==2
        assert s.scalar(select(func.count()).select_from(Company))==0

def test_denied_wrong_dataset_and_injected_contact_are_never_staged(tmp_path):
    engine,c,_=setup_db(tmp_path)
    with Session(engine) as s,s.begin():
        svc=ACRAService(s,c,allow_synthetic=True);rights=rights_for(c,DATASET)
        for bad in [rights.model_copy(update={'crm_storage':'unknown'}),rights.model_copy(update={'dataset_id':'wrong'})]:
            with pytest.raises(ValueError,match='rights'):svc.stage(record(),bad,run_id=None)
        r=record();r.facts['email']=r.facts['company_name']
        with pytest.raises(ValueError,match='projection'):svc.stage(r,rights,run_id=None)
        assert s.scalar(select(func.count()).select_from(ACRACandidate))==0

def test_cross_source_similarity_only_creates_review_not_merge(tmp_path):
    engine,c,_=setup_db(tmp_path)
    with Session(engine) as s,s.begin():
        company=Company(company_name='Synthetic Concrete Pte Ltd',normalized_name='synthetic concrete',country_code='SG')
        s.add(company);s.flush();svc=ACRAService(s,c,allow_synthetic=True)
        result=svc.stage(record(),rights_for(c,DATASET),run_id=None)
        assert result['suspected_links']==1
        detail=svc.detail(result['candidate_id'])
        assert detail['suspected_links'][0]['automatic_merge'] is False and detail['company_id'] is None
        assert s.scalar(select(func.count()).select_from(Company))==1

def test_promotion_needs_human_and_keeps_production_contact_sales_unknown(tmp_path):
    engine,c,_=setup_db(tmp_path)
    with Session(engine) as s,s.begin():
        # Protocol-shaped fixture marked non-synthetic only within this temporary DB.
        svc=ACRAService(s,c);result=svc.stage(record(synthetic=False),rights_for(c,DATASET),run_id=None)
        with pytest.raises(ValueError):svc.promote(result['candidate_id'],'','')
        company_id=svc.promote(result['candidate_id'],'Test reviewer','Admit registry candidate for independent verification')
        assert svc.promote(result['candidate_id'],'Test reviewer','Repeated approval')==company_id
        enrichment=EnrichmentService(s)
        assert enrichment.company(company_id).website is None
        handoff=svc.enrichment_handoff(result['candidate_id'])
        assert handoff['company_id']==company_id and handoff['network_requests']==0
        assert enrichment.detail(company_id)['human_verification']==dict(industry_relevance='unknown',existence='unknown',contact='unknown',purchase_need='unknown')
        assert svc.detail(result['candidate_id'])['production_confirmation']=='unknown'
        assert enrichment.sales_rows()==[]

def test_old_observation_does_not_replace_new_or_reviewed_company(tmp_path):
    engine,c,_=setup_db(tmp_path)
    with Session(engine) as s,s.begin():
        svc=ACRAService(s,c);r=record(synthetic=False);a=svc.stage(r,rights_for(c,DATASET),run_id=None)
        company=svc.promote(a['candidate_id'],'Reviewer','Registry candidate only')
        old=r.model_copy(deep=True);old.last_observed_at=NOW-timedelta(days=50)
        old.data_release_at=NOW-timedelta(days=100);old.source_version=old.data_release_at.isoformat()
        old.raw_company_name='OLD SYNTHETIC NAME';old.facts['company_name'].value=old.raw_company_name
        svc.stage(old,rights_for(c,DATASET),run_id=None)
        assert s.get(Company,company).company_name=='SYNTHETIC CONCRETE PTE. LTD.'
        assert svc.detail(a['candidate_id'])['record']['raw_company_name']=='SYNTHETIC CONCRETE PTE. LTD.'
        assert s.scalar(select(func.count()).select_from(ACRAObservation))==2

def test_authorization_config_mismatch_prevents_http_and_claim(tmp_path):
    engine,c,_=setup_db(tmp_path);w=Wire([Response()]);a=auth(c);a.config_hash='wrong'
    with pytest.raises(ValueError,match='authorization'):execute_pilot(engine,c,a,session=w,sleeper=lambda _:None)
    assert w.calls==[]
    with Session(engine) as s:assert s.scalar(select(func.count()).select_from(ACRARun))==0

def test_failure_stops_batch_and_authorization_cannot_replay(tmp_path):
    engine,c,_=setup_db(tmp_path);w=Wire([Response(),Response(504)])
    result=execute_pilot(engine,c,auth(c),session=w,sleeper=lambda _:None)
    assert result['status']=='failed' and result['actual_requests']==2 and result['error_code']=='api_http_error'
    assert len(w.calls)==2
    with pytest.raises(ValueError,match='already_claimed'):execute_pilot(engine,c,auth(c),session=w,sleeper=lambda _:None)
    assert len(w.calls)==2

def test_bounded_pilot_three_calls_only_even_when_more_pages_available(tmp_path):
    engine,c,_=setup_db(tmp_path)
    r2=row(uen='202612346B',secondary_ssic_code='23951',secondary_ssic_description='Manufacture of ready-mix concrete')
    w=Wire([Response(),Response(payload=page([row()],total=80)),Response(payload=page([r2],total=50))])
    result=execute_pilot(engine,c,auth(c),session=w,sleeper=lambda _:None)
    assert result['status']=='completed_bounded' and result['actual_requests']==3
    assert result['returned_records']==2 and result['new_candidates']==2 and not result['full_singapore_coverage']
    assert len(w.calls)==3 and json.loads(w.calls[1][1]['params']['filters'])=={'primary_ssic_code':'23951'}
    assert json.loads(w.calls[2][1]['params']['filters'])=={'secondary_ssic_code':'23951'}
    with Session(engine) as s:
        assert s.scalar(select(func.count()).select_from(ACRACall))==3
        assert s.scalar(select(func.count()).select_from(Company))==0

def test_review_decisions_are_independent_and_audited(tmp_path):
    engine,c,_=setup_db(tmp_path)
    with Session(engine) as s,s.begin():
        svc=ACRAService(s,c);a=svc.stage(record(synthetic=False),rights_for(c,DATASET),run_id=None)
        action=svc.review(a['candidate_id'],'industry','confirmed','Reviewer','Independent evidence reviewed','https://example.org/evidence')
        detail=svc.detail(a['candidate_id'])
        assert detail['industry_confirmation']=='confirmed' and detail['production_confirmation']=='unknown' and detail['sales_approval']=='pending'
        with pytest.raises(ValueError,match='sales'):svc.review(a['candidate_id'],'sales','confirmed','Reviewer','Insufficient','https://example.org/evidence')
        svc.undo_review(action,'Reviewer','Correct mistaken industry assessment')
        assert svc.detail(a['candidate_id'])['industry_confirmation']=='unknown'


def test_acra_enrichment_human_verification_reaches_real_company(tmp_path):
    engine,c,_=setup_db(tmp_path)
    with Session(engine) as s,s.begin():
        svc=ACRAService(s,c);a=svc.stage(record(synthetic=False),rights_for(c,DATASET),run_id=None)
        company=svc.promote(a['candidate_id'],'Reviewer','Registry candidate only')
        enrichment=EnrichmentService(s)
        enrichment.verify_company(company,'existence','confirmed','Reviewer','Independent corporate existence evidence','https://example.org/registry-evidence')
        assert s.get(CompanyVerification,company).existence=='confirmed'
        action=svc.review(a['candidate_id'],'industry','confirmed','Reviewer','Independent industry evidence','https://example.org/industry-evidence')
        assert s.get(CompanyVerification,company).industry_relevance=='confirmed'
        svc.undo_review(action,'Reviewer','Wrong industry label')
        assert s.get(CompanyVerification,company).industry_relevance=='unknown'
        assert s.get(CompanyVerification,company).existence=='confirmed'


def test_acra_sales_gate_revoked_when_industry_review_changes(tmp_path):
    engine,c,_=setup_db(tmp_path)
    with Session(engine) as s,s.begin():
        svc=ACRAService(s,c);a=svc.stage(record(synthetic=False),rights_for(c,DATASET),run_id=None)
        company=svc.promote(a['candidate_id'],'Reviewer','Registry candidate only')
        EnrichmentService(s).verify_company(company,'existence','confirmed','Reviewer','Independent evidence','https://example.org/identity')
        for dimension in ('industry','production'):
            svc.review(a['candidate_id'],dimension,'confirmed','Reviewer','Independent evidence','https://example.org/evidence')
        svc.review(a['candidate_id'],'sales','confirmed','Reviewer','Approved qualified enterprise','https://example.org/evidence')
        svc.review(a['candidate_id'],'industry','rejected','Reviewer','Correct mistaken industry label','https://example.org/evidence')
        assert EnrichmentService(s).sales_rows()==[]


def accept_registry_name(session,company_id):
    from verdantrock_leads.enrichment.models import FieldEvidence
    evidence=session.scalar(select(FieldEvidence).where(FieldEvidence.company_id==company_id))
    EnrichmentService(session).evidence.decide(evidence.evidence_id,'accept','Reviewer','Accept permitted registry name')


def test_location_cannot_change_registry_scope_or_bypass_sales_gate(tmp_path):
    engine,c,_=setup_db(tmp_path)
    with Session(engine) as s,s.begin():
        svc=ACRAService(s,c);a=svc.stage(record(synthetic=False),rights_for(c,DATASET),run_id=None)
        company=svc.promote(a['candidate_id'],'Reviewer','Registry candidate only')
        enrichment=EnrichmentService(s)
        enrichment.verify_company(company,'existence','confirmed','Reviewer','Independent identity evidence','https://example.org/identity')
        svc.review(a['candidate_id'],'industry','confirmed','Reviewer','Independent industry evidence','https://example.org/industry')
        accept_registry_name(s,company)
        # A later independent factory location must not change the company's registry provenance.
        s.add(BusinessLocation(company_id=company,latitude=1.3,longitude=103.8));s.flush()
        assert enrichment.sales_rows()==[]
        assert enrichment.list_companies()[0]['scope']=='acra_legal_entity'
        svc.review(a['candidate_id'],'candidate','rejected','Reviewer','Withdraw candidate admission','https://example.org/review')
        with pytest.raises(ValueError,match='license'):enrichment.company(company)


def test_failed_filter_still_counts_received_rows_and_stops_batch(tmp_path):
    engine,c,_=setup_db(tmp_path)
    w=Wire([Response(),Response(payload=page([row(primary_ssic_code='99999')]))])
    result=execute_pilot(engine,c,auth(c),session=w,sleeper=lambda _:None)
    assert result['status']=='failed' and result['error_code']=='filter_unverified'
    assert result['actual_requests']==2 and len(w.calls)==2
    assert result['returned_records']==1 and result['new_candidates']==0
    with Session(engine) as s:
        stored=json.loads(s.scalar(select(ACRARun.statistics_json)))
        assert stored['returned_records']==1
        assert s.scalar(select(func.count()).select_from(ACRACandidate))==0


def test_rejected_promoted_candidate_can_be_readmitted_with_audit(tmp_path):
    engine,c,_=setup_db(tmp_path)
    with Session(engine) as s,s.begin():
        svc=ACRAService(s,c);a=svc.stage(record(synthetic=False),rights_for(c,DATASET),run_id=None)
        company=svc.promote(a['candidate_id'],'Reviewer','Registry candidate only')
        svc.review(a['candidate_id'],'candidate','rejected','Reviewer','Admission withdrawn','https://example.org/review')
        with pytest.raises(ValueError,match='rejected'):svc.promote(a['candidate_id'],'Reviewer','Cannot bypass withdrawal')
        svc.review(a['candidate_id'],'candidate','unknown','Reviewer','Clear mistaken withdrawal for re-review','https://example.org/review')
        assert svc.promote(a['candidate_id'],'Reviewer','Explicit re-admission after fresh rights check')==company
        assert svc.enrichment_handoff(a['candidate_id'])['company_id']==company
        assert s.scalar(select(func.count()).select_from(Company))==1
        latest=s.scalar(select(ACRAAction).where(ACRAAction.candidate_id==a['candidate_id']).order_by(ACRAAction.created_at.desc()))
        assert latest.action=='readmit_registry_candidate' and json.loads(latest.after_json)['status']=='approved'


@pytest.mark.parametrize('revoke',['industry','candidate','existence'])
def test_quality_sales_eligibility_matches_export_after_revocation(tmp_path,revoke):
    from verdantrock_leads.b2b_sources.acra.quality import registry_quality
    engine,c,_=setup_db(tmp_path)
    with Session(engine) as s,s.begin():
        svc=ACRAService(s,c);a=svc.stage(record(synthetic=False),rights_for(c,DATASET),run_id=None)
        company=svc.promote(a['candidate_id'],'Reviewer','Registry candidate only')
        enrichment=EnrichmentService(s)
        enrichment.verify_company(company,'existence','confirmed','Reviewer','Independent identity evidence','https://example.org/identity')
        for dimension in ('industry','production'):
            svc.review(a['candidate_id'],dimension,'confirmed','Reviewer','Independent evidence','https://example.org/evidence')
        svc.review(a['candidate_id'],'sales','confirmed','Reviewer','Approve qualified company','https://example.org/evidence')
        accept_registry_name(s,company)
        # A synthetic call ledger in a temporary DB permits testing the real-metric branch.
        run=ACRARun(authorization_id='fixture-quality-ledger',authorization_json='{}',plan_json='{}',
            status='completed_bounded',started_at=NOW.isoformat(),statistics_json='{"returned_records":1}')
        s.add(run);s.flush()
        s.add(ACRACall(run_id=run.id,sequence=1,operation='search',dataset_id=DATASET,parameters_json='{}',
            status='ok',http_status=200,started_at=NOW.isoformat(),response_bytes=1))
        assert len(enrichment.sales_rows())==1
    assert registry_quality(tmp_path/'test.sqlite3',c)['real_trial_metrics']['sales_approved']==1
    with Session(engine) as s,s.begin():
        svc=ACRAService(s,c)
        if revoke=='existence':
            EnrichmentService(s).verify_company(company,'existence','unknown','Reviewer','Reopen identity verification','https://example.org/review')
        else:svc.review(a['candidate_id'],revoke,'rejected','Reviewer','Correct mistaken approval','https://example.org/review')
        assert EnrichmentService(s).sales_rows()==[]
    assert registry_quality(tmp_path/'test.sqlite3',c)['real_trial_metrics']['sales_approved']==0
