"""A directed P Datastore lookup on the original DEV_LOCAL Worker and UsageLedger."""
from copy import copy
from datetime import datetime, timedelta, timezone
from hashlib import sha256
import json
from pathlib import Path
from uuid import UUID

import requests

from ..b2b_sources.acra.adapter import ACRAError
from ..b2b_sources.acra.errors import diagnose_body
from ..b2b_sources.acra.identity_query import (
    DATASTORE, MAX_RESPONSE_BYTES, DatastoreIdentityQuery, IdentityScope, response_structure,
)
from ..b2b_sources.acra.pinned_csv import CsvRejected
from ..b2b_sources.acra.rights_revisions import RightsError
from ..lead_collection.contracts import fingerprint, stable_id
from ..multi_source.types import ProviderError
from ..response_diagnostics import ResponseFingerprint, ResponseRejection
from .acra_quota import AcraCQuota, IDENTITY_OPERATIONS, note_source_cooldown, require_source_available
from .acra_retry import parse_retry_after
from .collection_live import LiveCollectionScope, _spec, collection_terms, policy, standing_datasets
from .contracts import AcraIdentityAuthorization, CODES, TaskSpec, WorkerError, task_hash
from .management import _TransactionView
from .runtime import ResultEnvelope
from .service import stamp
from .store import protect


PREFIX = 'acra_identity_once_'
MODE = 'acra_datastore_exact_identity_v1'
PARSERS = {'acra_metadata':'acra_observed_metadata.v1', 'acra_datastore_identity':'acra_identity_projection.v2'}
METADATA = 'https://api-production.data.gov.sg/v2/public/api/datasets/{dataset}/metadata'


class TransportUnknown(Exception):
    """The complete HTTP response could not be secured after the send fence."""


def _get(context, url, *, parameters=None):
    with requests.Session() as session:
        session.trust_env = False
        try:
            with session.get(url, params=parameters, headers={'Accept': 'application/json',
                    'Accept-Encoding':'identity'}, timeout=(5, 8), verify=True, allow_redirects=False, stream=True) as response:
                headers = dict(response.headers)
                if response.headers.get('Content-Encoding', 'identity').strip().lower() != 'identity':
                    return response.status_code, headers, None, 'unsupported_encoding'
                raw = bytearray()
                for block in response.iter_content(chunk_size=16384):
                    context.check()
                    if len(raw) + len(block) > MAX_RESPONSE_BYTES:
                        return response.status_code, headers, None, 'too_large'
                    raw.extend(block)
                return response.status_code, headers, bytes(raw), 'complete'
        except requests.RequestException:
            raise TransportUnknown from None


def _uuid(value):
    if str(UUID(value)) != value:
        raise ValueError('noncanonical_id')
    return value


def identity_execution_id(authority_id, operation_id):
    return stable_id(MODE, authority_id, _uuid(operation_id), 'execution')


def response_checkpoint(con, execution, usage, step):
    row = con.execute('SELECT checkpoint_json FROM worker_steps WHERE run_id=? AND step_key=?',
                      (execution, f'identity-response:{usage}:{step}')).fetchone()
    return json.loads(row[0]) if row else None


def verify_identity_proof(context, evidence):
    """Bind candidate admission to the exact response checkpoint of the leased run."""
    service, execution = context.service, context.execution_id
    with service.store.connect() as con:
        run = service._checked(con, execution, context.token)
        row = con.execute('SELECT result_json FROM worker_provider_runs WHERE run_id=?', (execution,)).fetchone()
        calls = con.execute('''SELECT u.id,u.operation,u.status,c.acknowledged FROM provider_usage u
            JOIN worker_provider_calls c ON c.usage_id=u.id WHERE u.run_id=? ORDER BY u.id''', (execution,)).fetchall()
        for usage_key, sha_key in [('metadata_usage_id','metadata_sha256'), ('datastore_usage_id','response_sha256')]:
            usage = evidence.get(usage_key)
            received = response_checkpoint(con, execution, usage, 'received')
            structure = response_checkpoint(con, execution, usage, 'structure')
            if (not received or received.get('execution_id') != execution or received.get('usage_id') != usage
                    or received['body_state'] != 'complete' or received['http_status'] != 200
                    or received['body_sha256'] != evidence.get(sha_key) or not structure or not structure['json_object']):
                raise WorkerError('unsafe_resume')
    if (not run['external_pending'] or not str(run['authorization_id']).startswith(PREFIX)
            or not row or not row[0] or json.loads(row[0]) != evidence or evidence.get('execution_id') != execution
            or [tuple(call) for call in calls] != [
                (evidence.get('metadata_usage_id'), 'acra_metadata', 'ok', 1),
                (evidence.get('datastore_usage_id'), 'acra_datastore_identity', 'ok', 0)]):
        raise WorkerError('unsafe_resume')


class IdentityLookupRegistry:
    def __init__(self, adapter):
        self.adapter = adapter

    def validate(self, spec, path):
        if path != self.adapter.worker_path or spec != self.adapter.spec:
            raise WorkerError('authorization_scope')


class IdentityLookup:
    requires_directed_execution = True
    operations = frozenset(IDENTITY_OPERATIONS)

    def __init__(self, service, scope, registry, config, approval, verify_approval, accept):
        self.scope = IdentityScope.model_validate(scope.model_dump())
        self.registry, self.config, self.approval = registry, config, dict(approval)
        self.verify_approval, self.accept = verify_approval, accept
        self.worker_path = service.path
        try:
            self.operation = _uuid(approval['operation_id'])
            self.owner = _uuid(approval['owner_id'])
            self.start, self.end = (datetime.fromisoformat(approval[key]) for key in ('issued_at','valid_until'))
            if self.start.utcoffset() is None or self.end.utcoffset() is None:
                raise ValueError('aware_datetimes_required')
        except (KeyError, ValueError, TypeError, AttributeError):
            raise WorkerError('authorization_scope') from None
        self.selection_hash = fingerprint(self.scope.model_dump(mode='json'))
        if (self.scope.dataset.shard != 'P' or self.scope.dataset not in standing_datasets()
                or self.end - self.start > timedelta(minutes=15) or self.end <= self.start
                or approval['scope_sha256'] != self.selection_hash or approval['binding'] != registry.binding
                or service.authority_id != registry.binding['worker_authority']
                or service.path != registry.management.path.parent / 'worker.sqlite3'
                or not service.path.is_file() or service.path.stat().st_nlink != 1):
            raise WorkerError('authorization_scope')
        for key in ('candidate', 'protocol'):
            target = Path(registry.binding[key])
            protect(target)
            if target.resolve() != target or not target.is_file() or target.stat().st_nlink != 1:
                raise WorkerError('protected_database')
        self.id = identity_execution_id(service.authority_id, self.operation)
        self.plan = stable_id(MODE, service.authority_id, self.operation, 'plan')
        self.grant_id = PREFIX + self.operation
        self.daily = policy(registry)
        self.permission_version = fingerprint(self.approval)
        selected = LiveCollectionScope(batch_id=UUID(self.operation), dataset=scope.dataset,
            maximum_records=2, daily_requests=self.daily, code=scope.industry.code, side=scope.industry.side)
        spec = _spec(selected, self.start.astimezone(timezone.utc).date()).model_dump(mode='json')
        spec['limits']['max_requests'] = 2
        spec['limits']['max_bytes'] = 2 * MAX_RESPONSE_BYTES
        self.spec = TaskSpec.model_validate(spec)
        self.scope_hash = task_hash(self.spec)
        self.quota = AcraCQuota(self.daily, identity_lookup=True)

    def verify(self, now):
        self.verify_approval(self.approval)
        if not self.start <= now < self.end or policy(self.registry) != self.daily:
            raise WorkerError('authorization_expired')
        try:
            rights = self.scope.require_data_rights(self.registry)
            if rights.revision_id != self.approval['rights_revision'] or rights.terms != collection_terms():
                raise RightsError('source_rights')
        except RightsError:
            raise WorkerError('source_rights') from None

    def verify_run(self, service, run, grant):
        self.verify(service.clock())
        if (run['id'] != self.id or run['plan_id'] != self.plan or run['trigger_kind'] != 'manual'
                or grant.authorization_id != self.grant_id or grant.actor != self.owner
                or grant.valid_from != self.start or grant.valid_until != self.end):
            raise WorkerError('authorization_scope')

    def request(self, context, operation, *, query=None):
        if operation == 'acra_metadata' and query is None:
            url, parameters = METADATA.format(dataset=self.scope.dataset.dataset_id), None
        elif operation == 'acra_datastore_identity' and type(query) is DatastoreIdentityQuery and query.scope == self.scope:
            url, parameters = DATASTORE, query.parameters()
        else:
            raise WorkerError('authorization_scope')
        service, identity = context.service, context.execution_id
        context.check()
        ledger = service.ledger(identity, context.token)
        ledger.reservation_recorder = self.quota.record
        try:
            usage = ledger.reserve('sg_acra', identity, operation, 'acra_free_api', 0, service.request_limits(identity))
        except ProviderError as error:
            raise WorkerError('rate_limit_busy' if str(error)=='rate_limit_busy' else 'request_budget') from None
        ticket = stable_id(MODE, identity, operation)
        with service.store.queue_write('request') as con:
            service._checked(con, identity, context.token)
            con.execute('''INSERT INTO worker_provider_calls(usage_id,run_id,acra_call_id,child_authorization_id,operation,status)
                VALUES(?,?,?,?,?,'audit_reserved')''', (usage, identity, ticket, self.grant_id, operation.removeprefix('acra_')))
            (slot,) = con.execute('SELECT scheduled_at FROM provider_usage WHERE id=?', (usage,)).fetchone()
        context.delay(max(0, slot-service.clock().timestamp()))
        with service.store.queue_write('request') as con:
            run = service._checked(con, identity, context.token)
            if context.stop.is_set() or run['cancel_requested'] or run['pause_requested']:
                raise WorkerError('unsafe_resume')
            self.quota.start(con, usage, service.clock())
            con.execute("UPDATE worker_provider_calls SET status='sending' WHERE usage_id=?", (usage,))
        try:
            status, headers, raw, body_state = _get(context, url, parameters=parameters)
        except TransportUnknown:
            with service.store.queue_write('request') as con:
                con.execute("UPDATE provider_usage SET status='UNKNOWN' WHERE id=?", (usage,))
                con.execute("UPDATE worker_provider_calls SET status='network_error' WHERE usage_id=?", (usage,))
            raise WorkerError('unsafe_resume') from None
        media = next((value for name,value in headers.items() if name.lower() == 'content-type'), '')
        received = ResponseFingerprint.from_body(execution_id=identity, usage_id=usage, format='json',
            parser_version=PARSERS[operation], http_status=status, content_type=media, body=raw, body_state=body_state)
        json_media = received.content_type == 'application/json'
        self.checkpoint_response(context, usage, 'received', received.model_dump(mode='json'))
        self.checkpoint_response(context, usage, 'structure', response_structure(raw) if raw else {'json_object':False})
        if status != 200 or not raw or not json_media:
            outcome = 'http_error' if status != 200 else 'format_error'
            code = 'api_http_error' if status != 200 else 'response_limit' if body_state == 'too_large' else 'response_format'
            self.record(context, usage, status, raw or b'', outcome, headers=headers, evidence={
                'kind':'acra_identity_transport_rejection_v1', 'code':code, 'usage_id':usage,
                'response_rejection':ResponseRejection(stage='transport',code=code).model_dump(mode='json'),
                'provider_diagnostics':diagnose_body(status, raw, body_state=None if raw is not None else 'not_captured'),
            })
            self.acknowledge(context, usage, 0, {}, outcome)
            raise WorkerError(code)
        return usage, status, raw

    def checkpoint_response(self, context, usage, step, facts):
        with context.service.store.queue_write('request') as con:
            run = context.service._checked(con, context.execution_id, context.token)
            pending = con.execute('SELECT 1 FROM worker_provider_calls WHERE usage_id=? AND run_id=? AND status=?',
                                  (usage, context.execution_id, 'sending')).fetchone()
            if not run['external_pending'] or not pending:
                raise WorkerError('unsafe_resume')
            con.execute('INSERT INTO worker_steps VALUES (?,?,?,0)',
                        (context.execution_id, f'identity-response:{usage}:{step}', json.dumps(facts, sort_keys=True)))

    def record(self, context, usage, status, raw, outcome, *, headers=None, evidence=None):
        with context.service.store.queue_write('request') as con:
            context.service._checked(con, context.execution_id, context.token)
            con.execute('UPDATE provider_usage SET status=? WHERE id=?', (outcome, usage))
            con.execute('UPDATE worker_provider_calls SET status=?,http_status=?,response_bytes=? WHERE usage_id=?',
                        (outcome, status, len(raw), usage))
            if status == 429:
                retry = next((value for key,value in (headers or {}).items() if key.lower()=='retry-after'), None)
                hint = parse_retry_after(retry, now=context.service.clock())
                note_source_cooldown(con, context.service.clock(),
                    dict(retry_after_status=hint.status,retry_after_seconds=hint.delay_seconds))
            if evidence is not None:
                saved = con.execute('UPDATE worker_provider_runs SET result_json=? WHERE run_id=? AND result_json IS NULL',
                                    (json.dumps(evidence,sort_keys=True), context.execution_id))
                if saved.rowcount != 1:
                    raise WorkerError('unsafe_resume')

    def acknowledge(self, context, usage, count, checkpoint, outcome='ok'):
        with context.service.store.queue_write('request') as con:
            view = copy(context.service)
            view.store = _TransactionView(context.service.store, con)
            view.acknowledge_request(context.execution_id, context.token, usage, checkpoint, count,
                                     settled_status=outcome)
            updated = con.execute('UPDATE worker_provider_calls SET acknowledged=1 WHERE usage_id=? AND run_id=?',
                                  (usage, context.execution_id))
            if updated.rowcount != 1:
                raise WorkerError('unsafe_resume')

    def execute(self, context):
        metadata_id, status, raw = self.request(context, 'acra_metadata')
        try:
            query = DatastoreIdentityQuery(self.scope, self.config, raw)
        except (ACRAError, ValueError) as error:
            code = getattr(error, 'code', None)
            code = code if code in CODES else 'metadata_invalid'
            self.record(context, metadata_id, status, raw, 'format_error', evidence={
                'kind':'acra_identity_metadata_rejection_v1','code':code,'usage_id':metadata_id,
                'response_rejection':ResponseRejection(stage='metadata',code=code).model_dump(mode='json'),
            })
            self.acknowledge(context, metadata_id, 0, {}, 'format_error')
            raise WorkerError(code) from None
        version = sha256(raw).hexdigest()
        self.record(context, metadata_id, status, raw, 'ok')
        self.acknowledge(context, metadata_id, 0, {'step':1})
        context.lock_version(version)
        usage, status, raw = self.request(context, 'acra_datastore_identity', query=query)
        try:
            _, rows, evidence = query.validate_projection(raw, observed_at=context.service.clock())
        except (ACRAError, ValueError) as error:
            code = getattr(error, 'code', None)
            code = code if code in CODES else 'provider_error'
            rejection = error.rejection if isinstance(error, CsvRejected) else None
            stage = ('content' if code.startswith('content_') else 'schema' if code in {'schema_changed','response_format'}
                     else 'projection')
            self.record(context, usage, status, raw, 'format_error', evidence={
                'kind':'acra_datastore_identity_rejection_v1', 'code':code,
                'response_rejection':ResponseRejection(stage=stage,code=code).model_dump(mode='json'),
                'response_bytes':len(raw), 'response_sha256':sha256(raw).hexdigest(),
                'projection_rejection':rejection,
                'provider_diagnostics':error.diagnostics if isinstance(error, ACRAError) else None,
            })
            self.acknowledge(context, usage, 0, {}, 'format_error')
            raise WorkerError(code) from None
        evidence.update(execution_id=context.execution_id, scope_sha256=self.selection_hash,
            rights_revision=self.approval['rights_revision'], metadata_usage_id=metadata_id, datastore_usage_id=usage,
            candidate_projection_sha256=fingerprint(rows))
        evidence['source_receipt_id'] = fingerprint(evidence)
        self.record(context, usage, status, raw, 'ok', evidence=evidence)
        receipt = self.accept(context, self.scope, self.registry, rows=rows, evidence=evidence)
        if not receipt or not receipt['committed'] or receipt['candidate_count'] != len(rows):
            raise WorkerError('unsafe_resume')
        self.acknowledge(context, usage, len(rows), {'step':2,'observed_count':len(rows)})
        return ResultEnvelope('completed', len(rows), synthetic=False)


def stage_identity(service, scope, registry, config, approval, verify_approval, accept):
    """Stage one run from a verified native decision and a current isolated RightsGrant."""
    from .observed_live import unfinished_execution

    adapter = IdentityLookup(service, scope, registry, config, approval, verify_approval, accept)
    adapter.verify(service.clock())
    grant = AcraIdentityAuthorization(authorization_id=adapter.grant_id, authority_id=service.authority_id,
        scope_hash=adapter.scope_hash, valid_from=adapter.start, valid_until=adapter.end,
        license_version=adapter.permission_version, actor=adapter.owner, reference='Attended DEV_LOCAL ACRA P identity lookup')
    with service.store.queue_write('collection') as con:
        now = service.clock()
        if (service._governed(con) or unfinished_execution(con)
                or con.execute('SELECT 1 FROM worker_runs WHERE id=? OR plan_id=?', (adapter.id, adapter.plan)).fetchone()):
            raise WorkerError('unsafe_resume')
        service._emergency_gate(con, 'sg_acra')
        require_source_available(con, now)
        used, reset = adapter.quota.day_usage(con, now)
        if used+2 > adapter.daily or now+timedelta(seconds=adapter.spec.timeout_seconds)>=reset:
            raise WorkerError('request_budget')
        service._insert_plan(con,adapter.spec,False,identity=adapter.plan)
        con.execute('INSERT INTO worker_authorizations(id,grant_json) VALUES(?,?)', (adapter.grant_id, grant.model_dump_json()))
        con.execute('''INSERT INTO worker_runs(id,plan_id,occurrence_key,trigger_kind,spec_json,scope_hash,authorization_id,status,created_at)
            VALUES(?,?,?,?,?,?,?,?,?)''', (adapter.id, adapter.plan, 'manual:'+adapter.operation, 'manual', adapter.spec.model_dump_json(),
                                           adapter.scope_hash,adapter.grant_id,'queued',stamp(now)))
        with service.store.queue_scope(con,'request'):
            con.execute('INSERT INTO worker_provider_runs(run_id,child_authorization_id,binding_hash) VALUES(?,?,?)',
                        (adapter.id, adapter.grant_id, adapter.permission_version))
        service._event(con,adapter.id,'queued')
    service.provider_registry = IdentityLookupRegistry(adapter)
    return adapter.id
