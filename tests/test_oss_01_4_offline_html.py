"""Constructed offline HTML only. The fixture rejects DNS, sockets, HTTP and SQLite."""
from hashlib import sha256
import json
import socket
import sqlite3
import urllib.request

import pytest
import urllib3

from verdantrock_leads.enrichment.models import Proposal


@pytest.fixture(autouse=True)
def no_external_io(monkeypatch):
    attempts = []

    def blocked(*args, **kwargs):
        attempts.append('unexpected_io')
        raise AssertionError('unexpected external I/O')

    for owner, names in ((socket, ('getaddrinfo', 'create_connection', 'socket')),
                         (urllib.request, ('urlopen',)), (urllib3.PoolManager, ('request',)),
                         (sqlite3, ('connect',))):
        for name in names:
            monkeypatch.setattr(owner, name, blocked)
    yield
    assert attempts == []


def parse(body, **kwargs):
    from verdantrock_leads.enrichment.offline_html import parse_offline_html
    return parse_offline_html('https://alpha.test/info/index.html', body, country='MY', **kwargs)


def values(result, field):
    return {item.value for item in result.observations if item.field == field}


def test_nested_graph_multitype_multiple_scripts_and_evidence():
    body = '''<title>北星 | Alpha</title><meta property="og:description" content="建材企业">
    <script type="application/ld+json">{"@context":"https://schema.org","@graph":[
    {"@type":"WebPage","mainEntity":{"@type":["Thing","https://schema.org/Corporation"],
    "name":"北星建材","legalName":"Alpha Sdn Bhd","url":"/about",
    "address":{"streetAddress":"1 River Road","addressLocality":"Kuala Lumpur"}}}]}</script>
    <script type="application/ld+json">[{"@type":"LocalBusiness","name":"Alpha Outlet"}]</script>'''.encode()
    result = parse(body, page_id='synthetic-graph')
    assert result.status == 'parsed'
    assert values(result, 'company_name') == {'北星建材', 'Alpha Outlet'}
    assert values(result, 'website') == {'https://alpha.test/about'}
    assert values(result, 'legal_name') == {'Alpha Sdn Bhd'}
    assert values(result, 'address') == {'1 River Road'}
    assert values(result, 'description') == {'建材企业'}
    assert result.page.title == '北星 | Alpha'
    found = next(x for x in result.observations if x.field == 'company_name')
    assert found.source_url == result.page.url and found.page_id == 'synthetic-graph'
    assert found.content_sha256 == sha256(body).hexdigest()
    assert found.locator.endswith('/@graph/0/mainEntity/name')
    notes = Proposal(company_id='fixture', field_name='company_name', field_value=found.value,
                     source_provider='official_website', source_url=found.source_url,
                     rights_basis='synthetic fixture, no rights granted', confidence=0,
                     notes=found.proposal_notes()).notes
    assert json.loads(notes)['ruleset'] and json.loads(notes)['component_version']
    assert result.field_status('city') == 'observed'
    assert result.field_status('phone') == 'unknown'


def test_contact_policy_uses_only_existing_rules_and_corporate_context():
    result = parse(b'''<p>sales@alpha.test, person@alpha.test</p>
    <a href="tel:+60121234567">Private mobile</a><a href="tel:+60311112222">Company office</a>
    <a href="mailto:info@alpha.test?subject=x">Contact</a>
    <script type="application/ld+json">{"@type":"Organization","contactPoint":[
    {"contactType":"sales","telephone":"+60322223333"},
    {"contactType":"personal mobile","telephone":"+60123456789"}]}</script>
    <script type="application/ld+json">{"@type":"Person","email":"sales@alpha.test",
    "telephone":"+60111122222"}</script>''')
    assert values(result, 'email') == {'sales@alpha.test', 'info@alpha.test'}
    assert values(result, 'phone') == {'+60311112222', '+60322223333'}
    assert all(x.locator for x in result.observations if x.field in {'phone','email'})


def test_imperfect_markup_keeps_title_and_safe_relative_link_without_external_io():
    result = parse(b'''<!DOCTYPE html SYSTEM "https://evil.test/dtd"><title>Alpha &bogus;</title>
    <base href="https://evil.test/"><link rel="stylesheet" href="https://evil.test/main.css">
    <script src="https://evil.test/main.js">sales@evil.test</script>
    <iframe src="https://evil.test/fr"><meta property="og:site_name" content="Evil"></iframe>
    <form><a href="mailto:sales@alpha.test">Hidden</a></form>
    <template><meta property="og:site_name" content="Template"></template>
    <a href="../contact">Contact</a><a href="https://evil.test/contact">Other</a>
    <p>We sell concrete products<div>Unclosed''')
    assert result.page.title == 'Alpha &bogus;'
    assert result.page.links == ['https://alpha.test/contact']
    assert 'Unclosed' in result.page.text
    assert values(result, 'company_name') == set() and values(result, 'email') == set()


def test_non_utf8_is_explicit_never_replaced_or_guessed():
    body = '<title>Café matériaux</title>'.encode('cp1252')
    assert parse(body, encoding='windows-1252').page.title == 'Café matériaux'
    failed = parse(body)
    assert failed.status == 'rejected' and failed.issues == ('decode_failed',)
    assert failed.field_status('company_name') == 'not_evaluated'
    assert parse('<title>北星</title>'.encode('utf-16')).page.title == '北星'
    assert parse(b'<p>example', encoding='unicode_escape').issues == ('encoding_not_supported',)


def test_jsonld_errors_are_local_bounded_and_conflicts_not_silently_resolved():
    body = b'''<meta name="description" content="Description">
    <script type="application/ld+json">{"@type":"Organization",oops}</script>
    <script type="application/ld+json">{"@type":"Organization","name":"A","name":"B"}</script>
    <script type="application/ld+json">{"@type":"Organization","name":"A"}</script>
    <script type="application/ld+json">{"@type":"Organization","name":"B"}</script>
    <script type="application/ld+json">{"@type":"Organization","name":"B"}</script>'''
    result = parse(body)
    assert result.status == 'partial' and 'jsonld_invalid' in result.issues
    assert result.field_status('company_name') == 'multiple_values'
    assert values(result, 'company_name') == {'A','B'}
    assert len([o for o in result.observations if o.field == 'company_name']) == 3
    assert result.field_status('address') == 'unknown'
    assert result.field_status('description') == 'observed'


@pytest.mark.parametrize(('body', 'status', 'issue'), [
    (b'', 'empty', 'empty_html'),
    (b'x' * (1048576 + 1), 'rejected', 'html_too_large'),
    (b'<script type="application/ld+json">{"@type":"Organization"', 'partial', 'jsonld_incomplete'),
    (b'<script type="application/ld+json">' + b'['*1200 + b'0' + b']'*1200 + b'</script>',
     'partial', 'jsonld_limit'),
], ids=['empty', 'oversized', 'unclosed-script', 'deep-json'])
def test_incomplete_empty_and_resource_limits(body, status, issue):
    result = parse(body)
    assert result.status == status and issue in result.issues
    assert not result.observations


def test_overlong_contact_line_is_skipped_instead_of_truncated_into_a_match():
    result = parse(b'<p>' + b'x' * 4000 + b' info@alpha.test</p><p>sales@alpha.test</p>')
    assert result.status == 'partial' and 'contact_text_limit' in result.issues
    assert values(result, 'email') == {'sales@alpha.test'}
