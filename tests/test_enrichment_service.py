"""Synthetic enrichment workflow and CLI; network is injected or blocked."""
import json
from pathlib import Path
import pytest
from sqlalchemy import create_engine,select
from sqlalchemy.orm import Session
from verdantrock_leads.models import Base,Company,CompanyVerification,SourceRecord,BusinessLocation


@pytest.fixture
def db(tmp_path):
    from verdantrock_leads.enrichment import models
    engine=create_engine(f'sqlite:///{tmp_path / "synthetic.sqlite3"}')
    Base.metadata.create_all(engine)
    with Session(engine) as s:
        c=Company(company_name='Alpha Concrete Sdn Bhd',normalized_name='alpha concrete',country_code='MY',region='Kuala Lumpur',website='https://alpha.test/',phone='+60311112222')
        s.add(c);s.flush();l=BusinessLocation(company_id=c.internal_id,address='1 Test Road',latitude=3.1,longitude=101.7)
        s.add(l);s.flush()
        s.add(SourceRecord(company_id=c.internal_id,location_id=l.id,source_provider='overture',source_record_id='fixture',source_version='fixture',source_license='CDLA-Permissive-2.0',dedupe_reason='fixture'))
        s.commit();yield s,c,engine


def synthetic_wire(url):
    if url.endswith('robots.txt'):return 200,'text/plain',b'User-agent: *\nDisallow:'
    return 200,'text/html',b'''<title>Alpha Concrete Sdn Bhd</title>
    <script type="application/ld+json">{"@type":"Organization","name":"Alpha Concrete Sdn Bhd","telephone":"+60311112222","address":{"addressCountry":"MY","streetAddress":"1 Test Road"}}</script>
    <p>We manufacture ready mix concrete. We operate our concrete factory at Lot 1.</p>
    <a href="/contact">Contact</a><a href="mailto:sales@alpha.test">Sales</a>'''


def test_unknown_permission_blocks_page_fetch_and_value_storage(db):
    from verdantrock_leads.enrichment.service import EnrichmentService
    from verdantrock_leads.enrichment.models import FieldEvidence
    s,c,_=db;svc=EnrichmentService(s)
    calls=[]
    report=svc.run(c.internal_id,wire=lambda u:calls.append(u))
    assert report['status']=='permission_unknown'
    assert not calls and not s.scalars(select(FieldEvidence)).all()


def test_licensed_run_proposes_fields_without_confirming_human_dimensions(db):
    from verdantrock_leads.enrichment.service import EnrichmentService
    from verdantrock_leads.enrichment.config import EnrichmentConfig
    from verdantrock_leads.enrichment.models import FieldEvidence
    s,c,_=db;svc=EnrichmentService(s,EnrichmentConfig(min_interval_seconds=0))
    w=svc.add_website(c.internal_id,'https://alpha.test/','manual','reviewer','Independently supplied')
    svc.permit(w.id,'reviewer','Company authorizes automated access and CRM storage','https://alpha.test/terms')
    report=svc.run(c.internal_id,wire=synthetic_wire)
    assert report['pages']==2 and report['email_count']==1
    assert report['industry_verified'] is False
    assert c.email is None
    assert s.get(CompanyVerification,c.internal_id) is None
    emails=s.scalars(select(FieldEvidence).where(FieldEvidence.field_name=='email')).all()
    assert emails[0].source_provider=='official_website' and emails[0].permission_id==w.id


def test_authorized_nested_name_keeps_original_bytes_and_review_boundary(db):
    from hashlib import sha256
    from verdantrock_leads.enrichment.config import EnrichmentConfig
    from verdantrock_leads.enrichment.models import CompanyFact, FieldEvidence
    from verdantrock_leads.enrichment.offline_html import RULESET, COMPONENT_VERSION
    from verdantrock_leads.enrichment.service import EnrichmentService
    from verdantrock_leads.models import ReviewItem

    session, company, _ = db
    service = EnrichmentService(session, EnrichmentConfig(auto_apply=True, min_interval_seconds=0))
    website = service.add_website(company.internal_id, 'https://alpha.test/', 'manual', 'reviewer', 'Fixture', confirmed=True)
    service.permit(website.id, 'reviewer', 'Fixture permission', 'https://alpha.test/terms')
    nested = '''<script type="application/ld+json">{"mainEntity":{"@graph":[
      {"@type":"Corporation","legalName":"ALPHA Concrete Sdn Bhd","description":"Café",
       "address":{"addressCountry":"MY","addressLocality":"Claimed town","streetAddress":"Unassigned place"},
       "email":"sales@alpha.test"},
      {"@type":"LocalBusiness","name":"Alpha Concrete LLC","address":{"addressCountry":"MY"}},
      {"@type":"Corporation","name":"alpha concrete sdn bhd","address":{"addressCountry":"US"}}
    ]}}</script>'''.encode('cp1252')
    calls = []

    def wire(url):
        calls.append(url)
        if url.endswith('robots.txt'):
            return synthetic_wire(url)
        return 200, 'text/html; charset="windows-1252"', nested

    report = service.run(company.internal_id, wire=wire)
    assert calls == ['https://alpha.test/robots.txt', 'https://alpha.test/']
    assert report['status'] == 'extracted_pending_review'
    assert report['html_parsing'][0]['status'] == 'parsed'
    observations = session.scalars(select(FieldEvidence).where(FieldEvidence.field_name == 'company_name')).all()
    assert [e.field_value for e in observations] == ['ALPHA Concrete Sdn Bhd']
    evidence = observations[0]
    assert evidence.verification_status == 'conflict' and evidence.permission_id == website.id
    assert evidence.source_url == website.website_url and evidence.business_location_id is None
    assert json.loads(evidence.notes) == {
        'claim': 'unverified_page_observation', 'page_id': 'page-1', 'content_sha256': sha256(nested).hexdigest(),
        'method': 'jsonld', 'locator': 'JSON-LD script 1 at 1:1 $/mainEntity/@graph/0/legalName',
        'ruleset': RULESET, 'component_version': COMPONENT_VERSION,
    }
    assert session.scalar(select(ReviewItem).where(ReviewItem.source_record_id == evidence.evidence_id))
    assert not session.scalars(select(FieldEvidence).where(FieldEvidence.field_name.in_(('address', 'city', 'email')))).all()
    assert session.scalar(select(CompanyFact).where(CompanyFact.field_name == 'company_name')) is None
    assert company.company_name == 'Alpha Concrete Sdn Bhd'
    assert session.get(CompanyVerification, company.internal_id) is None
    service.run(company.internal_id, wire=wire)
    assert session.scalars(select(FieldEvidence).where(FieldEvidence.field_name == 'company_name')).all() == observations


def test_structured_enrichment_respects_legacy_identity_and_decode_fallback(db):
    from verdantrock_leads.enrichment.config import EnrichmentConfig
    from verdantrock_leads.enrichment.models import FieldEvidence
    from verdantrock_leads.enrichment.service import EnrichmentService

    session, company, _ = db
    service = EnrichmentService(session, EnrichmentConfig(min_interval_seconds=0))
    website = service.add_website(company.internal_id, 'https://alpha.test/', 'manual', 'reviewer', 'Fixture')
    service.permit(website.id, 'reviewer', 'Fixture permission', 'https://alpha.test/terms')

    def wire(url):
        status, mime, body = synthetic_wire(url)
        return status, mime if url.endswith('robots.txt') else 'text/html; charset=unsupported', body

    blocked = service.run(company.internal_id, wire=lambda url: (
        synthetic_wire(url) if url.endswith('robots.txt') else (200, 'text/html', b'<title>Alpha Concrete Sdn Bhd</title>')))
    assert blocked['status'] == 'website_identity_needs_review' and blocked['html_parsing'] == []
    assert not session.scalars(select(FieldEvidence)).all()

    service.verify_website(website.id, 'reviewer', 'Fixture confirmation')
    fallback = service.run(company.internal_id, wire=wire)
    assert [page['status'] for page in fallback['html_parsing']] == ['legacy_fallback', 'legacy_fallback']
    assert all(page['issues'] == ['encoding_not_supported'] for page in fallback['html_parsing'])
    assert fallback['status'] == 'extracted_pending_review' and fallback['email_count'] == 1
    assert session.scalar(select(FieldEvidence).where(FieldEvidence.field_name == 'company_name'))


def test_source_mismatch_and_unlicensed_company_are_rejected(db):
    from verdantrock_leads.enrichment.service import EnrichmentService
    s,c,_=db;svc=EnrichmentService(s)
    with pytest.raises(ValueError):svc.add_website(c.internal_id,'https://alpha.test/','google_places','r','reason')
    source=s.scalar(select(SourceRecord));source.source_license=None;s.flush()
    with pytest.raises(ValueError):svc.run(c.internal_id,wire=synthetic_wire)


def test_proposal_export_requires_human_identity_and_evidence_approval(db,tmp_path):
    from verdantrock_leads.enrichment.service import EnrichmentService
    from verdantrock_leads.enrichment.evidence import EvidenceManager
    from verdantrock_leads.enrichment.models import Proposal
    s,c,_=db;svc=EnrichmentService(s)
    assert svc.export(tmp_path/'empty.csv')==0
    e=EvidenceManager(s).propose(Proposal(company_id=c.internal_id,field_name='email',field_value='sales@alpha.test',source_provider='manual',source_url='https://alpha.test/contact',license_status='permitted',rights_basis='Company authorized reuse',reviewer='person',confidence=1))
    EvidenceManager(s).decide(e.evidence_id,'accept','person','Business email confirmed')
    s.add(CompanyVerification(company_id=c.internal_id,industry_relevance='confirmed',existence='confirmed'))
    s.flush();assert svc.export(tmp_path/'sales.csv')==1
    text=(tmp_path/'sales.csv').read_text(encoding='utf-8-sig')
    assert 'sales@alpha.test' in text and 'evidence_id' in text


def test_enrichment_cli_list_and_status_use_existing_config(db,tmp_path,capsys):
    from verdantrock_leads.cli import main
    import shutil,yaml
    s,c,engine=db;s.commit();root=Path(__file__).resolve().parents[1]
    cfg=tmp_path/'config';shutil.copytree(root/'config',cfg)
    data=yaml.safe_load((cfg/'app.yaml').read_text());data['database_url']=str(engine.url)
    (cfg/'app.yaml').write_text(yaml.safe_dump(data))
    assert main(['--config-dir',str(cfg),'enrich','list'])==0
    assert c.internal_id in capsys.readouterr().out
    assert main(['--config-dir',str(cfg),'enrich','status','--company-id',c.internal_id])==0
    assert 'purchase_need' in capsys.readouterr().out


def test_company_verification_preserves_independent_dimensions(db):
    from verdantrock_leads.enrichment.service import EnrichmentService
    s,c,_=db;s.add(CompanyVerification(company_id=c.internal_id,contact='confirmed'));s.flush()
    EnrichmentService(s).verify_company(c.internal_id,'industry_relevance','confirmed','operator','Independent evidence','https://alpha.test/about')
    v=s.get(CompanyVerification,c.internal_id)
    assert v.industry_relevance=='confirmed' and v.contact=='confirmed' and v.existence=='unknown'


def test_legacy_backfill_has_evidence_but_is_not_new_verification(db):
    from verdantrock_leads.enrichment.service import EnrichmentService
    from verdantrock_leads.enrichment.models import FieldEvidence
    s,c,_=db;svc=EnrichmentService(s)
    result=svc.backfill_existing(c.internal_id)
    assert result>0 and svc.backfill_existing(c.internal_id)==0
    assert all(e.verification_status=='source_observed' for e in s.scalars(select(FieldEvidence)))
    assert c.verification_status=='unverified' and s.get(CompanyVerification,c.internal_id) is None


def test_quality_unknown_values_are_not_sales_validation(db):
    from verdantrock_leads.enrichment.quality import quality_report
    from verdantrock_leads.enrichment.service import EnrichmentService
    s,c,_=db
    r=quality_report(EnrichmentService(s),[{'status':'awaiting_discovery','scope':'isolated_odbl'}])
    assert r['candidate_records']==2 and r['distinct_legal_entities']=='unknown'
    assert r['identity_verified']==0 and r['sales_eligible_companies']==0
    assert r['contact_delivery_verified']=='unknown'


def test_manual_confirmation_cannot_override_country_conflict(db):
    from verdantrock_leads.enrichment.service import EnrichmentService
    from verdantrock_leads.enrichment.config import EnrichmentConfig
    s,c,_=db;svc=EnrichmentService(s,EnrichmentConfig(min_interval_seconds=0))
    w=svc.add_website(c.internal_id,'https://alpha.test/','manual','op','independent',confirmed=True)
    svc.permit(w.id,'op','Explicit company permission','https://alpha.test/terms')
    def wrong_country(u):
        if u.endswith('robots.txt'):return 200,'text/plain',b'User-agent: *\nDisallow:'
        return 200,'text/html',b'<script type="application/ld+json">{"@type":"Organization","name":"Alpha Concrete","address":{"addressCountry":"US"}}</script>'
    r=svc.run(c.internal_id,wire=wrong_country)
    assert r['status']=='identity_country_conflict' and r['field_count']==0


def test_field_cli_review_undo_and_safe_export(db,tmp_path,capsys):
    from verdantrock_leads.cli import main
    import shutil,yaml
    s,c,engine=db;s.commit();root=Path(__file__).resolve().parents[1]
    cfg=tmp_path/'config';shutil.copytree(root/'config',cfg)
    data=yaml.safe_load((cfg/'app.yaml').read_text());data['database_url']=str(engine.url)
    (cfg/'app.yaml').write_text(yaml.safe_dump(data))
    base=['--config-dir',str(cfg),'enrich']
    assert main(base+['propose','--company-id',c.internal_id,'--field','email','--value','sales@alpha.test',
        '--source-url','https://alpha.test/contact','--rights-basis','Company authorized reuse','--actor','test'])==0
    e=json.loads(capsys.readouterr().out)['evidence_id']
    assert main(base+['decide','--evidence-id',e,'--action','accept','--actor','test','--reason','Confirmed'])==0
    action=json.loads(capsys.readouterr().out)['action_id'];s.expire_all();assert c.email=='sales@alpha.test'
    assert main(base+['undo','--action-id',action,'--actor','test','--reason','Mistake'])==0
    s.expire_all();assert c.email is None


def test_cross_queue_undo_cannot_reset_later_verification(db):
    from verdantrock_leads.enrichment.service import EnrichmentService
    from verdantrock_leads.review import apply_action
    from verdantrock_leads.models import ReviewItem
    s,c,_=db;svc=EnrichmentService(s)
    a=svc.verify_company(c.internal_id,'industry_relevance','confirmed','op','industry','https://alpha.test/about')
    source=s.scalar(select(SourceRecord));item=ReviewItem(source_provider='overture',source_record_id=source.source_record_id,reason='other queue',evidence_json='{}')
    s.add(item);s.flush();apply_action(s,item.id,'verify','op','contact',dimension='contact',value='confirmed')
    with pytest.raises(ValueError):apply_action(s,a.review_id,'undo','op','old undo')
    assert s.get(CompanyVerification,c.internal_id).contact=='confirmed'


def test_business_field_points_to_page_with_claim(db):
    from verdantrock_leads.enrichment.service import EnrichmentService
    from verdantrock_leads.enrichment.config import EnrichmentConfig
    from verdantrock_leads.enrichment.models import FieldEvidence
    s,c,_=db;svc=EnrichmentService(s,EnrichmentConfig(min_interval_seconds=0))
    w=svc.add_website(c.internal_id,'https://alpha.test/','manual','op','independent',confirmed=True)
    svc.permit(w.id,'op','Explicit access/storage permission','https://alpha.test/terms')
    def wire(u):
        if u.endswith('robots.txt'):return 200,'text/plain',b'User-agent: *\nDisallow:'
        if u.endswith('/products'):return 200,'text/html',b'<p>We manufacture precast concrete pipes.</p>'
        return 200,'text/html',(b'<h1>Alpha</h1><p>We do not produce ready-mix concrete. We work with concrete.</p>'
                                b'<a href="/products">Products</a>')
    svc.run(c.internal_id,wire=wire)
    facts=s.scalars(select(FieldEvidence).where(FieldEvidence.field_name=='business_role')).all()
    assert len(facts)==1 and facts[0].source_url=='https://alpha.test/products'
    product, = s.scalars(select(FieldEvidence).where(FieldEvidence.field_name=='products')).all()
    assert product.field_value=='precast_concrete' and product.source_url=='https://alpha.test/products'


def test_rejected_website_blocks_old_proposal_approval(db):
    from verdantrock_leads.enrichment.service import EnrichmentService
    from verdantrock_leads.enrichment.models import Proposal
    s,c,_=db;svc=EnrichmentService(s)
    w=svc.add_website(c.internal_id,'https://alpha.test/','manual','op','independent',confirmed=True)
    svc.permit(w.id,'op','Explicit access/storage permission','https://alpha.test/terms')
    e=svc.evidence.propose(Proposal(company_id=c.internal_id,field_name='email',field_value='sales@alpha.test',
        source_provider='official_website',source_url='https://alpha.test/contact',license_status='permitted',
        permission_id=w.id,rights_basis=w.rights_basis,confidence=0.9))
    svc.verify_website(w.id,'op','Wrong company',confirmed=False)
    with pytest.raises(ValueError):svc.evidence.decide(e.evidence_id,'accept','op','Accept old field')


def test_custom_osm_database_option_used_by_cli(db,tmp_path,capsys):
    import shutil,yaml
    from verdantrock_leads.cli import main
    from verdantrock_leads.multi_source.odbl_store import ODbLStore
    from verdantrock_leads.multi_source.types import Candidate
    s,c,engine=db;s.commit();root=Path(__file__).resolve().parents[1]
    cfg=tmp_path/'config';shutil.copytree(root/'config',cfg)
    app=yaml.safe_load((cfg/'app.yaml').read_text());app['database_url']=str(engine.url);(cfg/'app.yaml').write_text(yaml.safe_dump(app))
    providers=yaml.safe_load((cfg/'providers.yaml').read_text());providers['osm']['options']['database']=str(tmp_path/'isolated.sqlite3')
    (cfg/'providers.yaml').write_text(yaml.safe_dump(providers))
    store=ODbLStore(tmp_path/'isolated.sqlite3')
    store.save(Candidate(source_provider='osm',source_record_id='node/fixture',source_version='1',country_code='MY',region='Kuala Lumpur',company_name='Synthetic Facility',latitude=3.1,longitude=101.7),{'status':'matched'},'fixture')
    assert main(['--config-dir',str(cfg),'enrich','list'])==0
    result=json.loads(capsys.readouterr().out)
    assert [x['source_record_id'] for x in result['osm_facilities']]==['node/fixture']


def test_revoked_permission_still_allows_reject_and_quality_excludes_approved(db):
    from verdantrock_leads.enrichment.service import EnrichmentService
    from verdantrock_leads.enrichment.models import Proposal
    from verdantrock_leads.enrichment.quality import quality_report
    s,c,_=db;svc=EnrichmentService(s)
    w=svc.add_website(c.internal_id,'https://alpha.test/','manual','op','independent',confirmed=True)
    svc.permit(w.id,'op','Explicit permission','https://alpha.test/terms')
    def p(field,value):return Proposal(company_id=c.internal_id,field_name=field,field_value=value,source_provider='official_website',source_url='https://alpha.test/contact',license_status='permitted',permission_id=w.id,rights_basis=w.rights_basis,confidence=0.9)
    approved=svc.evidence.propose(p('email','sales@alpha.test'));pending=svc.evidence.propose(p('phone','+60311112222'))
    svc.evidence.decide(approved.evidence_id,'accept','op','Approved independently')
    s.add(CompanyVerification(company_id=c.internal_id,industry_relevance='confirmed',existence='confirmed'));s.flush()
    svc.permit(w.id,'op','Permission revoked','https://alpha.test/terms',storage='denied')
    svc.evidence.decide(pending.evidence_id,'reject','op','Reuse denied')
    assert pending.verification_status=='rejected'
    assert quality_report(svc)['sales_eligible_companies']==0
    assert quality_report(svc)['permitted_persisted_fields']==0


def test_sales_export_escapes_formula_in_reviewed_field(db,tmp_path):
    from verdantrock_leads.enrichment.service import EnrichmentService
    from verdantrock_leads.enrichment.models import Proposal
    s,c,_=db;svc=EnrichmentService(s)
    e=svc.evidence.propose(Proposal(company_id=c.internal_id,field_name='company_name',field_value='=HYPERLINK("evil")',
        source_provider='manual',source_url='https://alpha.test/about',license_status='permitted',
        rights_basis='Synthetic explicit company permission',reviewer='test',confidence=1))
    svc.evidence.decide(e.evidence_id,'accept','test','Synthetic malicious input test',resolve_conflict=True)
    s.add(CompanyVerification(company_id=c.internal_id,industry_relevance='confirmed',existence='confirmed'));s.flush()
    out=tmp_path/'safe.csv';svc.export(out)
    import csv
    with out.open(encoding='utf-8-sig',newline='') as f:rows=list(csv.DictReader(f))
    assert rows[0]['field_value'].startswith("'=HYPERLINK")


def test_pilot_runner_commits_cancelled_run(db):
    from verdantrock_leads.enrichment.runner import run_pilot
    from verdantrock_leads.enrichment.service import EnrichmentService
    from verdantrock_leads.enrichment.config import EnrichmentConfig
    from verdantrock_leads.enrichment.models import EnrichmentRun
    s,c,engine=db;svc=EnrichmentService(s)
    w=svc.add_website(c.internal_id,'https://alpha.test/','manual','op','Independent',confirmed=True)
    svc.permit(w.id,'op','Explicit permission','https://alpha.test/terms');s.commit()
    def cancelled(url):raise KeyboardInterrupt()
    rows=run_pilot(str(engine.url),EnrichmentConfig(min_interval_seconds=0),limit=1,wire=cancelled)
    assert len(rows)==1 and rows[0]['status']=='cancelled'
    s.expire_all();assert s.scalar(select(EnrichmentRun)).status=='cancelled'
