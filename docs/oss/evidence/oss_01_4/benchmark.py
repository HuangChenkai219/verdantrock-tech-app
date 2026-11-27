"""Run from the repository root. Synthetic bytes delivered to both parsers."""

from contextlib import ExitStack
import json
from pathlib import Path
import socket
import sqlite3
from statistics import median
from time import perf_counter
import tracemalloc
from unittest.mock import patch

from verdantrock_leads.enrichment.contacts import extract_contacts
from verdantrock_leads.enrichment.extractor import parse_page
from verdantrock_leads.enrichment.offline_html import parse_offline_html


URL = 'https://alpha.test/about/index.html'
HOST = 'alpha.test'
COUNTRY = 'MY'


def pairs(**fields):
    return set(fields.items())


CASES = [
    ('flat', b'''<title>Alpha</title><script type="application/ld+json">{"@type":"Organization",
     "name":"Alpha Cement","legalName":"Alpha Sdn Bhd","address":{"streetAddress":"Lot 5"},
     "email":"sales@alpha.test"}</script>''', None,
     pairs(page_title='Alpha', company_name='Alpha Cement', legal_name='Alpha Sdn Bhd',
           address='Lot 5', email='sales@alpha.test')),
    ('nested_multi', '''<script type="application/ld+json">{"@graph":[{"@type":"WebPage",
     "mainEntity":{"@type":["Thing","https://schema.org/Corporation"],"name":"北星建材","url":"../home"}}]}</script>
     <script type="application/ld+json">{"@type":"LocalBusiness","name":"Alpha Outlet"}</script>'''.encode(), None,
     pairs(company_name='北星建材', website='https://alpha.test/home') | pairs(company_name='Alpha Outlet')),
    ('meta', b'''<title>Alpha site</title><meta name="description" content="Materials supplier">
     <meta property="og:site_name" content="Alpha"><meta property="og:url" content="/home">''', None,
     pairs(page_title='Alpha site', description='Materials supplier', company_name='Alpha', website='https://alpha.test/home')),
    ('malformed_graph', b'''<title>Alpha</title><p>  <p>Unclosed
     <script type="application/ld+json">{broken}</script>
     <script type="application/ld+json">{"@type":"Organization","name":"Alpha"}</script>''', None,
     pairs(page_title='Alpha', company_name='Alpha')),
    ('declared_windows_1252', '<title>Café matériaux</title>'.encode('cp1252'), 'windows-1252',
     pairs(page_title='Café matériaux')),
    ('invalid_undeclared_encoding', b'<title>Caf\xe9</title>', None, set()),
    ('duplicates', b'''<script type="application/ld+json">{"@type":"Organization","name":"A","name":"B"}</script>
     <script type="application/ld+json">[{"@type":"Organization","name":"A"},
     {"@type":"Organization","name":"C"},{"@type":"Organization","name":"C"}]</script>''', None,
     pairs(company_name='A') | pairs(company_name='C')),
    ('contacts_and_externals', b'''<!DOCTYPE html SYSTEM "https://remote.invalid/entity">
     <iframe src="https://remote.invalid/"><a href="mailto:admin@alpha.test">Hidden</a></iframe>
     <script src="https://remote.invalid/js">ignore</script><p>sales@alpha.test, user@alpha.test</p>
     <script type="application/ld+json">{"@type":"Organization","contactPoint":[
     {"contactType":"sales","telephone":"+60322223333"},
     {"contactType":"personal","telephone":"+60111122222"}]}</script>''', None,
     pairs(email='sales@alpha.test', phone='+60322223333')),
    ('incomplete_script', b'<script type="application/ld+json">{"@type":"Organization"', None, set()),
    ('empty', b'', None, set()),
    ('oversized', b'<title>Beyond cap</title>' + b' ' * 1048576, None, set()),
]


def legacy(body, _encoding):
    page = parse_page(URL, body.decode('utf-8', errors='replace'))
    values = pairs(page_title=page.title) if page.title else set()
    for org in page.organizations:
        for key, field in [('name', 'company_name'), ('legalName', 'legal_name'),
                           ('url', 'website'), ('description', 'description')]:
            if isinstance(org.get(key), str):
                values.add((field, org[key]))
        address = org.get('address')
        if isinstance(address, dict) and isinstance(address.get('streetAddress'), str):
            values.add(('address', address['streetAddress']))
    contacts = extract_contacts(page, HOST, COUNTRY)
    values.update((key, v) for key in ('email', 'phone') for v in contacts[key])
    return values, 0, 'no_parse_status', ()


def candidate(body, encoding):
    result = parse_offline_html(URL, body, country=COUNTRY, encoding=encoding)
    evidence = sum(bool(x.source_url and x.locator and x.content_sha256 and x.proposal_notes())
                   for x in result.observations)
    return {(x.field, x.value) for x in result.observations}, evidence, result.status, result.issues


def assess(fn):
    outputs = []
    for case, body, encoding, expected in CASES:
        actual, evidence, status, issues = fn(body, encoding)
        outputs.append(dict(case=case, bytes=len(body), expected=sorted(expected), actual=sorted(actual),
                            correct=len(actual & expected), missing=sorted(expected - actual),
                            unexpected=sorted(actual - expected), full_evidence_observations=evidence,
                            parser_status=status, issues=issues))

    def measure(corpus):
        per_round = []
        for _ in range(5):
            start = perf_counter()
            for _ in range(15):
                for _, body, encoding, _ in corpus:
                    fn(body, encoding)
            per_round.append((perf_counter() - start) * 1000)
        tracemalloc.start()
        for _, body, encoding, _ in corpus:
            fn(body, encoding)
        _, peak = tracemalloc.get_traced_memory()
        tracemalloc.stop()
        return dict(samples=len(corpus), repeats_per_round=15, elapsed_ms=per_round,
                    median_ms=median(per_round), python_tracemalloc_peak_bytes=peak)

    return dict(correct=sum(o['correct'] for o in outputs),
                missing=sum(len(o['missing']) for o in outputs),
                unexpected=sum(len(o['unexpected']) for o in outputs),
                full_evidence_observations=sum(o['full_evidence_observations'] for o in outputs),
                rejected=sum(o['parser_status'] == 'rejected' for o in outputs),
                partial=sum(o['parser_status'] == 'partial' for o in outputs),
                outputs=outputs, all_inputs=measure(CASES), within_cap=measure(CASES[:-1]))


def main():
    attempts = []

    def deny(*args, **kwargs):
        attempts.append('unexpected_external_io')
        raise AssertionError(attempts[-1])

    with ExitStack() as guards:
        for obj, name in [(socket, 'socket'), (socket, 'getaddrinfo'), (socket, 'create_connection'),
                          (sqlite3, 'connect')]:
            guards.enter_context(patch.object(obj, name, deny))
        results = {name: assess(fn) for name, fn in [('legacy', legacy), ('offline_candidate', candidate)]}
    payload = dict(dataset='synthetic; no website access', samples=len(CASES),
                   byte_range=[min(len(x[1]) for x in CASES), max(len(x[1]) for x in CASES)],
                   network_or_database_attempts=len(attempts), results=results)
    (Path(__file__).resolve().parent / 'comparison.json').write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


if __name__ == '__main__':
    main()
