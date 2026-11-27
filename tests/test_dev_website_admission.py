"""The real pilot requires its own exact scope and never enables default HTTP."""

import pytest
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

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
