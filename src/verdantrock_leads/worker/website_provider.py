"""Approved offline website transport for the existing Worker and enrichment service."""

from hashlib import sha256
import json
from pathlib import Path
from types import MappingProxyType
from urllib.parse import urlsplit

from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import NullPool

from ..enrichment.config import EnrichmentConfig
from ..enrichment.http import WebError, validate_url
from ..enrichment.models import EnrichmentRun, WebsitePermission
from ..enrichment.service import EnrichmentService
from ..lead_collection.contracts import fingerprint
from ..multi_source.types import ProviderError
from .contracts import TaskSpec, WEBSITE_FIXTURE_PROVIDER, WorkerError
from .store import protect


def _fixture_database(value, filename):
    path = Path(value).absolute()
    resolved = path.resolve()
    protect(resolved)
    workspace_markers = ('owner-host.json', 'windows-dev-profile.json', 'desktop-connection.json')
    if (path != resolved or resolved.name != filename or not resolved.is_file()
            or resolved.stat().st_nlink != 1
            or any((parent / marker).exists() for parent in resolved.parents for marker in workspace_markers)):
        raise WorkerError('protected_database')
    return resolved


def _operation(url):
    return 'website_get:' + sha256(url.encode()).hexdigest()


class WebsiteEnrichmentProvider:
    def __init__(self, database, website_id, responses, *, config=None):
        self.database = _fixture_database(database, 'website-enrichment-fixture.sqlite3')
        self.engine = create_engine('sqlite:///' + self.database.as_posix(), poolclass=NullPool)
        self.website_id = website_id
        self.config = (config or EnrichmentConfig()).model_copy(update={'auto_apply': False})
        with Session(self.engine) as session:
            self.company_id, self.country, self.origin, self.rights_hash = self._site(session)
        if not isinstance(responses, dict) or not 1 <= len(responses) <= 7:
            raise WorkerError('invalid_input')
        manifest = {}
        for url, response in responses.items():
            try:
                if validate_url(url) != url or urlsplit(url).hostname != self.origin:
                    raise WorkerError('source_rights')
            except WebError:
                raise WorkerError('source_rights') from None
            if response == 'network_timeout':
                manifest[_operation(url)] = 'network_timeout'
                continue
            if type(response) is not tuple or len(response) != 3:
                raise WorkerError('invalid_input')
            status, mime, body = response
            if (type(status) is not int or not 100 <= status <= 599 or not isinstance(mime, str)
                    or len(mime) > 200 or type(body) is not bytes or len(body) > 2097152):
                raise WorkerError('invalid_input')
            manifest[_operation(url)] = [status, mime, sha256(body).hexdigest()]
        self._responses = MappingProxyType(dict(responses))
        self.operations = frozenset(manifest)
        self.permission_version = fingerprint(dict(
            mode='offline_website_fixture_v1', database=self.database.as_posix(), website=website_id,
            company=self.company_id, rights=self.rights_hash, config=self.config.model_dump(mode='json'), fixtures=manifest))

    def _site(self, session):
        site = session.get(WebsitePermission, self.website_id)
        if (not site or site.access_status != 'permitted' or site.storage_status != 'permitted'
                or site.identity_status == 'rejected' or not site.actor or not site.rights_basis):
            raise WorkerError('source_rights')
        try:
            host = urlsplit(validate_url(site.website_url)).hostname
            company = EnrichmentService(session).company(site.company_id)
        except ValueError:
            raise WorkerError('source_rights') from None
        if not host.endswith('.test'):
            raise WorkerError('source_rights')
        return company.internal_id, company.country_code, host, fingerprint(dict(
            url=site.website_url, actor=site.actor, rights_basis=site.rights_basis, terms=site.terms_url,
            access=site.access_status, retention=site.storage_status))

    def validate_worker(self, worker_path):
        path = _fixture_database(worker_path, 'website-worker-fixture.sqlite3')
        if path.parent != self.database.parent:
            raise WorkerError('protected_database')

    def validate(self, spec, worker_path):
        # WorkerService supplies its already resolved authority path on every quota/lease check.
        if worker_path != self.database.with_name('website-worker-fixture.sqlite3'):
            raise WorkerError('protected_database')
        if (spec.provider != WEBSITE_FIXTURE_PROVIDER or spec.website_permission_id != self.website_id
                or spec.scope.country_code != self.country):
            raise WorkerError('authorization_scope')

    def send_fixture(self, url):
        return self._responses[url]

    def execute(self, context):
        from .runtime import ResultEnvelope

        spec = TaskSpec.model_validate(context.run['spec'])
        self.validate(spec, context.service.path)
        self.validate_worker(context.service.path)
        _fixture_database(self.database, 'website-enrichment-fixture.sqlite3')
        context.lock_version(self.permission_version)
        config = self.config.model_copy(update={'max_response_bytes': min(self.config.max_response_bytes, spec.limits.max_bytes)})
        with Session(self.engine) as session:
            if self._site(session) != (self.company_id, self.country, self.origin, self.rights_hash):
                raise WorkerError('source_rights')
            stored = session.get(EnrichmentRun, context.execution_id)
            if stored:
                report = json.loads(stored.metrics_json)
                if stored.company_id != self.company_id or report.get('worker_source_binding') != self.permission_version:
                    raise WorkerError('unsafe_resume')
            else:
                wire = _FixtureWire(self, context, spec.limits.max_bytes, config.max_response_bytes)
                report = EnrichmentService(session, config).run(
                    self.company_id, website_id=self.website_id, execution_id=context.execution_id, wire=wire)
                if report['field_count'] > spec.limits.max_records:
                    raise WorkerError('resource_limit')
                report['worker_source_binding'] = self.permission_version
                session.get(EnrichmentRun, context.execution_id).metrics_json = json.dumps(report)
                # The original Worker authority holds authorization and control stable during the isolated commit.
                with context.service.store.queue_write('finish') as authority:
                    context.service._checked(authority, context.execution_id, context.token)
                    if context.stop.is_set():
                        raise WorkerError('interrupted')
                    session.commit()
        count = report['field_count']
        context.service.commit_step(context.execution_id, context.token, 'website-enrichment-result',
                                    {'step': 1, 'observed_count': count}, count)
        if report['status'] == 'extracted_pending_review':
            return ResultEnvelope('partial' if report.get('page_errors') else 'completed', count)
        if report['status'] in {'identity_country_conflict', 'website_identity_needs_review'}:
            return ResultEnvelope('completed', 0)
        return ResultEnvelope('failed', count, error_code='provider_error')


class _FixtureWire:
    def __init__(self, provider, context, max_bytes, max_response_bytes):
        self.provider = provider
        self.context = context
        self.max_bytes = max_bytes
        self.max_response_bytes = max_response_bytes
        self.received_bytes = 0

    def __call__(self, url):
        context = self.context
        context.check()
        operation = _operation(url)
        if operation not in self.provider.operations:
            raise WorkerError('source_rights')
        response = self.provider._responses[url]
        size = 0 if response == 'network_timeout' else len(response[2])
        outcome = 'ok'
        if response == 'network_timeout':
            outcome = 'network_error'
        elif size > self.max_response_bytes or self.received_bytes + size > self.max_bytes:
            outcome = 'response_limit'
        elif not 200 <= response[0] < 300:
            outcome = 'http_error'
        with context.service.store.connect() as connection:
            previous = connection.execute('''SELECT u.status, s.step_key FROM provider_usage u
                LEFT JOIN worker_steps s ON s.run_id=u.run_id AND s.step_key='request:' || u.id
                WHERE u.run_id=? AND u.provider=? AND u.operation=?''',
                (context.execution_id, WEBSITE_FIXTURE_PROVIDER, operation)).fetchall()
        if previous:
            if len(previous) != 1 or previous[0]['status'] != outcome or not previous[0]['step_key']:
                raise WorkerError('unsafe_resume')
            # Exact fixture manifest is also bound to the Worker grant. Replay does not dispatch it again.
        else:
            ledger = context.service.ledger(context.execution_id, context.token)
            try:
                ticket = ledger.reserve(WEBSITE_FIXTURE_PROVIDER, context.execution_id, operation, 'offline_website_fixture',
                                        0, context.service.request_limits(context.execution_id))
            except ProviderError as error:
                code = {'run_quota': 'request_budget', 'daily_quota': 'request_budget', 'monthly_budget': 'cost_budget',
                        'rate_limit_busy': 'rate_limit_busy'}.get(error.code, 'provider_error')
                raise WorkerError(code) from None
            context.check()
            if self.provider.send_fixture(url) != response:
                raise WorkerError('unsafe_resume')
            ledger.finish(ticket, outcome)
            context.service.acknowledge_request(context.execution_id, context.token, ticket, {}, 0, settled_status=outcome)
        context.check()
        if outcome == 'network_error':
            raise WebError('network_timeout')
        if outcome == 'response_limit':
            raise WebError('response_too_large')
        self.received_bytes += size
        return response


class WebsiteEnrichmentRegistry:
    def __init__(self, adapter):
        if type(adapter) is not WebsiteEnrichmentProvider:
            raise WorkerError('real_network_disabled')
        self.adapter = adapter

    def validate(self, spec, worker_path):
        self.adapter.validate(spec, worker_path)
