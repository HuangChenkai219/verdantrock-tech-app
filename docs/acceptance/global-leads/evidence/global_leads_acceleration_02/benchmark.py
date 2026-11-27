"""Compare the pre-task service and current service through the same offline pipeline."""

import json
from pathlib import Path
import platform
from statistics import median
import subprocess
import sys
from time import perf_counter_ns
import tracemalloc
from types import ModuleType

from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import Session

from verdantrock_leads.enrichment.config import EnrichmentConfig
from verdantrock_leads.enrichment.models import FieldEvidence
from verdantrock_leads.enrichment.service import EnrichmentService
from verdantrock_leads.models import Base, BusinessLocation, Company, CompanyVerification, SourceRecord


BASELINE = 'da99f8f4b417526aad25c5ca9f50497db986fe94'
SERVICE_PATH = 'src/verdantrock_leads/enrichment/service.py'
ROOT = Path(__file__).resolve().parents[5]
HTML = '<title>Alpha Concrete Sdn Bhd</title>'
FLAT = '''<script type="application/ld+json">{"@type":"Organization",
    "name":"Alpha Concrete Sdn Bhd","address":{"addressCountry":"MY"}}</script>
    <a href="mailto:sales@alpha.test">Sales</a>'''
NESTED = '''<script type="application/ld+json">{"mainEntity":{"@graph":[
    {"@type":"Corporation","legalName":"ALPHA Concrete Sdn Bhd",
     "address":{"addressCountry":"MY"},"description":"Café","email":"sales@alpha.test"},
    {"@type":"Corporation","name":"alpha concrete sdn bhd","address":{"addressCountry":"US"}},
    {"@type":"LocalBusiness","name":"Alpha Concrete LLC","address":{"addressCountry":"MY"}}
    ]}}</script>'''
CONTACT = '<p>We are a concrete manufacturer.</p><a href="mailto:sales@alpha.test">Sales</a>'


def fixtures():
    return {
        'flat_utf8': ('text/html; charset=utf-8', (HTML + FLAT).encode()),
        'nested_mixed_cp1252': ('text/html; charset=windows-1252', (HTML + NESTED).encode('cp1252')),
        'unsupported_encoding': ('text/html; charset=unsupported', (HTML + FLAT).encode()),
        'partial_jsonld': ('text/html', (HTML + FLAT + '<script type="application/ld+json">{bad}</script>').encode()),
        'two_pages_64k_markup': ('text/html', (HTML + '<a href="/contact">Contact</a><!--' + 'fixture ' * 8000 + '-->' + FLAT).encode()),
    }


def baseline_service():
    source = subprocess.check_output(['git', 'show', f'{BASELINE}:{SERVICE_PATH}'], cwd=ROOT)
    module = ModuleType('verdantrock_leads.enrichment._baseline_service')
    exec(compile(source, SERVICE_PATH, 'exec'), module.__dict__)
    return module.EnrichmentService


def make_runner(session, company_id, website_id, service_class, sample):
    mime, body = sample

    def wire(url):
        if url == 'https://alpha.test/robots.txt':
            return 200, 'text/plain', b'User-agent: *\nDisallow:'
        if url == 'https://alpha.test/':
            return 200, mime, body
        if url == 'https://alpha.test/contact':
            return 200, 'text/html', CONTACT.encode()
        raise AssertionError('Unexpected fixture request')

    service = service_class(session, EnrichmentConfig(min_interval_seconds=0))

    def run(*, quality=False):
        with session.begin_nested() as transaction:
            metrics = service.run(company_id, website_id=website_id, wire=wire)
            if quality:
                fields = session.scalars(select(FieldEvidence)).all()
                result = {
                    'status': metrics['status'], 'fixture_requests': metrics['requests'], 'pages': metrics['pages'],
                    'parser_statuses': [entry['status'] for entry in metrics.get('html_parsing', [])],
                    'evidence': [{'field': field.field_name, 'value': field.field_value,
                                  'review_status': field.verification_status,
                                  'structured_provenance': field.notes.startswith('{')}
                                 for field in fields if field.field_name in {'company_name', 'email', 'address'}],
                    'human_identity_rows': session.scalar(select(func.count()).select_from(CompanyVerification)),
                }
            transaction.rollback()
        return result if quality else None

    return run


def main():
    engine = create_engine('sqlite://')
    Base.metadata.create_all(engine)
    samples = fixtures()
    baseline = baseline_service()
    repetitions, rounds = 3, 5
    output = {'python': platform.python_version(), 'platform': platform.system(), 'baseline_commit': BASELINE,
              'fixture_count': len(samples), 'html_bytes': {key: len(sample[1]) for key, sample in samples.items()},
              'repetitions': repetitions, 'rounds': rounds, 'results': {}}
    with Session(engine) as session:
        company = Company(company_name='Alpha Concrete Sdn Bhd', normalized_name='alpha concrete', country_code='MY')
        session.add(company)
        session.flush()
        location = BusinessLocation(company_id=company.internal_id, latitude=3.1, longitude=101.7)
        session.add(location)
        session.flush()
        session.add(SourceRecord(company_id=company.internal_id, location_id=location.id, source_provider='overture',
                                 source_record_id='fixture', source_version='fixture',
                                 source_license='CDLA-Permissive-2.0', dedupe_reason='fixture'))
        service = EnrichmentService(session)
        website = service.add_website(company.internal_id, 'https://alpha.test/', 'manual', 'fixture', 'Synthetic', confirmed=True)
        service.permit(website.id, 'fixture', 'Synthetic permission', 'https://alpha.test/terms')
        company_id, website_id = company.internal_id, website.id
        session.commit()
        runners = {
            label: {name: make_runner(session, company_id, website_id, impl, sample) for name, sample in samples.items()}
            for label, impl in {'before': baseline, 'after': EnrichmentService}.items()
        }
        for label, options in runners.items():
            output['results'][label] = {'round_ms': [], 'quality': {name: run(quality=True) for name, run in options.items()}}
        for epoch in range(rounds):
            for label in (('before', 'after') if epoch % 2 == 0 else ('after', 'before')):
                start = perf_counter_ns()
                for _ in range(repetitions):
                    for run in runners[label].values():
                        run()
                output['results'][label]['round_ms'].append(round((perf_counter_ns() - start) / 1e6, 3))
        for label, options in runners.items():
            tracemalloc.start()
            for run in options.values():
                run()
            _, peak = tracemalloc.get_traced_memory()
            tracemalloc.stop()
            output['results'][label].update(
                median_ms=median(output['results'][label]['round_ms']), python_peak_bytes=peak)
    engine.dispose()
    with Path(sys.argv[1]).open('w', encoding='utf-8') as stream:
        json.dump(output, stream, ensure_ascii=False, indent=2)
        stream.write('\n')


if __name__ == '__main__':
    main()
