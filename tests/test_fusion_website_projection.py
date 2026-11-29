from datetime import datetime, timedelta, timezone
from uuid import uuid4

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from verdantrock_leads.b2b_sources.models import RightsGrant
from verdantrock_leads.enrichment.evidence import EvidenceManager
from verdantrock_leads.enrichment.fusion import WebsiteCollectionScope, WebsiteProjectionPermission, project_website_evidence
from verdantrock_leads.enrichment.models import CompanyFact, FieldEvidence, Proposal, WebsitePermission
from verdantrock_leads.models import Base, Company


@pytest.fixture
def reviewed_site(tmp_path):
    now = datetime.now(timezone.utc)
    engine = create_engine(f'sqlite:///{tmp_path / "synthetic.sqlite3"}')
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        company = Company(company_name='Synthetic Company Pte Ltd', normalized_name='synthetic company',
                          country_code='SG', phone='+6581241234', website='https://directory.test/')
        session.add(company)
        session.flush()
        site = WebsitePermission(company_id=company.internal_id, website_url='https://synthetic.test/',
            discovery_provider='manual', identity_status='human_confirmed', access_status='permitted',
            storage_status='permitted', rights_basis='scoped-owner-terms-v1', terms_url='https://synthetic.test/terms', actor='reviewer')
        session.add(site)
        session.flush()
        grant = RightsGrant(provider_id='official_website', product_id='company_public_profile', dataset_id=site.id,
            contract_reference=site.rights_basis, license_url=site.terms_url, countries=['SG'],
            identity_kinds=['legal_entity'], fields=['business_role', 'email', 'phone'], commercial_internal='permitted',
            b2b_prospecting='permitted', retention='permitted', reviewer='owner',
            reviewed_at=now-timedelta(days=1), expires_at=now+timedelta(days=20))

        def propose(field_name, field_value, *, approve=True, age=5):
            manager = EvidenceManager(session)
            evidence = manager.propose(Proposal(company_id=company.internal_id, field_name=field_name, field_value=field_value,
                source_provider='official_website', source_url='https://synthetic.test/contact', permission_id=site.id,
                observed_at=now-timedelta(days=age), license_status='permitted', rights_basis=site.rights_basis, confidence=0.95))
            if approve:
                manager.decide(evidence.evidence_id, 'accept', 'reviewer', 'Checked source and field')
            return evidence

        yield session, company, site, grant, propose, now+timedelta(seconds=1)
    engine.dispose()


def test_projection_uses_reviewed_current_claims_and_no_raw_company_fallback(reviewed_site):
    session, company, site, grant, propose, now = reviewed_site
    role = propose('business_role', 'manufacturer')
    propose('email', 'sales@synthetic.test', approve=False)
    assert not project_website_evidence(session, company.internal_id, {}, now=now)
    projected = project_website_evidence(session, company.internal_id,
        {site.id: WebsiteProjectionPermission(grant=grant, retention_days=30)}, now=now)
    assert [(item.evidence_id, item.field_name, item.field_value) for item in projected] == [
        (role.evidence_id, 'business_role', 'manufacturer')]
    assert projected[0].expires_at == grant.expires_at


def test_revocation_and_short_field_retention_hide_previous_claims(reviewed_site):
    session, company, site, grant, propose, now = reviewed_site
    propose('business_role', 'manufacturer')
    assert not project_website_evidence(session, company.internal_id,
        {site.id: WebsiteProjectionPermission(grant=grant, retention_days=1)}, now=now)
    permission = WebsiteProjectionPermission(grant=grant, retention_days=30)
    assert project_website_evidence(session, company.internal_id, {site.id: permission}, now=now)
    site.storage_status = 'denied'
    session.flush()
    assert not project_website_evidence(session, company.internal_id, {site.id: permission}, now=now)


@pytest.mark.parametrize('changes', [
    {'dataset_id': 'another-website'}, {'provider_id': 'sg_acra'}, {'expires_at': None},
    {'identity_kinds': ['place']}, {'contract_reference': 'another-rights-reference'},
    {'fields': ['email']}, {'retention': 'unknown'}, {'restricted_for_marketing': True},
])
def test_wrong_source_or_scope_is_ineligible(reviewed_site, changes):
    session, company, site, grant, propose, now = reviewed_site
    propose('business_role', 'manufacturer')
    assert not project_website_evidence(session, company.internal_id,
        {site.id: WebsiteProjectionPermission(grant=grant.model_copy(update=changes), retention_days=30)}, now=now)


def test_reviewed_website_projection_excludes_mobile_and_offdomain_addresses(reviewed_site):
    session, company, site, grant, propose, now = reviewed_site
    propose('phone', company.phone)
    propose('email', 'sales@unrelated.test')
    permission = WebsiteProjectionPermission(grant=grant, retention_days=30)
    assert not project_website_evidence(session, company.internal_id, {site.id: permission}, now=now)


def test_scoped_worker_only_visits_exact_pages_and_keeps_permitted_fields_pending(reviewed_site):
    from verdantrock_leads.enrichment.config import EnrichmentConfig
    from verdantrock_leads.enrichment.service import EnrichmentService

    session, company, site, grant, _, _ = reviewed_site
    permission = WebsiteProjectionPermission(grant=grant.model_copy(update={'fields': ['website']}), retention_days=15)
    scope = WebsiteCollectionScope(enterprise_id=company.internal_id, permission=permission,
        pages=(site.website_url, 'https://synthetic.test/about'))
    service = EnrichmentService(session, EnrichmentConfig(min_interval_seconds=0, auto_apply=True),
        owner_website_source=site.rights_basis)
    calls = []

    def wire(url):
        calls.append(url)
        if url.endswith('robots.txt'):
            return 200, 'text/plain', b'User-agent: *\nAllow: /'
        return 200, 'text/html', b'''<title>Synthetic Company Pte Ltd</title>
            <meta name="description" content="Unlicensed company description">
            <a href="/contact">Contact</a><a href="mailto:sales@synthetic.test">Sales</a>
            <p>We manufacture ready mix concrete. See our factory.</p>'''

    report = service.run(company.internal_id, website_id=site.id, execution_id=str(uuid4()),
        wire=wire, collection_scope=scope)
    assert calls == list(scope.request_urls)
    assert report['status'] == 'extracted_pending_review' and report['email_count'] == 0
    assert 'Unlicensed company description' not in str(report) and 'business' not in report
    [evidence] = session.scalars(select(FieldEvidence)).all()
    assert evidence.field_name == 'website' and evidence.verification_status != 'approved'
    assert not session.scalars(select(CompanyFact)).all()

    site.storage_status = 'denied'
    calls.clear()
    with pytest.raises(ValueError, match='website_collection_scope_denied'):
        service.run(company.internal_id, website_id=site.id, execution_id=str(uuid4()),
            wire=wire, collection_scope=scope)
    assert not calls

    site.storage_status = 'permitted'
    scope.permission.grant.fields.append('email')
    with pytest.raises(ValueError, match='website_scope_unsupported_field'):
        service.run(company.internal_id, website_id=site.id, execution_id=str(uuid4()),
            wire=wire, collection_scope=scope)
    assert not calls


@pytest.mark.parametrize('page', ['https://other.test/', 'https://synthetic.test/a/../about',
    'https://synthetic.test/a/%2e%2e/about', 'https://synthetic.test/robots.txt', 'https://synthetic.test/'])
def test_scoped_review_rejects_noncanonical_or_unauthorized_page_paths(reviewed_site, page):
    _, company, site, grant, _, _ = reviewed_site
    permission = WebsiteProjectionPermission(grant=grant.model_copy(update={'fields': ['website']}), retention_days=15)
    with pytest.raises(ValueError, match='website_scope_'):
        WebsiteCollectionScope(enterprise_id=company.internal_id, permission=permission, pages=(site.website_url, page))
