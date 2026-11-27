"""Exercise the actual Worker with an isolated authority and preloaded website bytes."""

from datetime import datetime, timedelta, timezone
from hashlib import sha256
import json
from pathlib import Path

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from verdantrock_leads.enrichment.config import EnrichmentConfig
from verdantrock_leads.enrichment.models import CompanyFact, EnrichmentRun, FieldEvidence
from verdantrock_leads.enrichment.service import EnrichmentService
from verdantrock_leads.models import Base, BusinessLocation, Company, CompanyVerification, ReviewItem, SourceRecord
from verdantrock_leads.worker.contracts import StandingAuthorization, TaskSpec, WorkerError
from verdantrock_leads.worker.runtime import Worker
from verdantrock_leads.worker.service import WorkerService


HOME = 'https://alpha.test/'
ROBOTS = HOME + 'robots.txt'
CONTACT = HOME + 'contact'
PROVIDER = 'website_enrichment_fixture'
HTML = '''<meta property="og:site_name" content="Café Alpha">
<script type="application/ld+json">{"mainEntity":{"@graph":[
 {"@type":"Corporation","legalName":"ALPHA Concrete Sdn Bhd","address":{"addressCountry":"MY"}},
 {"@type":"Corporation","legalName":"alpha Concrete LLC","address":{"addressCountry":"MY"}}]}}</script>
<a href="/contact">Contact</a><a href="/contact">Contact again</a>
<a href="https://outside.test/contact">Other site</a>'''.encode('cp1252')


@pytest.fixture
def setup(tmp_path):
    from verdantrock_leads.worker.website_provider import WebsiteEnrichmentProvider, WebsiteEnrichmentRegistry

    engine = create_engine(f'sqlite:///{(tmp_path / "website-enrichment-fixture.sqlite3").as_posix()}')
    Base.metadata.create_all(engine)
    with Session(engine) as session, session.begin():
        company = Company(company_name='Alpha Concrete Sdn Bhd', normalized_name='alpha concrete', country_code='MY')
        session.add(company)
        session.flush()
        location = BusinessLocation(company_id=company.internal_id, latitude=3.1, longitude=101.7)
        session.add(location)
        session.flush()
        session.add(SourceRecord(company_id=company.internal_id, location_id=location.id, source_provider='overture',
                                 source_record_id='fixture', source_version='fixture',
                                 source_license='CDLA-Permissive-2.0', dedupe_reason='fixture'))
        enrichment = EnrichmentService(session)
        website = enrichment.add_website(company.internal_id, HOME, 'manual', 'reviewer', 'Synthetic', confirmed=True)
        enrichment.permit(website.id, 'reviewer', 'Synthetic access and retention', HOME + 'terms')
        company_id, website_id = company.internal_id, website.id

    def prepare(*, responses=None, requests=3, approved=True, site=None, max_bytes=1048576):
        fixtures = {ROBOTS: (200, 'text/plain', b'User-agent: *\nDisallow:'),
                    HOME: (200, 'text/html; charset=windows-1252', HTML),
                    CONTACT: (200, 'text/html', b'<a href="mailto:sales@alpha.test">Sales</a>')}
        if responses is not None:
            fixtures.update(responses)
        provider = WebsiteEnrichmentProvider(engine.url.database, website_id, fixtures, config=EnrichmentConfig(min_interval_seconds=0))
        store = WorkerService.create(tmp_path / 'website-worker-fixture.sqlite3',
                                     provider_registry=WebsiteEnrichmentRegistry(provider))
        current = datetime.now(timezone.utc)
        spec = TaskSpec.model_validate(dict(
            scope=dict(country_code='MY', region='Kuala Lumpur', industries=['ready_mix_concrete_manufacturer'],
                       purposes=['contact_evidence'], providers=[PROVIDER]),
            handler='provider', provider=PROVIDER, website_permission_id=site or website_id,
            schedule=dict(timezone='UTC', local_time='00:00:00', anchor_date=current.date()),
            limits=dict(max_requests=requests, max_records=20, max_bytes=max_bytes)))
        plan = store.create_plan(spec, enabled=True)
        grant = StandingAuthorization(authority_id=store.authority_id, scope_hash=plan['scope_hash'],
                                      valid_from=current-timedelta(minutes=1), valid_until=current+timedelta(hours=1),
                                      minimum_interval_seconds=1, maximum_runs=3, maximum_requests=10,
                                      maximum_requests_per_run=requests, maximum_requests_per_day=10,
                                      maximum_cost_microusd=0, license_version=provider.permission_version,
                                      actor='fixture', reference='Fixture source and execution grant')
        store.install_authorization(grant)
        store.bind_authorization(plan['plan_id'], grant.authorization_id)
        store.set_source_policy(PROVIDER, approved=approved, license_version=provider.permission_version)
        run = store.trigger(plan['plan_id'], 'website-run')
        return store, run['execution_id'], provider, fixtures

    yield prepare, engine, website_id, company_id
    engine.dispose()


def usage(store, identity):
    with store.store.connect() as connection:
        return [tuple(row) for row in connection.execute(
            'SELECT status,cost_microusd FROM provider_usage WHERE run_id=? ORDER BY id', (identity,))]


def test_actual_worker_reaches_parser_evidence_and_review(setup, monkeypatch):
    from verdantrock_leads.enrichment import service

    prepare, engine, _, company_id = setup
    store, identity, provider, _ = prepare()
    calls = []
    observed_meta = []
    original_send, original_parse = provider.send_fixture, service.parse_offline_html

    def send(url):
        calls.append(url)
        return original_send(url)

    def parse(*args, **kwargs):
        result = original_parse(*args, **kwargs)
        observed_meta.extend(item.value for item in result.observations if item.method == 'html_meta')
        return result

    monkeypatch.setattr(provider, 'send_fixture', send)
    monkeypatch.setattr(service, 'parse_offline_html', parse)
    assert Worker(store).run_once()
    assert store.run(identity)['status'] == 'completed'
    assert calls == [ROBOTS, HOME, CONTACT] and observed_meta == ['Café Alpha']
    assert usage(store, identity) == [('ok', 0)] * 3
    with Session(engine) as session:
        run = session.get(EnrichmentRun, identity)
        assert run and json.loads(run.metrics_json)['html_parsing'][0]['encoding'] == 'cp1252'
        names = session.scalars(select(FieldEvidence).where(FieldEvidence.field_name == 'company_name')).all()
        assert [row.field_value for row in names] == ['ALPHA Concrete Sdn Bhd']
        notes = json.loads(names[0].notes)
        assert names[0].source_url == HOME and names[0].verification_status == 'conflict'
        assert notes['content_sha256'] == sha256(HTML).hexdigest()
        assert notes['locator'].endswith('/mainEntity/@graph/0/legalName')
        assert notes['ruleset'] and notes['component_version']
        assert session.scalar(select(ReviewItem).where(ReviewItem.source_record_id == names[0].evidence_id))
        assert session.get(CompanyVerification, company_id) is None
        assert not session.scalars(select(CompanyFact)).all()
        assert session.get(Company, company_id).company_name == 'Alpha Concrete Sdn Bhd'


@pytest.mark.parametrize('control', ['pause', 'cancel', 'stop'])
def test_worker_control_settles_response_and_never_resends_it(setup, monkeypatch, control):
    prepare, engine, website_id, _ = setup
    store, identity, provider, fixtures = prepare()
    worker = Worker(store)
    original = provider.send_fixture

    def send(url):
        if control == 'pause':
            store.pause_run(identity)
        elif control == 'cancel':
            store.cancel(identity)
        else:
            worker.stop.set()
        return original(url)

    monkeypatch.setattr(provider, 'send_fixture', send)
    assert worker.run_once()
    expected = {'pause': 'paused', 'cancel': 'cancelled', 'stop': 'queued'}
    assert store.run(identity)['status'] == expected[control]
    assert usage(store, identity) == [('ok', 0)]
    with Session(engine) as session:
        assert session.get(EnrichmentRun, identity) is None
    if control == 'cancel':
        assert not Worker(store).run_once()
        return

    if control == 'pause':
        store.continue_run(identity)
    provider = type(provider)(engine.url.database, website_id, fixtures, config=EnrichmentConfig(min_interval_seconds=0))
    restarted = WorkerService(store.path, provider_registry=type(store.provider_registry)(provider))
    calls = []
    original = provider.send_fixture

    def track(url):
        calls.append(url)
        return original(url)

    monkeypatch.setattr(provider, 'send_fixture', track)
    assert Worker(restarted).run_once()
    assert restarted.run(identity)['status'] == 'completed'
    assert calls == [HOME, CONTACT] and usage(restarted, identity) == [('ok', 0)] * 3


@pytest.mark.parametrize(('response', 'reason', 'ledger_status'), [
    ((404, 'text/html', b''), 'page_not_available', 'http_error'),
    ('network_timeout', 'network_timeout', 'network_error'),
    ((200, 'text/html', b'a' * 1025), 'response_too_large', 'response_limit'),
    ((302, 'text/html', b''), 'redirect_blocked', 'http_error'),
    ((200, 'text/html; charset=unsupported', HTML), 'extracted_pending_review', 'ok'),
])
def test_worker_records_web_failure_or_legacy_fallback(setup, response, reason, ledger_status):
    prepare, engine, _, _ = setup
    store, identity, _, _ = prepare(responses={HOME: response}, max_bytes=1024)
    assert Worker(store).run_once()
    with Session(engine) as session:
        run = session.get(EnrichmentRun, identity)
        assert run.status == reason
        assert not session.scalars(select(FieldEvidence).where(FieldEvidence.field_name == 'company_name')).all()
        if ledger_status == 'ok':
            assert json.loads(run.metrics_json)['html_parsing'][0]['status'] == 'legacy_fallback'
    assert usage(store, identity)[:2] == [('ok', 0), (ledger_status, 0)]
    assert store.run(identity)['status'] == ('completed' if ledger_status == 'ok' else 'failed')
    assert not Worker(store).run_once()


@pytest.mark.parametrize(('approved', 'requests', 'expected_count'), [(False, 3, 0), (True, 1, 1)])
def test_worker_enforces_grant_and_request_budget(setup, approved, requests, expected_count):
    prepare, engine, _, _ = setup
    store, identity, _, _ = prepare(approved=approved, requests=requests)
    assert Worker(store).run_once() is approved
    assert store.run(identity)['status'] == 'blocked'
    assert len(usage(store, identity)) == expected_count
    with Session(engine) as session:
        assert session.get(EnrichmentRun, identity) is None


def test_fixture_cannot_configure_external_domain_or_another_website(setup):
    prepare, _, _, _ = setup
    with pytest.raises(WorkerError, match='source_rights'):
        prepare(responses={'https://outside.test/contact': (200, 'text/html', b'blocked')})
    with pytest.raises(WorkerError, match='authorization_scope'):
        prepare(site='00000000-0000-4000-8000-000000000000')


def test_robots_denial_never_reserves_page(setup):
    prepare, engine, _, _ = setup
    store, identity, _, _ = prepare(responses={ROBOTS: (200, 'text/plain', b'User-agent: *\nDisallow: /')})
    assert Worker(store).run_once()
    assert usage(store, identity) == [('ok', 0)]
    with Session(engine) as session:
        assert session.get(EnrichmentRun, identity).status == 'robots_denied'


def test_unlisted_same_origin_link_cannot_reserve_or_dispatch(setup):
    prepare, engine, _, _ = setup
    html = HTML + b'<a href="/about">Unlisted about page</a>'
    store, identity, _, _ = prepare(responses={HOME: (200, 'text/html; charset=cp1252', html)})
    assert Worker(store).run_once()
    assert store.run(identity)['error_code'] == 'source_rights'
    assert usage(store, identity) == [('ok', 0)] * 3  # The approved contact page sorts first.
    with Session(engine) as session:
        assert session.get(EnrichmentRun, identity) is None


def test_unknown_request_keeps_original_reservation_and_blocks_new_occurrence(setup, monkeypatch):
    prepare, engine, _, _ = setup
    store, identity, provider, _ = prepare()
    monkeypatch.setattr(provider, 'send_fixture', lambda url: (200, 'text/plain', b'different response'))
    assert Worker(store).run_once()
    assert store.run(identity)['status'] == 'needs_reconciliation'
    assert usage(store, identity) == [('reserved', 0)]
    another = store.trigger(store.run(identity)['plan_id'], 'new-key')
    assert not Worker(store).run_once()
    assert store.run(another['execution_id'])['error_code'] == 'unsafe_resume'
    assert usage(store, another['execution_id']) == []
    with Session(engine) as session:
        assert session.get(EnrichmentRun, identity) is None


def test_committed_evidence_is_reused_if_worker_stops_before_checkpoint(setup, monkeypatch):
    prepare, engine, _, _ = setup
    store, identity, provider, _ = prepare()
    original = store.commit_step
    def interrupted(*args):
        raise WorkerError('interrupted')

    monkeypatch.setattr(store, 'commit_step', interrupted)
    assert Worker(store).run_once()
    assert store.run(identity)['status'] == 'queued'
    with Session(engine) as session:
        evidence_ids = set(session.scalars(select(FieldEvidence.evidence_id)))
        assert session.get(EnrichmentRun, identity) is not None and evidence_ids
    monkeypatch.setattr(store, 'commit_step', original)
    monkeypatch.setattr(provider, 'send_fixture', lambda url: pytest.fail('committed run dispatched again'))
    assert Worker(store).run_once()
    assert store.run(identity)['status'] == 'completed'
    assert usage(store, identity) == [('ok', 0)] * 3
    with Session(engine) as session:
        assert set(session.scalars(select(FieldEvidence.evidence_id))) == evidence_ids


def test_workspace_marker_blocks_execution_before_ledger_or_evidence(setup):
    prepare, engine, _, _ = setup
    store, identity, _, _ = prepare()
    Path(engine.url.database).with_name('windows-dev-profile.json').write_text('{}', encoding='utf-8')
    assert Worker(store).run_once()
    assert store.run(identity)['error_code'] == 'protected_database'
    assert usage(store, identity) == []
    with Session(engine) as session:
        assert session.get(EnrichmentRun, identity) is None
