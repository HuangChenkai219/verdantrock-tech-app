"""Closed, one-time DEV_LOCAL transport for the owner-approved corporate website."""

from datetime import datetime, timezone
from hashlib import sha256
import json
import os
from pathlib import Path
from time import monotonic

from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import NullPool

from ..enrichment.config import EnrichmentConfig
from ..enrichment.http import SafeWebsiteClient, WebError
from ..enrichment.models import EnrichmentRun, WebsitePermission
from ..enrichment.service import EnrichmentService
from ..lead_collection.contracts import fingerprint
from .contracts import DEV_WEBSITE_PROVIDER, DevWebsiteAuthorization, TaskSpec, WorkerError


ORIGIN = 'https://verdantrocktech.com'
PUBLIC_PATHS = {'/', '/technology/ccra-dt'}
PILOT_NAME = 'gla04-verdantrock-website-pilot'


def exact_pilot_urls(paths):
    if not paths or paths[0] != '/' or len(set(paths)) != len(paths) or set(paths) - PUBLIC_PATHS:
        raise WorkerError('authorization_scope')
    return tuple(ORIGIN + path for path in ('/robots.txt', *paths))


def _operation(url):
    return 'website_get:' + sha256(url.encode()).hexdigest()


class DevWebsiteAdapter:
    def __init__(self, owner, directory, website_id, company_id, source_id, paths):
        from dev_local_owner import DevLocalOwner
        from d4_workspaces import base_path

        self.directory = Path(directory).resolve(strict=True)
        if (type(owner) is not DevLocalOwner or not owner.enrolled()
                or self.directory != base_path() / PILOT_NAME
                or any((self.directory / marker).exists() for marker in
                       ('owner-host.json', 'windows-dev-profile.json', 'desktop-connection.json'))):
            raise WorkerError('authorization_scope')
        self.owner, self.website_id, self.company_id, self.source_id = owner, website_id, company_id, source_id
        self.worker_path = self.directory / 'website-worker.sqlite3'
        self.leads_path = self.directory / 'website-evidence.sqlite3'
        if not self.leads_path.is_file() or self.leads_path.resolve() != self.leads_path or self.leads_path.stat().st_nlink != 1:
            raise WorkerError('protected_database')
        self.engine = create_engine('sqlite:///' + self.leads_path.as_posix(), poolclass=NullPool)
        self.urls = exact_pilot_urls(paths)
        self.operations = frozenset(_operation(url) for url in self.urls)
        self.config = EnrichmentConfig(max_pages=len(paths), max_requests=len(self.urls), min_interval_seconds=1,
                                       max_response_bytes=524288, auto_apply=False)
        self.permission_version = fingerprint(dict(mode='DEV_LOCAL one-time website pilot', urls=self.urls,
            source=source_id, target=self.leads_path.as_posix(), settings=self.config.model_dump(mode='json')))
        self.grant = None

    def bind_grant(self, grant):
        if self.grant is not None or type(grant) is not DevWebsiteAuthorization:
            raise WorkerError('authorization_scope')
        if (grant.license_version != self.permission_version or grant.maximum_requests != len(self.urls)
                or grant.maximum_requests_per_run != len(self.urls) or grant.maximum_requests_per_day != len(self.urls)
                or (grant.valid_until - grant.valid_from).total_seconds() > 1800):
            raise WorkerError('authorization_scope')
        self.grant = grant.model_copy(deep=True)

    def validate(self, spec, worker_path):
        if (worker_path != self.worker_path or self.worker_path.resolve() != self.worker_path
                or spec.provider != DEV_WEBSITE_PROVIDER or spec.website_permission_id != self.website_id
                or spec.limits.max_requests != len(self.urls)
                or spec.limits.max_bytes != self.config.max_response_bytes * len(self.urls)):
            raise WorkerError('authorization_scope')

    def _audit(self, entry):
        with (self.directory / 'requests.jsonl').open('a', encoding='utf-8', newline='') as stream:
            stream.write(json.dumps(entry, ensure_ascii=False) + '\n')
            stream.flush()
            os.fsync(stream.fileno())

    def _request(self, context, url):
        context.check()
        if url not in self.urls:
            raise WorkerError('source_rights')
        operation = _operation(url)
        with context.service.store.connect() as connection:
            prior = connection.execute('SELECT 1 FROM provider_usage WHERE run_id=? AND operation=?',
                                       (context.execution_id, operation)).fetchone()
        if prior:
            # Live bodies are not retained. A previous request is not resent on resume.
            raise WorkerError('unsafe_resume')
        ledger = context.service.ledger(context.execution_id, context.token)
        ticket = ledger.reserve(DEV_WEBSITE_PROVIDER, context.execution_id, operation, 'dev_local_website_get', 0,
                                context.service.request_limits(context.execution_id))
        event = {'execution_id': context.execution_id, 'usage_id': ticket, 'method': 'GET',
                 'source': DEV_WEBSITE_PROVIDER, 'host': 'verdantrocktech.com', 'url': url,
                 'requested_at': datetime.now(timezone.utc).isoformat()}
        self._audit(dict(event, ledger_status='reserved'))
        with context.service.store.queue_write('request') as authority:
            run = context.service._checked(authority, context.execution_id, context.token)
            if context.stop.is_set():
                raise WorkerError('interrupted')
            if run['cancel_requested'] or run['pause_requested']:
                raise WorkerError('cancelled' if run['cancel_requested'] else 'run_paused')
            self._audit(dict(event, ledger_status='send_intent'))
        started = monotonic()
        try:
            status, mime, body = SafeWebsiteClient._pinned_https(url, self.config)
        except Exception as error:
            code = str(error) if isinstance(error, WebError) else 'network_failed'
            self._audit(dict(event, ledger_status='reserved', response_status='unknown', error=code))
            raise WorkerError('unsafe_resume') from None
        outcome = 'ok' if 200 <= status < 300 or (url == self.urls[0] and status == 404) else 'http_error'
        self._audit(dict(event, ledger_status='response_observed', http_status=status, content_type=mime,
                         response_bytes=len(body), response_sha256=sha256(body).hexdigest(),
                         elapsed_ms=round((monotonic() - started) * 1000, 3), tls_verified=True))
        ledger.finish(ticket, outcome)
        context.service.acknowledge_request(context.execution_id, context.token, ticket, {}, 0, settled_status=outcome)
        self._audit(dict(event, ledger_status=outcome, acknowledged=True))
        context.check()
        return status, mime, body

    def execute(self, context):
        from .runtime import ResultEnvelope

        spec = TaskSpec.model_validate(context.run['spec'])
        self.validate(spec, context.service.path)
        if self.worker_path.stat().st_nlink != 1 or self.leads_path.stat().st_nlink != 1:
            raise WorkerError('protected_database')
        context.lock_version(self.permission_version)
        with Session(self.engine) as session:
            site = session.get(WebsitePermission, self.website_id)
            if (site is None or site.company_id != self.company_id or site.website_url != self.urls[1]
                    or site.rights_basis != self.source_id or site.access_status != 'permitted'
                    or site.storage_status != 'permitted' or site.identity_status != 'human_confirmed'):
                raise WorkerError('source_rights')
            stored = session.get(EnrichmentRun, context.execution_id)
            if stored:
                report = json.loads(stored.metrics_json)
                if stored.company_id != self.company_id or report.get('worker_source_binding') != self.permission_version:
                    raise WorkerError('unsafe_resume')
            else:
                service = EnrichmentService(session, self.config, owner_website_source=self.source_id)
                report = service.run(self.company_id, website_id=self.website_id, execution_id=context.execution_id,
                                     approved_pages=self.urls[2:], wire=lambda url: self._request(context, url))
                if report['field_count'] > spec.limits.max_records:
                    raise WorkerError('resource_limit')
                report['worker_source_binding'] = self.permission_version
                session.get(EnrichmentRun, context.execution_id).metrics_json = json.dumps(report)
                with context.service.store.queue_write('finish') as authority:
                    context.service._checked(authority, context.execution_id, context.token)
                    if context.stop.is_set():
                        raise WorkerError('interrupted')
                    session.commit()
        count = report['field_count']
        context.service.commit_step(context.execution_id, context.token, 'website-enrichment-result',
                                    {'step': 1, 'observed_count': count}, count)
        if report['status'] != 'extracted_pending_review':
            return ResultEnvelope('failed', count, synthetic=False, error_code='provider_error')
        return ResultEnvelope('partial' if report.get('page_errors') else 'completed', count, synthetic=False)


class DevWebsiteRegistry:
    def __init__(self, adapter):
        if type(adapter) is not DevWebsiteAdapter:
            raise WorkerError('real_network_disabled')
        self.adapter = adapter

    def validate(self, spec, worker_path):
        self.adapter.validate(spec, worker_path)

    def verify_grant(self, grant):
        if type(grant) is not DevWebsiteAuthorization or grant != self.adapter.grant:
            raise WorkerError('authorization_scope')
        with self.adapter.owner.service.connect() as connection:
            owner = self.adapter.owner._current(connection)
        if owner is None or owner['id'] != grant.actor:
            raise WorkerError('authorization_revoked')
