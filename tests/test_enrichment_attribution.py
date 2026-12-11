"""Synthetic publisher, counterpart and facility assertions through the offline enrichment path."""
import json
from hashlib import sha256

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from verdantrock_leads.enrichment.config import EnrichmentConfig
from verdantrock_leads.enrichment.models import FieldEvidence
from verdantrock_leads.enrichment.offline_html import parse_offline_html
from verdantrock_leads.enrichment.service import EnrichmentService
from verdantrock_leads.models import Base, BusinessLocation, Company, SourceRecord


PUBLISHER = 'Alder Materials Pte Ltd'
MAKER = 'Birch Precast Sdn Bhd'
DEVICE = 'Cedar Equipment Pte Ltd'
URL = 'https://alder.test/'


@pytest.fixture
def enrich(tmp_path):
    engine = create_engine(f'sqlite:///{(tmp_path / "isolated.sqlite3").as_posix()}')
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        company = Company(company_name=PUBLISHER, normalized_name='alder materials', country_code='SG')
        session.add(company)
        session.flush()
        site_location = BusinessLocation(company_id=company.internal_id, latitude=1.3, longitude=103.8)
        session.add(site_location)
        session.flush()
        session.add(SourceRecord(company_id=company.internal_id, location_id=site_location.id, source_provider='overture',
                                 source_record_id='synthetic', source_version='test',
                                 source_license='CDLA-Permissive-2.0', dedupe_reason='test'))
        service = EnrichmentService(session, EnrichmentConfig(min_interval_seconds=0))
        site = service.add_website(company.internal_id, URL, 'manual', 'reviewer', 'Fixture', confirmed=True)
        service.permit(site.id, 'reviewer', 'Fixture permission', URL + 'terms')

        def run(html):
            def wire(url):
                if url.endswith('robots.txt'):
                    return 200, 'text/plain', b'User-agent: *\nDisallow:'
                assert url == URL
                return 200, 'text/html', html
            metrics = service.run(company.internal_id, wire=wire)
            rows = session.scalars(select(FieldEvidence)).all()
            assert all(row.company_id == company.internal_id and row.business_location_id is None for row in rows)
            return metrics, rows

        yield run
    engine.dispose()


def fields(rows, field):
    return {row.field_value for row in rows if row.field_name == field}


QUOTED = f"""<title>{PUBLISHER}</title>
<p>We distribute PHC concrete piles.</p>
<p>{MAKER} says:</p>
<blockquote><p>We manufacture PHC concrete piles.</p>
<p>We operate Willow Forge Factory in Malaysia.</p></blockquote>
""".encode()


def test_publisher_role_and_exact_evidence_exclude_quoted_manufacturer(enrich):
    metrics, rows = enrich(QUOTED)
    assert metrics['status'] == 'extracted_pending_review'
    assert fields(rows, 'business_role') == {'distributor'}
    assert not fields(rows, 'factory_evidence')
    evidence = next(row for row in rows if row.field_name == 'business_role')
    assert evidence.verification_status == 'pending'
    note = json.loads(evidence.notes)
    assert note['content_sha256'] == sha256(QUOTED).hexdigest()
    assert note['locator'].startswith('visible text at 2:')


def test_publisher_does_not_inherit_third_party_phones_or_org_fields(enrich):
    html = f"""<title>{PUBLISHER}</title>
    <p>{PUBLISHER} office phone: +65 6111 2222</p>
    <p>{MAKER} office phone: +65 6333 4444</p>
    <p>{MAKER} operates Fern Bay Factory in Malaysia.</p>
    <script type="application/ld+json">{{"@graph":[
      {{"@type":"Organization","legalName":"{PUBLISHER}","telephone":"+6561112222",
         "address":{{"addressCountry":"SG","addressLocality":"Alder Town"}}}},
      {{"@type":"Organization","legalName":"{MAKER}","telephone":"+6563334444",
         "address":{{"addressCountry":"MY","addressLocality":"Birch Town"}}}}
    ]}}</script>""".encode()
    metrics, rows = enrich(html)
    assert metrics['status'] == 'extracted_pending_review'
    assert fields(rows, 'phone') == {'+6561112222'}
    assert fields(rows, 'company_name') == {PUBLISHER}
    assert fields(rows, 'city') == {'Alder Town'}
    assert 'Birch Town' not in str(metrics) and '+6563334444' not in str(metrics)


def candidates(html):
    from verdantrock_leads.enrichment.attribution import attribute_page

    parsed = parse_offline_html(URL, html, country='SG', page_id='sample')
    return attribute_page(parsed, PUBLISHER, 'SG')


def triples(result):
    return {(r.subject, r.relation, r.object) for r in result.claims if r.status == 'observed'}


def test_quote_has_manufacturer_operator_and_facility_location_candidates():
    result = candidates(QUOTED)
    assert (PUBLISHER, 'distributes', 'PHC concrete piles') in triples(result)
    assert (MAKER, 'manufactures', 'PHC concrete piles') in triples(result)
    assert (MAKER, 'operates', 'Willow Forge Factory') in triples(result)
    assert ('Willow Forge Factory', 'located_in', 'Malaysia') in triples(result)
    assert not any(a == PUBLISHER and b in {'manufactures', 'operates'} for a, b, _ in triples(result))
    manufacture = next(r for r in result.claims if r.relation == 'manufactures')
    assert 'at 4:' in manufacture.locator and 'at 3:' in manufacture.locator
    assert manufacture.content_sha256 == sha256(QUOTED).hexdigest()


def test_distinct_addresses_contacts_and_equipment_roles():
    html = f"""<address>{PUBLISHER} registered address: 1 Alder Road</address>
    <p>{PUBLISHER} contact address: 2 Alder Road</p>
    <p>{PUBLISHER} sales email: sales@alder.test</p>
    <p>{MAKER} office phone: +60 3211 12345</p>
    <p>{DEVICE} supplies equipment: Nip Roller Mill.</p>
    <p>{MAKER} uses Nip Roller Mill at Fern Bay Factory.</p>
    <p>{MAKER} operates Fern Bay Factory in Malaysia.</p>
    <p>Fern Bay Factory production address: 7 Fern Road</p>""".encode()
    known = triples(candidates(html))
    assert (PUBLISHER, 'registered_address', '1 Alder Road') in known
    assert (PUBLISHER, 'contact_address', '2 Alder Road') in known
    assert ('Fern Bay Factory', 'production_address', '7 Fern Road') in known
    assert (PUBLISHER, 'email', 'sales@alder.test') in known
    assert (MAKER, 'phone', '+60321112345') in known
    assert (DEVICE, 'supplies_equipment', 'Nip Roller Mill') in known
    assert (MAKER, 'uses_equipment', 'Nip Roller Mill') in known
    assert (MAKER, 'operates', 'Fern Bay Factory') in known
    assert not any(a == DEVICE and b in {'uses_equipment', 'operates'} for a, b, _ in known)


def test_table_rows_and_product_nodes_never_share_another_product_manufacturer(enrich):
    html = f"""<table><tr><th>Product</th><th>Manufacturer</th><th>Supplier</th></tr>
    <tr><td>Plate A</td><td>{MAKER}</td><td>{PUBLISHER}</td></tr>
    <tr><td>Plate B</td><td>{DEVICE}</td><td>Evergreen Sales Ltd</td></tr></table>
    <script type="application/ld+json">{{"@type":"Product","name":"Plate C",
    "manufacturer":{{"@type":"Organization","name":"{MAKER}"}}}}</script>""".encode()
    result = candidates(html)
    known = triples(result)
    assert (MAKER, 'manufactures', 'Plate A') in known
    assert (DEVICE, 'manufactures', 'Plate B') in known
    assert (MAKER, 'manufactures', 'Plate C') in known
    assert (PUBLISHER, 'supplies', 'Plate A') in known
    assert (PUBLISHER, 'supplies', 'Plate B') not in known
    assert all(' at ' in x.locator for x in result.claims)
    _, rows = enrich(html)
    assert fields(rows, 'products') == {'Plate A'}


def test_conflicts_unattributed_quote_and_aliases_remain_for_review(enrich):
    html = f"""<p>We are a distributor.</p>
    <blockquote>We manufacture concrete piles and operate Willow Forge Factory.</blockquote>
    <p>{MAKER} operates Willow Forge Factory in Malaysia.</p>
    <figcaption>{MAKER} operates Willow Forge Factory in Singapore.</figcaption>
    <p>{MAKER} operates Willow Forge Factory in Malaysia.</p>
    <p>{MAKER} operates Willow Forge in Malaysia.</p>
    <p>{MAKER} may operate another facility.</p>""".encode()
    result = candidates(html)
    assert (PUBLISHER, 'role', 'distributor') in triples(result)
    assert not any(c.relation == 'manufactures' and c.subject == PUBLISHER for c in result.claims)
    assert {c.object for c in result.claims if c.relation == 'located_in'
            and c.subject == 'Willow Forge Factory' and c.status == 'conflict'} == {'Malaysia', 'Singapore'}
    assert sum(c.relation == 'operates' and c.object == 'Willow Forge Factory' for c in result.claims) == 1
    assert result.possible_duplicates
    assert ('Willow Forge', 'located_in', 'Malaysia') in triples(result)
    assert any(c.object == 'another facility' and c.status == 'unknown' for c in result.claims)
    _, rows = enrich(html)
    assert not fields(rows, 'factory_evidence')


def test_inline_quotation_and_passive_product_remain_with_the_named_manufacturer(enrich):
    html = f"""<p>We distribute PHC piles manufactured by {MAKER}.</p>
    <p>{MAKER} said: “We manufacture PHC piles. We operate Fern Bay Factory in Malaysia.”</p>
    <p>“We operate Unknown Factory in Singapore.”</p>""".encode()
    result = candidates(html)
    assert (MAKER, 'manufactures', 'PHC piles') in triples(result)
    assert (MAKER, 'operates', 'Fern Bay Factory') in triples(result)
    assert (PUBLISHER, 'distributes', 'PHC piles') in triples(result)
    assert any(c.object == 'Unknown Factory in Singapore' and c.status == 'unknown' for c in result.claims)
    _, rows = enrich(html)
    assert fields(rows, 'business_role') == {'distributor'}
    assert not fields(rows, 'factory_evidence')


def test_unresolved_structured_actor_and_merged_table_cells_do_not_project_products(enrich):
    html = f"""<p>We are a distributor.</p>
    <table><tr><th>Product</th><th>Manufacturer</th><th>Supplier</th></tr>
    <tr><td colspan="2">Unassigned plate</td><td>{PUBLISHER}</td><td>{MAKER}</td></tr></table>
    <script type="application/ld+json">{{"@type":"Product","name":"Unscoped Item",
      "manufacturer":{{"@id":"#unresolved"}},"provider":{{"@type":"Person","name":"{PUBLISHER}"}}}}</script>
    <script type="application/ld+json">{{"@type":"Product","name":"Same name in another country",
      "manufacturer":{{"@type":"Organization","name":"{PUBLISHER}","address":{{"addressCountry":"MY"}}}}}}</script>
    """.encode()
    result = candidates(html)
    assert any(c.object == 'Unscoped Item' and c.status == 'unknown' for c in result.claims)
    assert not any(c.object == 'Unassigned plate' for c in result.claims)
    _, rows = enrich(html)
    assert not fields(rows, 'products')


def test_regular_publisher_does_not_need_an_extra_review_queue(enrich):
    html = """<p>我们生产商品混凝土。</p>
    <p>We operate Alder Factory in Singapore.</p>""".encode()
    result, rows = enrich(html)
    assert fields(rows, 'business_role') == {'manufacturer'}
    assert len(fields(rows, 'factory_evidence')) == 1
    assert all(row.verification_status == 'pending' for row in rows)
    assert result['html_parsing'][0]['attribution']['mixed_subjects'] is False


def test_same_domain_link_in_third_party_contact_block_does_not_bind_to_publisher(enrich):
    html = f"""<p>{PUBLISHER} sales email: <a href="mailto:sales@alder.test">Sales</a></p>
    <p>{MAKER} contact: <a href="mailto:export@alder.test">Export</a></p>""".encode()
    metrics, rows = enrich(html)
    assert fields(rows, 'email') == {'sales@alder.test'}
    assert 'export@alder.test' not in str(metrics)
    assert (MAKER, 'email', 'export@alder.test') in triples(candidates(html))
    row = next(row for row in rows if row.field_name == 'email')
    assert 'a[href] at 1:' in json.loads(row.notes)['locator']
