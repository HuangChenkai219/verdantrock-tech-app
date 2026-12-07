"""One attended Singapore website operation on the existing Worker authority."""

from datetime import datetime
import json

from ..enrichment.config import EnrichmentConfig
from ..enrichment.fusion_authority import WebsiteEvidenceAccess
from ..enrichment.http import SafeWebsiteClient, WebError
from ..enrichment.models import EnrichmentRun
from ..enrichment.service import EnrichmentService
from ..lead_collection.bridges import session_at
from ..lead_collection.contracts import fingerprint, stable_id
from ..multi_source.types import ProviderError
from ..response_diagnostics import ResponseFingerprint, ResponseRejection
from .contracts import SG_WEBSITE_PROVIDER, SgWebsiteAuthorization, TaskSpec, WorkerError, task_hash
from .observed_live import unfinished_execution
from .runtime import ResultEnvelope
from .service import stamp
from .website_provider import _operation


PREFIX = 'sg_website_once_'
MODE = 'sg_website_enrichment_v1'
PARSER_VERSION = 'website_enrichment.v2'


def website_execution_id(authority_id, operation_id):
    return stable_id(MODE, authority_id, operation_id, 'execution')


class SgWebsiteRegistry:
    def __init__(self, adapter):
        self.adapter = adapter

    def validate(self, spec, path):
        if type(self.adapter) is not SgWebsiteVisit or path != self.adapter.worker_path or spec != self.adapter.spec:
            raise WorkerError('authorization_scope')


class SgWebsiteVisit:
    requires_directed_execution = True

    def __init__(self, worker, access, approval):
        if type(access) is not WebsiteEvidenceAccess or worker.collection_only:
            raise WorkerError('real_network_disabled')
        self.access, self.approval = access, dict(approval)
        self.scope = self.access.verify_collection(self.approval, worker=worker)
        self.worker_path = worker.path
        self.urls = self.scope.request_urls
        self.operations = frozenset(_operation(url) for url in self.urls)
        self.config = EnrichmentConfig(max_pages=len(self.scope.pages), max_requests=len(self.urls))
        self.operation_id = approval['operation_id']
        self.execution = website_execution_id(worker.authority_id, self.operation_id)
        self.plan = stable_id(MODE, worker.authority_id, self.operation_id, 'plan')
        start = datetime.fromisoformat(approval['issued_at'])
        self.permission_version = fingerprint(dict(approval=approval, settings=self.config.model_dump(mode='json'),
                                                  parser=PARSER_VERSION))
        self.spec = TaskSpec.model_validate(dict(provider=SG_WEBSITE_PROVIDER, handler='provider',
            website_permission_id=approval['website_id'], timeout_seconds=120,
            scope=dict(country_code='SG', region='Singapore', industries=['public_website'],
                       purposes=['contact_evidence'], providers=[SG_WEBSITE_PROVIDER]),
            schedule=dict(timezone='UTC', anchor_date=start.date()),
            limits=dict(max_requests=len(self.urls), max_records=100,
                        max_bytes=len(self.urls) * self.config.max_response_bytes)))
        self.grant = SgWebsiteAuthorization(authorization_id=PREFIX + self.operation_id,
            authority_id=worker.authority_id, scope_hash=task_hash(self.spec), actor=approval['owner_id'],
            valid_from=start, valid_until=datetime.fromisoformat(approval['valid_until']),
            minimum_interval_seconds=int(self.config.min_interval_seconds), maximum_requests=len(self.urls),
            maximum_requests_per_run=len(self.urls), maximum_requests_per_day=len(self.urls),
            license_version=self.permission_version, reference='Attended Singapore official website evidence review')

    def verify_run(self, service, run, grant):
        if (run['id'] != self.execution or run['plan_id'] != self.plan or run['trigger_kind'] != 'manual'
                or run['occurrence_key'] != 'manual:' + self.operation_id or grant != self.grant):
            raise WorkerError('authorization_scope')
        self.access.verify_collection(self.approval, worker=service)

    def _request(self, context, url):
        service, identity, token = context.service, context.execution_id, context.token
        context.check()
        if url not in self.urls:
            raise WorkerError('source_rights')
        operation = _operation(url)
        with service.store.connect() as con:
            if con.execute('SELECT 1 FROM provider_usage WHERE run_id=? AND operation=?', (identity, operation)).fetchone():
                raise WorkerError('unsafe_resume')
        ledger = service.ledger(identity, token)
        limits = service.request_limits(identity).model_copy(update={'min_interval_seconds': self.config.min_interval_seconds})
        try:
            usage = ledger.reserve(SG_WEBSITE_PROVIDER, identity, operation, 'public_website_get', 0, limits)
        except ProviderError as error:
            code = 'rate_limit_busy' if error.code == 'rate_limit_busy' else 'request_budget'
            raise WorkerError(code) from None
        context.delay(ledger.wait_seconds(usage))
        with service.store.queue_write('request') as con:
            run = service._checked(con, identity, token)
            if context.stop.is_set() or run['cancel_requested'] or run['pause_requested']:
                raise WorkerError('unsafe_resume')
            con.execute('INSERT INTO worker_steps VALUES (?,?,?,0)',
                        (identity, f'website-send:{usage}', json.dumps({'usage_id': usage})))

        try:
            status, mime, body = SafeWebsiteClient._pinned_https(url, self.config)
        except Exception as error:
            code = 'response_limit' if isinstance(error, WebError) and str(error) == 'response_too_large' else 'response_read'
            rejection = ResponseRejection(stage='transport', code=code)
            with service.store.queue_write('request') as con:
                service._leased_run(con, identity, token)
                con.execute("UPDATE provider_usage SET status='UNKNOWN' WHERE run_id=? AND id=?", (identity, usage))
                con.execute('INSERT INTO worker_steps VALUES (?,?,?,0)',
                            (identity, f'website-rejection:{usage}', rejection.model_dump_json()))
            raise WorkerError('unsafe_resume') from None

        robots = url == self.urls[0]
        received = ResponseFingerprint.from_body(execution_id=identity, usage_id=usage,
            format='binary', parser_version=PARSER_VERSION, http_status=status, content_type=mime, body=body)
        expected_status = status == 200 or (robots and status == 404)
        outcome = 'ok' if expected_status else 'http_error'
        with service.store.queue_write('request') as con:
            service._leased_run(con, identity, token)
            con.execute('INSERT INTO worker_steps VALUES (?,?,?,0)',
                        (identity, f'website-response:{usage}', received.model_dump_json()))
            if not expected_status:
                rejection = ResponseRejection(stage='transport', code='api_http_error')
                con.execute('INSERT INTO worker_steps VALUES (?,?,?,0)',
                            (identity, f'website-rejection:{usage}', rejection.model_dump_json()))
            con.execute('UPDATE provider_usage SET status=? WHERE run_id=? AND id=?', (outcome, identity, usage))
        service.acknowledge_request(identity, token, usage, {}, 0, settled_status=outcome)
        context.check()
        return status, mime, body

    def execute(self, context):
        from ..enrichment.website_retention import record_run

        service, identity, token = context.service, context.execution_id, context.token
        context.lock_version(self.permission_version)
        database = self.access.database_for(self.scope)
        source = self.scope.permission.grant.contract_reference if database == self.access.formal_database else None
        began = self.access.clock()
        with session_at(database, write=True) as session:
            if session.get(EnrichmentRun, identity) is not None:
                raise WorkerError('unsafe_resume')
            report = EnrichmentService(session, self.config, owner_website_source=source).run(self.scope.enterprise_id,
                website_id=self.approval['website_id'], execution_id=identity, collection_scope=self.scope,
                wire=lambda url: self._request(context, url))
            count = report['field_count']
            if count > self.spec.limits.max_records:
                raise WorkerError('resource_limit')
            with service.store.queue_write('finish') as con:
                service._checked(con, identity, token)
                if context.stop.is_set():
                    raise WorkerError('interrupted')
                with self.access.management.connect(True) as management:
                    self.access.verify_collection(self.approval, worker=service, con=management)
                    if source is not None:
                        try:
                            record_run(session.connection(), self.scope, self.approval, identity, began, self.access.clock())
                        except ValueError:
                            raise WorkerError('source_rights') from None
                    session.commit()
        service.commit_step(identity, token, 'website-enrichment-result', {'step': 1, 'observed_count': count}, count)
        if report['status'] != 'extracted_pending_review':
            return ResultEnvelope('failed', count, synthetic=False, error_code='provider_error')
        return ResultEnvelope('partial' if report.get('page_errors') else 'completed', count, synthetic=False)


def stage_website(service, access, approval):
    """Stage one run. Only the directed Worker can claim it, using the audited revision."""
    adapter = SgWebsiteVisit(service, access, approval)
    if access.database_for(adapter.scope) == access.formal_database and access.sweep_formal_retention()['state'] != 'ready':
        raise WorkerError('source_rights')
    grant = adapter.grant
    with service.store.queue_write('collection') as con:
        adapter.access.verify_collection(adapter.approval, worker=service)
        current = con.execute('SELECT authorization_id, scope_hash FROM worker_runs WHERE id=?', (adapter.execution,)).fetchone()
        if current is None:
            if (service._governed(con) or unfinished_execution(con) or con.execute('''SELECT 1 FROM worker_runs
                    WHERE json_extract(spec_json,'$.provider')=? AND
                        (status IN ('queued','running') OR
                         (status='needs_reconciliation' AND json_extract(spec_json,'$.website_permission_id')=?))''',
                    (SG_WEBSITE_PROVIDER, approval['website_id'])).fetchone()):
                raise WorkerError('unsafe_resume')
            service._emergency_gate(con, SG_WEBSITE_PROVIDER)
            service._insert_plan(con, adapter.spec, False, identity=adapter.plan)
            con.execute('INSERT INTO worker_authorizations(id,grant_json) VALUES (?,?)',
                        (grant.authorization_id, grant.model_dump_json()))
            con.execute('''INSERT INTO worker_runs(id,plan_id,occurrence_key,trigger_kind,spec_json,scope_hash,
                authorization_id,status,created_at) VALUES (?,?,?,?,?,?,?,?,?)''',
                (adapter.execution, adapter.plan, 'manual:' + adapter.operation_id, 'manual', adapter.spec.model_dump_json(),
                 grant.scope_hash, grant.authorization_id, 'queued', stamp(service.clock())))
            service._event(con, adapter.execution, 'queued')
        elif tuple(current) != (grant.authorization_id, grant.scope_hash):
            raise WorkerError('authorization_scope')
    service.provider_registry = SgWebsiteRegistry(adapter)
    return adapter.execution
