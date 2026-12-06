"""The real pilot requires its own exact scope and never enables default HTTP."""

import pytest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4

from verdantrock_leads.enrichment.http import SafeWebsiteClient, WebError
from verdantrock_leads.enrichment.config import EnrichmentConfig
from verdantrock_leads.worker.contracts import DEV_WEBSITE_PROVIDER, DevWebsiteAuthorization, StandingAuthorization, TaskSpec, WorkerError
from verdantrock_leads.worker.service import WorkerService


def test_real_pilot_scope_rejects_subdomain_unlisted_path_and_legacy_network():
    from verdantrock_leads.worker.dev_website import exact_pilot_urls

    assert exact_pilot_urls(['/','/technology/ccra-dt']) == (
        'https://verdantrocktech.com/robots.txt','https://verdantrocktech.com/',
        'https://verdantrocktech.com/technology/ccra-dt')
    for paths in (['//www.verdantrocktech.com/'], ['/%2e%2e/login'], ['/admin'], ['/?x=1'], ['/','/']):
        with pytest.raises(WorkerError, match='authorization_scope'):
            exact_pilot_urls(paths)
    with pytest.raises(WebError,match='worker_execution_required'):
        SafeWebsiteClient(EnrichmentConfig())


def test_default_worker_cannot_use_live_pilot_grant(tmp_path):
    worker = WorkerService.create(tmp_path / 'worker.sqlite3')
    now = datetime.now(timezone.utc)
    spec = TaskSpec.model_validate(dict(provider=DEV_WEBSITE_PROVIDER, handler='provider',
        website_permission_id='00000000-0000-4000-8000-000000000001',
        scope=dict(country_code='ZZ', region='dev_local', industries=['public_website'],
                   purposes=['contact_evidence'], providers=[DEV_WEBSITE_PROVIDER]),
        schedule=dict(timezone='UTC', local_time='00:00:00', anchor_date=now.date()),
        limits=dict(max_requests=2)))
    with pytest.raises(WorkerError, match='real_network_disabled'):
        worker.create_plan(spec, enabled=True)
    grant = DevWebsiteAuthorization(authority_id=worker.authority_id, scope_hash='0'*64,
        valid_from=now, valid_until=now+timedelta(minutes=5), minimum_interval_seconds=1,
        maximum_requests=2, maximum_requests_per_run=2, maximum_requests_per_day=2,
        license_version='website-pilot', actor='fixture', reference='test rejection only')
    with pytest.raises(WorkerError, match='real_network_disabled'):
        worker.install_authorization(grant)
    from pydantic import ValidationError
    with pytest.raises(ValidationError):
        StandingAuthorization.model_validate(grant.model_dump(mode='json'))


def test_unlisted_url_refused_before_accessing_ledger():
    from verdantrock_leads.worker.dev_website import DevWebsiteAdapter, exact_pilot_urls

    adapter = SimpleNamespace(urls=exact_pilot_urls(['/']))
    context = SimpleNamespace(check=lambda: None)
    for url in ('https://verdantrocktech.com/admin', 'https://www.verdantrocktech.com/', 'http://verdantrocktech.com/'):
        with pytest.raises(WorkerError, match='source_rights'):
            DevWebsiteAdapter._request(adapter, context, url)


def test_native_sample_reopens_only_non_content_field_evidence(tmp_path, monkeypatch):
    from sqlalchemy import create_engine, select
    from sqlalchemy.orm import Session

    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[1] / 'scripts'))
    import d4_workspaces
    import dev_local_website_pilot as pilot
    from dev_local_owner import DevLocalOwner
    from verdantrock_leads.enrichment.models import EnrichmentRun
    from verdantrock_leads.lead_collection.contracts import fingerprint
    from verdantrock_leads.management.service import ManagementService

    monkeypatch.setattr(d4_workspaces, 'base_path', lambda: tmp_path)
    monkeypatch.setattr(pilot, 'base_path', lambda: tmp_path)
    employee = str(uuid4())
    owner = object.__new__(DevLocalOwner)
    owner.service = ManagementService.create(tmp_path / 'management.sqlite3', isolated_root=tmp_path)
    owner._current = lambda _connection: {'id': employee}
    approval = str(uuid4())
    with owner.service.connect(True) as connection:
        owner.service._insert(connection, pilot.NATIVE_APPROVAL_KIND, employee, {
            'source': fingerprint(pilot.NATIVE_RIGHTS), 'paths': list(pilot.PATHS),
            'fields': sorted(pilot.TECHNICAL_FIELDS), 'target': pilot.NATIVE_PILOT_NAME,
            'valid_until': (datetime.now(timezone.utc) + timedelta(minutes=5)).isoformat(),
        }, approval)

    urls = []
    html = b'''<html><head><meta property="og:site_name" content="VerdantRock Technology">
        <meta name="description" content="Manufacturing service claim from the company's own website">
        <script type="application/ld+json">{"@type":"Organization","name":"VerdantRock Technology"}</script>
        <script type="application/ld+json">{"@type":"Product","name":"Technical Sample Product"}</script>
        </head><body>Manufacturing test data. Email: private@example.com.</body></html>'''

    def receive(url, _config):
        urls.append(url)
        return (200, 'text/plain', b'User-agent: *\nAllow: /') if url.endswith('/robots.txt') else (200, 'text/html', html)

    monkeypatch.setattr(SafeWebsiteClient, '_pinned_https', staticmethod(receive))
    directory = tmp_path / pilot.NATIVE_PILOT_NAME
    pilot.prepare(directory, owner, employee, native_reference=approval)
    executed = pilot.execute(directory, owner, employee)
    reopened = pilot.execute(directory, owner, employee, read_only=True)
    assert reopened == executed
    assert reopened['state'] == 'completed'
    assert reopened['requests'] == 3 and reopened['zero_cost']
    assert reopened['request_states'] == ['ok'] * 3
    assert set(reopened['fields']) >= {'website', 'company_name', 'products', 'description'}
    assert reopened['content_rows'] == reopened['company_facts'] == reopened['manual_review_rows'] == 0
    assert urls == [pilot.ORIGIN + path for path in ('/robots.txt', *pilot.PATHS)]
    with Session(create_engine('sqlite:///' + (directory / 'website-evidence.sqlite3').as_posix())) as session:
        metrics = session.scalar(select(EnrichmentRun.metrics_json))
        assert 'Technical Sample Product' not in metrics and 'private@example.com' not in metrics
        assert 'Manufacturing service claim' not in metrics
        assert 'value_sha256' in metrics and 'content_sha256' in metrics
    log = (directory / 'requests.jsonl').read_text(encoding='utf-8')
    assert log.count('source_response_fingerprint.v1') == 3
    assert 'Technical Sample Product' not in log and 'private@example.com' not in log
    retest = tmp_path / pilot.NATIVE_RETEST_NAME
    with pytest.raises(WorkerError, match='authorization_scope'):
        pilot.prepare(retest, owner, employee, native_reference=approval)
    assert not retest.exists()
