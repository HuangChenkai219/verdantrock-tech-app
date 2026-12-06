"""Directed ACRA nine-column measurement with a separate native Owner decision."""

from copy import copy
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import sqlite3
import time
from uuid import UUID

import psutil
import requests
from urllib3.exceptions import HTTPError

from ..api.auth import ApiError
from ..b2b_sources.acra.collection_plan import EXTRA_INDUSTRY_IDS
from ..b2b_sources.acra.batch import load_batch_config, rules
from ..b2b_sources.acra.filtered_transport import (
    FileReceiveError, FilteredDownloadError, _strict_json, receive_file_chunks, validate_download_url,
)
from ..b2b_sources.acra.isolated_candidates import CandidateError, CandidateStore
from ..b2b_sources.acra.observed_binding import WideProjectionSnapshot, compare_observations, observe
from ..b2b_sources.acra.observed_stores import ObservedStoreSeal, describe
from ..b2b_sources.acra.pinned_csv import CsvRejected
from ..b2b_sources.acra.rights_revisions import RightsError
from ..b2b_sources.acra.wide_projection import (
    PARSER_VERSION, WideDatasetSchema, WideProjectionScope, receive_wide_projection,
)
from ..lead_collection.contracts import fingerprint, stable_id
from ..multi_source.types import ProviderError
from ..response_diagnostics import ResponseFingerprint, ResponseRejection
from .acra_quota import AcraCQuota, note_source_cooldown, require_source_available
from .acra_retry import parse_retry_after
from .collection_live import CollectionRightsAccess, _verified_decision, policy, standing_datasets
from .contracts import AcraWideProjectionAuthorization, CODES, TaskSpec, WorkerError, task_hash
from .management import _TransactionView
from .runtime import ResultEnvelope
from .service import stamp


KIND = 'acra_wide_projection_decision'
ACTION = 'acra_wide_projection_review'
MODE = 'acra_nine_column_measurement_v1'
PREFIX = 'acra_wide_once_'
REVIEW_LIFETIME = timedelta(minutes=15)
MAX_CONTROL_BYTES = 65_536
MAX_CONTROL_REQUESTS = 5
MAX_REQUESTS = 6
CONTROL_TIMEOUT_ALLOWANCE_SECONDS = 180
CONTROL_READ_IDLE_SECONDS = 20
CONFIG = Path(__file__).resolve().parents[3] / 'config'
CONTROL_PARSER = 'acra.wide_control.v1'
SOURCE_PROOF = 'wide-source-receipt.v1'
CANDIDATE_PROOF = 'wide-candidate-receipt.v1'


def reviewed_scope(scope):
    scope = WideProjectionScope.model_validate(scope.model_dump(mode='json'))
    if scope.schema_profile.dataset not in standing_datasets():
        raise WorkerError('authorization_scope')
    return scope


def _rights(registry, scope, revision_id=None):
    try:
        rights = registry.for_dataset(scope.schema_profile.dataset).require(revision_id)
    except RightsError:
        raise WorkerError('source_rights') from None
    terms = rights.terms
    if (terms.processing_country, terms.storage_country, terms.backup_policy) != ('CN', 'CN', 'disabled'):
        raise WorkerError('source_rights')
    return rights


def _canonical_operation(operation):
    try:
        if str(UUID(operation)) == operation:
            return operation
    except (TypeError, ValueError, AttributeError):
        pass
    raise WorkerError('authorization_scope')


def execution_id(authority_id, operation):
    return stable_id(MODE, authority_id, _canonical_operation(operation), 'execution')


def execution_timeout(scope):
    return scope.receive_timeout_seconds + CONTROL_TIMEOUT_ALLOWANCE_SECONDS


def candidate_target(registry):
    binding = registry.binding
    try:
        return ObservedStoreSeal(binding, describe(binding['candidate'], binding['protocol'],
            binding['candidate_authority']))
    except (OSError, ValueError, sqlite3.Error):
        raise WorkerError('authorization_scope') from None


def candidate_scope(registry, scope, rights, content_deadline, *, target=None):
    if (any(not rights.permits(query) for query in scope.queries)
            or tuple(rights.rights.source_fields) != scope.schema_profile.columns):
        raise WorkerError('source_rights')
    right_cutoff = min(rights.review_expires_at, rights.terms.source_content_until or rights.review_expires_at)
    if content_deadline is None:
        content_deadline = right_cutoff
    if not content_deadline.tzinfo or not registry.clock() < content_deadline <= right_cutoff:
        raise WorkerError('authorization_expired')
    return dict(dataset_id=scope.schema_profile.dataset_id,
        queries=scope.review_preview()['local_matches'], fields=list(scope.schema_profile.columns),
        purposes=list(rights.rights.purposes), retention=rights.terms.retention.model_dump(mode='json'),
        content_until=content_deadline.isoformat(),
        target=candidate_target(registry).value if target is None else target)


def decision_payload(registry, operation, scope, rights, now, end, daily, *, candidate_writes, candidate_bound=None):
    result = dict(operation_id=operation, binding=registry.binding, scope=scope.model_dump(mode='json'),
                  scope_sha256=scope.review_preview()['scope_sha256'], rights_revision=rights.revision_id,
                  issued_at=now.isoformat(), valid_until=end.isoformat(), daily_requests=daily,
                  transport='filtered_download_nine_columns', maximum_requests=MAX_REQUESTS,
                  local_transient_processing=True, retain_nonmatching_rows=False,
                  candidate_writes=candidate_writes, cost_microusd=0)
    if candidate_bound is not None:
        result.update(candidate_scope=candidate_bound, retain_raw_response=False)
    return result


def review(registry, actor, operation, scope, *, verify_owner, candidate_writes=False, candidate_content_deadline=None):
    """Persist explicit fresh authority for bounded transient non-match processing."""
    operation = _canonical_operation(operation)
    scope = reviewed_scope(scope)
    rights = _rights(registry, scope)
    now = registry.clock()
    valid_until = min(now + REVIEW_LIFETIME, rights.review_expires_at,
                      rights.terms.source_content_until or rights.review_expires_at)
    bound = None
    if candidate_writes is True:
        bound = candidate_scope(registry, scope, rights, candidate_content_deadline)
        valid_until = min(valid_until, datetime.fromisoformat(bound['content_until']))
    elif candidate_writes is not False or candidate_content_deadline is not None:
        raise WorkerError('authorization_scope')
    payload = decision_payload(registry, operation, scope, rights, now, valid_until, policy(registry),
                               candidate_writes=candidate_writes, candidate_bound=bound)

    def persist(con, _):
        registry._verified(con, actor, verify_owner)
        for event in ('UPDATE', 'DELETE'):
            con.execute(f"""CREATE TRIGGER IF NOT EXISTS acra_wide_no_{event.lower()} BEFORE {event} ON objects
                WHEN OLD.kind='{KIND}' BEGIN SELECT RAISE(ABORT,'immutable ACRA wide decision'); END""")
        row = registry.management._insert(con, KIND, actor.employee_id, payload, operation)
        return {'id': row['id'], **payload}

    result = registry.management._command(actor, operation, None, ACTION, None, payload, persist, admin=True)
    return {key: value for key, value in result.items() if key != 'id'}


def stored_decision(registry, con, operation, *, active=False):
    """Resolve the original native decision or its immutable campaign delegation."""
    operation = _canonical_operation(operation)
    if con.execute('SELECT 1 FROM objects WHERE kind=? AND natural_key=?', (KIND, operation)).fetchone():
        decision, approver = _verified_decision(con, registry.management, KIND, operation, ACTION)
        return decision, approver, REVIEW_LIFETIME
    from .acra_wide_campaign import child_decision

    return child_decision(registry, con, operation, active=active)


def require_decision(registry, scope, operation):
    scope = reviewed_scope(scope)
    with registry.management.connect() as con:
        value, approver, lifetime = stored_decision(registry, con, operation, active=True)
        try:
            employee = registry.management.get(approver, con=con)
        except ApiError:
            raise WorkerError('authorization_revoked') from None
        if (employee['kind'] != 'employee' or not employee['value']['enabled']
                or employee['value']['role'] != 'admin' or 'SG' not in employee['value']['countries']):
            raise WorkerError('authorization_revoked')
    if (value['binding'] != registry.binding or value['scope'] != scope.model_dump(mode='json')
            or value['scope_sha256'] != scope.review_preview()['scope_sha256']
            or value['transport'] != 'filtered_download_nine_columns'
            or value['local_transient_processing'] is not True or value['retain_nonmatching_rows'] is not False
            or type(value['candidate_writes']) is not bool or value['cost_microusd'] != 0
            or value['operation_id'] != operation or value['maximum_requests'] != MAX_REQUESTS):
        raise WorkerError('authorization_scope')
    start, end = (datetime.fromisoformat(value[key]) for key in ('issued_at', 'valid_until'))
    if not start <= registry.clock() < end or end - start > lifetime:
        raise WorkerError('authorization_expired')
    if value['daily_requests'] != policy(registry):
        raise WorkerError('request_budget')
    rights = _rights(registry, scope, value['rights_revision'])
    if value['candidate_writes']:
        if value.get('retain_raw_response') is not False or not isinstance(value.get('candidate_scope'), dict):
            raise WorkerError('authorization_scope')
        bound = value['candidate_scope']
        deadline = datetime.fromisoformat(bound['content_until'])
        if end > deadline or bound != candidate_scope(registry, scope, rights, deadline):
            raise WorkerError('authorization_scope')
    elif 'candidate_scope' in value or value.get('retain_raw_response') is not None:
        raise WorkerError('authorization_scope')
    return value, approver


def _settled_calls(con, execution):
    calls = con.execute('''SELECT u.id,u.operation,u.status,c.acknowledged,c.acra_call_id,c.http_status,c.response_bytes
        FROM provider_usage u JOIN worker_provider_calls c ON c.usage_id=u.id AND c.run_id=u.run_id
        WHERE u.run_id=? ORDER BY u.id''', (execution,)).fetchall()
    operations = [call['operation'] for call in calls]
    prefix = ['acra_metadata', 'acra_initiate_download', 'acra_poll_download']
    suffix = ['acra_download_file', 'acra_metadata']
    if (operations not in [prefix + suffix, prefix + ['acra_poll_download'] + suffix]
            or any(call['status'] != 'ok' or not call['acknowledged'] for call in calls)):
        raise WorkerError('unsafe_resume')
    return calls


def verify_candidate_proof(context, evidence, rows):
    """Require the source proof and three complete response fingerprints from the leased run."""
    service, execution = context.service, context.execution_id
    snapshot, source = evidence['snapshot'], evidence['source_receipt']
    with service.store.connect() as con:
        run = service._checked(con, execution, context.token)
        checkpoint = con.execute('SELECT checkpoint_json FROM worker_steps WHERE run_id=? AND step_key=?',
                                 (execution, SOURCE_PROOF)).fetchone()
        calls = _settled_calls(con, execution)
        if (run['external_pending'] or not run['authorization_id'].startswith(PREFIX)
                or run['source_version'] != snapshot['release_observation_sha256']
                or evidence['comparison'] not in {'identical', 'serialization_only'}
                or not checkpoint or json.loads(checkpoint[0]) != evidence
                or source['usage_ids'] != [call['id'] for call in calls]
                or snapshot['usage_id'] != calls[-2]['id'] or snapshot['file_call_id'] != calls[-2]['acra_call_id']
                or source['candidate_projection_sha256'] != fingerprint(rows) or len(rows) != snapshot['row_count']):
            raise WorkerError('unsafe_resume')
        for call, field, parser in ((calls[0], 'metadata_before_sha256', CONTROL_PARSER),
                (calls[-2], 'csv_sha256', PARSER_VERSION), (calls[-1], 'metadata_after_sha256', CONTROL_PARSER)):
            row = con.execute('SELECT checkpoint_json FROM worker_steps WHERE run_id=? AND step_key=?',
                              (execution, f"wide-response:{call['id']}:received")).fetchone()
            received = ResponseFingerprint.model_validate_json(row[0]) if row else None
            if (not received or received.execution_id != execution or received.usage_id != call['id']
                    or received.body_state != 'complete' or received.http_status != call['http_status']
                    or received.body_bytes != call['response_bytes'] or received.parser_version != parser
                    or received.body_sha256 != snapshot[field]):
                raise WorkerError('unsafe_resume')


def candidate_result_proof(service, registry, execution):
    """Read committed candidate evidence after an uncertain local acknowledgement."""
    if service.authority_id != registry.binding['worker_authority'] or service.path != registry.management.path.parent / 'worker.sqlite3':
        raise WorkerError('authorization_scope')
    with service.store.connect() as con:
        row = con.execute('''SELECT r.authorization_id,p.binding_hash,s.checkpoint_json
            FROM worker_runs r JOIN worker_provider_runs p ON p.run_id=r.id
            JOIN worker_steps s ON s.run_id=r.id AND s.step_key=? WHERE r.id=?''', (SOURCE_PROOF, execution)).fetchone()
    if not row:
        return None
    authorization = row['authorization_id']
    if not authorization.startswith(PREFIX):
        raise WorkerError('authorization_scope')
    operation = authorization.removeprefix(PREFIX)
    with registry.management.connect() as con:
        decision, _, _ = stored_decision(registry, con, operation)
    if (decision['candidate_writes'] is not True or decision['binding'] != registry.binding
            or row['binding_hash'] != fingerprint(decision) or execution_id(service.authority_id, operation) != execution):
        raise WorkerError('authorization_scope')
    evidence = json.loads(row['checkpoint_json'])
    snapshot, source = evidence['snapshot'], evidence['source_receipt']
    try:
        seal = ObservedStoreSeal(registry.binding, decision['candidate_scope']['target'])
        receipt = CandidateStore(seal.candidate).receipt(execution)
        if receipt is None:
            return None
        CandidateStore._matches(receipt, snapshot, source)
    except (OSError, ValueError, sqlite3.Error):
        raise WorkerError('unsafe_resume') from None
    if (snapshot['rights_grant_revision'] != decision['rights_revision'] or not receipt['committed']
            or receipt['dataset_id'] != decision['candidate_scope']['dataset_id']):
        raise WorkerError('unsafe_resume')
    return dict(candidate_receipt_id=receipt['receipt_id'], source_receipt_id=receipt['source_receipt_id'],
        snapshot_id=receipt['snapshot_id'], candidate_transaction_committed=True,
        committed_candidates=sum(receipt['quality'][key] for key in ('new','updated','conflict')))


class WideProjectionRegistry:
    def __init__(self, adapter):
        self.adapter = adapter

    def validate(self, spec, path):
        if spec != self.adapter.spec or path != self.adapter.worker_path:
            raise WorkerError('authorization_scope')


class WideProjectionWorker:
    requires_directed_execution = True

    def __init__(self, service, registry, scope, operation):
        self.registry = registry
        self.scope = reviewed_scope(scope)
        self.operation = _canonical_operation(operation)
        self.decision, self.approver = require_decision(registry, scope, operation)
        self.worker_path = service.path
        if (service.authority_id != registry.binding['worker_authority']
                or service.path != registry.management.path.parent / 'worker.sqlite3'
                or not service.path.is_file() or service.path.stat().st_nlink != 1):
            raise WorkerError('authorization_scope')
        self.id = execution_id(service.authority_id, operation)
        self.plan = stable_id(MODE, service.authority_id, operation, 'plan')
        self.grant_id = PREFIX + operation
        self.permission_version = fingerprint(self.decision)
        self.start, self.end = (datetime.fromisoformat(self.decision[key]) for key in ('issued_at', 'valid_until'))
        self.quota = AcraCQuota(self.decision['daily_requests'])
        classification = load_batch_config(CONFIG)
        self.ssic_rules = rules(classification)
        self.ssic_reference_version = classification.ssic_version
        self.ssic_rule_version = classification.rule_version
        self.industry_ids = tuple(dict.fromkeys(
            self.ssic_rules[query.code].industry if query.code in self.ssic_rules else EXTRA_INDUSTRY_IDS[query.code]
            for query in self.scope.queries))
        dataset = self.scope.schema_profile.dataset_id
        self.metadata = f'https://api-production.data.gov.sg/v2/public/api/datasets/{dataset}/metadata'
        self.download_base = f'https://api-open.data.gov.sg/v1/public/api/datasets/{dataset}'
        self.wire_body = self.scope.review_preview()['request_body']
        self.spec = TaskSpec.model_validate(dict(
            provider='sg_acra', handler='provider', timeout_seconds=execution_timeout(self.scope),
            scope=dict(country_code='SG', region='Singapore', industries=list(self.industry_ids),
                       purposes=['registry_identity'], providers=['sg_acra']),
            schedule=dict(anchor_date=self.start.astimezone(timezone.utc).date(), timezone='Asia/Singapore'),
            limits=dict(profile=MODE, max_requests=MAX_REQUESTS, max_records=self.scope.maximum_matching_rows,
                        max_bytes=self.scope.maximum_bytes + MAX_CONTROL_REQUESTS * MAX_CONTROL_BYTES, max_cost_usd=0),
            acra_wide_scope_sha256=self.decision['scope_sha256']))

    def verify_run(self, service, run, grant):
        current, approver = require_decision(self.registry, self.scope, self.operation)
        if (run['id'] != self.id or run['plan_id'] != self.plan or run['trigger_kind'] != 'manual'
                or current != self.decision or approver != self.approver or not self.start <= service.clock() < self.end
                or grant.authorization_id != self.grant_id or grant.actor != self.approver
                or grant.valid_from != self.start or grant.valid_until != self.end):
            raise WorkerError('authorization_scope')

    def _reserve(self, context, operation):
        context.check()
        service = context.service
        ledger = service.ledger(self.id, context.token)
        ledger.reservation_recorder = self.quota.record
        try:
            usage = ledger.reserve('sg_acra', self.id, 'acra_' + operation, 'acra_free_api', 0,
                                   service.request_limits(self.id))
        except ProviderError as error:
            raise WorkerError('rate_limit_busy' if str(error) == 'rate_limit_busy' else 'request_budget') from None
        ticket = stable_id(MODE, self.id, str(usage))
        with service.store.queue_write('request') as con:
            service._checked(con, self.id, context.token)
            con.execute('''INSERT INTO worker_provider_calls(usage_id,run_id,acra_call_id,child_authorization_id,operation,status)
                VALUES(?,?,?,?,?,'audit_reserved')''', (usage, self.id, ticket, self.grant_id, operation))
            slot = con.execute('SELECT scheduled_at FROM provider_usage WHERE id=?', (usage,)).fetchone()[0]
        context.delay(max(0, slot - service.clock().timestamp()))
        with service.store.queue_write('request') as con:
            run = service._checked(con, self.id, context.token)
            if context.stop.is_set() or run['cancel_requested'] or run['pause_requested']:
                raise WorkerError('unsafe_resume')
            self.quota.start(con, usage, service.clock())
            con.execute("UPDATE worker_provider_calls SET status='sending' WHERE usage_id=?", (usage,))
        return usage

    def _checkpoint(self, context, usage, step, value):
        service = context.service
        with service.store.queue_write('request') as con:
            run = service._checked(con, self.id, context.token)
            pending = con.execute("SELECT 1 FROM worker_provider_calls WHERE usage_id=? AND run_id=? AND status='sending'",
                                  (usage, self.id)).fetchone()
            if not run['external_pending'] or not pending:
                raise WorkerError('unsafe_resume')
            con.execute('INSERT INTO worker_steps VALUES (?,?,?,0)',
                        (self.id, f'wide-response:{usage}:{step}', json.dumps(value, sort_keys=True)))

    def _settle(self, context, usage, receipt, *, outcome, error=None, retry_after=None):
        service = context.service
        with service.store.queue_write('request') as con:
            service._checked(con, self.id, context.token)
            updated = con.execute("UPDATE worker_provider_calls SET status=?,http_status=?,response_bytes=?,acknowledged=? "
                                  "WHERE run_id=? AND usage_id=? AND status='sending'",
                                  ('network_error' if outcome == 'UNKNOWN' else outcome,
                                   receipt.http_status if receipt else None, (receipt.body_bytes or 0) if receipt else 0,
                                   int(outcome != 'UNKNOWN'), self.id, usage))
            if updated.rowcount != 1:
                raise WorkerError('unsafe_resume')
            con.execute('UPDATE provider_usage SET status=? WHERE id=?', (outcome, usage))
            if error:
                con.execute('UPDATE worker_provider_runs SET last_error=? WHERE run_id=?', (error, self.id))
            if receipt and receipt.http_status == 429:
                hint = parse_retry_after(retry_after, now=service.clock())
                note_source_cooldown(con, service.clock(),
                    dict(retry_after_status=hint.status, retry_after_seconds=hint.delay_seconds))
            if outcome != 'UNKNOWN':
                view = copy(service)
                view.store = _TransactionView(service.store, con)
                view.acknowledge_request(self.id, context.token, usage, {}, 0, settled_status=outcome)

    def _control(self, response, usage, record, parse):
        media = response.headers.get('Content-Type', '')
        raw = None
        body_state = 'not_captured'
        error = 'response_format'
        count = 0
        if response.headers.get('Content-Encoding', '').strip().lower() not in {'', 'identity'}:
            body_state = 'unsupported_encoding'
        elif media.partition(';')[0].strip().lower() == 'application/json':
            contents = bytearray()
            try:
                for chunk in receive_file_chunks(response.raw, maximum_bytes=MAX_CONTROL_BYTES,
                        declared_bytes=None, deadline=time.monotonic() + CONTROL_READ_IDLE_SECONDS):
                    contents.extend(chunk)
            except FileReceiveError as exc:
                count = exc.byte_count
                body_state = 'too_large' if exc.code == 'file_size_limit' else 'incomplete'
                error = 'response_limit' if body_state == 'too_large' else 'unsafe_resume'
            else:
                raw, body_state = bytes(contents), 'complete'
        facts = dict(execution_id=self.id, usage_id=usage, format='json', parser_version=CONTROL_PARSER,
                     http_status=response.status_code, content_type=media)
        if raw is None:
            record(ResponseFingerprint.from_digest(**facts, byte_count=count, sha256=None, body_state=body_state))
            raise WorkerError(error)
        record(ResponseFingerprint.from_body(**facts, body=raw))
        return parse(raw)

    def _exchange(self, context, operation, parse, *, polled_url=None):
        if operation == 'metadata':
            url, body, expected = self.metadata, None, 200
        elif operation in {'initiate_download', 'poll_download'}:
            url = self.download_base + '/' + operation.replace('_', '-')
            body, expected = self.wire_body, 201
        elif operation == 'download_file' and polled_url is not None:
            url, body, expected = validate_download_url(polled_url), None, 200
        else:
            raise WorkerError('authorization_scope')
        usage = self._reserve(context, operation)
        received = None
        retry_after = None
        stage = 'transport'

        def checkpoint(receipt):
            nonlocal received
            self._checkpoint(context, usage, 'received', receipt.model_dump(mode='json'))
            received = receipt

        def reject(error):
            code = error if error in CODES else 'response_format'
            self._checkpoint(context, usage, 'rejection', ResponseRejection(stage=stage, code=code).model_dump(mode='json'))
            if code in {'unsafe_resume', 'response_read', 'file_receive_deadline'} or received is None or received.body_state == 'incomplete':
                outcome = 'UNKNOWN'
            elif code == 'api_http_error':
                outcome = 'http_error'
            else:
                outcome = 'format_error'
            self._settle(context, usage, received, outcome=outcome, error=code, retry_after=retry_after)
            raise WorkerError('unsafe_resume' if outcome == 'UNKNOWN' else code) from None

        is_file = operation == 'download_file'
        read_idle = self.scope.file_read_idle_seconds if is_file else CONTROL_READ_IDLE_SECONDS
        with requests.Session() as session:
            session.trust_env = False
            session.mount('https://', requests.adapters.HTTPAdapter(max_retries=0))
            headers = {'Accept':'text/csv' if is_file else 'application/json', 'Accept-Encoding':'identity'}
            try:
                with session.request('GET', url, headers=headers, json=body, timeout=(10, read_idle),
                                     verify=True, allow_redirects=False, stream=True) as response:
                    retry_after = response.headers.get('Retry-After')
                    if response.status_code != expected:
                        checkpoint(ResponseFingerprint.from_digest(execution_id=self.id, usage_id=usage,
                            format='csv' if is_file else 'json', parser_version=CONTROL_PARSER,
                            http_status=response.status_code, content_type=response.headers.get('Content-Type', ''),
                            byte_count=0, sha256=None, body_state='not_captured'))
                        raise WorkerError('api_http_error')
                    stage = 'projection' if is_file else 'metadata' if operation == 'metadata' else 'transport'
                    if is_file:
                        result = receive_wide_projection(response, self.scope, execution_id=self.id,
                            usage_id=usage, checkpoint=checkpoint, ssic_rules=self.ssic_rules,
                            transport_diagnostic=lambda evidence: self._checkpoint(context, usage, 'body_transport', evidence))
                    else:
                        result = self._control(response, usage, checkpoint, parse)
            except (OSError, requests.RequestException, HTTPError):
                reject('unsafe_resume')
            except (WorkerError, FilteredDownloadError) as exc:
                if isinstance(exc, CsvRejected):
                    self._checkpoint(context, usage, 'csv_structure', exc.rejection)
                    if exc.code.startswith('content_'):
                        stage = 'content'
                reject('file_receive_deadline' if is_file and exc.code == 'time_limit' else exc.code)
            except (ValueError, TypeError, KeyError, RecursionError) as exc:
                code = str(exc) if str(exc) in CODES else 'response_format'
                reject(code)
        self._settle(context, usage, received, outcome='ok')
        return result, received

    def _publish_candidates(self, context, projection, before, after, release_state, file_receipt, downloaded_at):
        service = context.service
        current, _ = require_decision(self.registry, self.scope, self.operation)
        if current != self.decision or not current['candidate_writes']:
            raise WorkerError('authorization_scope')
        rights = _rights(self.registry, self.scope, current['rights_revision'])
        if (projection.received_sha256, projection.received_bytes) != (file_receipt.body_sha256, file_receipt.body_bytes):
            raise WorkerError('unsafe_resume')
        dataset = self.scope.schema_profile.dataset
        expiry = min(rights.deadlines(downloaded_at)['source_snapshot'],
                     datetime.fromisoformat(current['candidate_scope']['content_until']))
        with service.store.queue_write('checkpoint') as con:
            run = service._checked(con, self.id, context.token)
            calls = _settled_calls(con, self.id)
            snapshot = WideProjectionSnapshot(snapshot_id=stable_id(MODE, self.id, calls[-2]['acra_call_id']),
                dataset_id=dataset.dataset_id, shard=dataset.shard, batch_id=self.plan,
                official_dataset_version=before['dataset_version'], last_updated_at=before['timestamps']['lastUpdatedAt'],
                last_updated_utc=before['last_updated_utc'], metadata_before_sha256=before['raw_metadata_sha256'],
                metadata_after_sha256=after['raw_metadata_sha256'], release_observation_sha256=before['release_observation_sha256'],
                full_schema_sha256=before['full_source_schema_sha256'], projection_schema_sha256=before['projected_schema_sha256'],
                csv_sha256=projection.received_sha256, csv_size_bytes=projection.received_bytes, downloaded_at=downloaded_at.isoformat(),
                row_count=len(projection.rows), execution_id=self.id, operation_id=self.operation, plan_id=self.plan,
                file_call_id=calls[-2]['acra_call_id'], usage_id=file_receipt.usage_id, owner_scope_sha256=current['scope_sha256'],
                worker_scope_sha256=run['scope_hash'], rights_grant_revision=rights.revision_id,
                evidence_expiry_at=expiry.isoformat()).model_dump(mode='json')
            usage = [call['id'] for call in calls]
            binding = fingerprint(dict(mode=MODE, snapshot=snapshot, usage=usage, decision=self.permission_version))
            source = dict(snapshot_id=snapshot['snapshot_id'], binding_sha256=binding, execution_id=self.id,
                source_provider='sg_acra', dataset_id=dataset.dataset_id, attribution='ACRA / data.gov.sg',
                license_url=rights.rights.grant.license_url, usage_ids=usage, synthetic=False,
                candidate_projection_sha256=fingerprint(projection.rows))
            proof = dict(snapshot={**snapshot, 'binding_sha256':binding},
                         source_receipt={**source, 'receipt_id':fingerprint(source)}, comparison=release_state)
            con.execute('INSERT INTO worker_steps VALUES (?,?,?,0)',
                        (self.id, SOURCE_PROOF, json.dumps(proof, sort_keys=True)))
        access = CollectionRightsAccess(self.registry)
        seal = ObservedStoreSeal(self.registry.binding, current['candidate_scope']['target'])
        store = CandidateStore(seal.candidate, clock=self.registry.clock, require_revision=access.require, observed_seal=seal)
        try:
            return store.accept_wide(context, self, projection.rows, proof)
        except (sqlite3.Error, CandidateError, OSError):
            raise WorkerError('unsafe_resume') from None

    def _record_candidate_result(self, context, candidate, facts):
        committed = sum(candidate['quality'][key] for key in ('new', 'updated', 'conflict'))
        if not 0 <= committed <= candidate['candidate_count'] <= self.spec.limits.max_records:
            raise WorkerError('unsafe_resume')
        facts.update(candidate_receipt_id=candidate['receipt_id'], source_receipt_id=candidate['source_receipt_id'],
                     snapshot_id=candidate['snapshot_id'], committed_candidates=committed, candidate_transaction_committed=True)
        service = context.service
        with service.store.queue_write('checkpoint') as con:
            service._checked(con, self.id, context.token)
            checkpoint = dict(receipt_id=candidate['receipt_id'], observed_count=committed)
            con.execute('INSERT INTO worker_steps VALUES (?,?,?,?)',
                        (self.id, CANDIDATE_PROOF, json.dumps(checkpoint, sort_keys=True), committed))
            with service.store.queue_scope(con, 'request'):
                con.execute('UPDATE worker_provider_runs SET result_json=? WHERE run_id=?',
                            (json.dumps(facts, sort_keys=True), self.id))

    def execute(self, context):
        started = time.perf_counter()
        service = context.service
        with service.store.connect() as con:
            if con.execute('SELECT 1 FROM provider_usage WHERE run_id=?', (self.id,)).fetchone():
                raise WorkerError('unsafe_resume')

        def metadata(raw):
            schema = self.scope.schema_profile
            if isinstance(schema, WideDatasetSchema):
                return observe(raw, dataset=schema.dataset)
            return observe(raw, profile=schema)

        def job_response(raw, *, poll):
            payload = _strict_json(raw)
            data = payload.get('data')
            if (type(payload.get('code')) is not int or payload['code'] != 0 or payload.get('errorMsg')
                    or not isinstance(data, dict) or not isinstance(data.get('status' if poll else 'message'), str)):
                raise FilteredDownloadError('response_format')
            if poll and data.get('url'):
                return validate_download_url(data['url'])
            return None

        before, _ = self._exchange(context, 'metadata', metadata)
        context.lock_version(before['release_observation_sha256'])
        self._exchange(context, 'initiate_download', lambda raw: job_response(raw, poll=False))
        for _ in range(2):
            poll_url, _ = self._exchange(context, 'poll_download', lambda raw: job_response(raw, poll=True))
            if poll_url:
                break
        else:
            return ResultEnvelope('waiting', 0, synthetic=False)
        projection, file_receipt = self._exchange(context, 'download_file', None, polled_url=poll_url)
        downloaded_at = service.clock()
        after, _ = self._exchange(context, 'metadata', metadata)
        release_state = compare_observations(before, after)
        stable_release = release_state in {'identical', 'serialization_only'}
        either_side = dict.fromkeys(sorted({query.code for query in self.scope.queries}), 0)
        permitted = {(query.side, query.code) for query in self.scope.queries}
        for company in projection.rows:
            matched = {code for side, code in (('primary', company['primary_ssic_code']),
                                                ('secondary', company['secondary_ssic_code']))
                       if (side, code) in permitted}
            for code in matched:
                either_side[code] += 1
        facts = dict(execution_id=self.id, dataset_id=self.scope.schema_profile.dataset_id,
                     authorization_scope_sha256=self.decision['scope_sha256'], http_fingerprint=file_receipt.model_dump(mode='json'),
                     release_state=release_state, records_scanned=projection.scanned_rows,
                     non_target_rows=projection.non_target_rows, duplicate_rows=projection.duplicate_rows,
                     quarantined_rows=sum(projection.excluded_rows_by_reason.values()),
                     review_required_rows=projection.review_required_rows,
                     primary_matched_companies=sum(f"primary:{row['primary_ssic_code']}" in projection.matches_by_query
                                                   for row in projection.rows),
                     secondary_matched_companies=sum(f"secondary:{row['secondary_ssic_code']}" in projection.matches_by_query
                                                     for row in projection.rows),
                     ssic_reference_version=self.ssic_reference_version, ssic_rule_version=self.ssic_rule_version,
                     measurement_status=projection.measurement_status if stable_release else 'UNVERIFIED',
                     excluded_rows_by_reason=projection.excluded_rows_by_reason,
                     distinct_matching_uen_count=len(projection.rows), matching_by_query=projection.matches_by_query,
                     matching_by_industry_any_side=either_side,
                     full_schema_sha256_before=before['full_source_schema_sha256'],
                     full_schema_sha256_after=after['full_source_schema_sha256'],
                     projected_schema_sha256_before=before['projected_schema_sha256'],
                     projected_schema_sha256_after=after['projected_schema_sha256'],
                     source_completeness=projection.source_completeness, retained_rows=0, committed_candidates=0,
                     candidate_transaction_committed=False)
        try:
            facts['worker_peak_rss_bytes'] = getattr(psutil.Process().memory_info(), 'peak_wset', None)
        except psutil.Error:
            facts['worker_peak_rss_bytes'] = None
        facts['elapsed_seconds'] = round(time.perf_counter() - started, 3)
        context.check()
        with service.store.queue_write('request') as con:
            service._checked(con, self.id, context.token)
            result = con.execute('UPDATE worker_provider_runs SET result_json=? WHERE run_id=? AND result_json IS NULL',
                                 (json.dumps(facts, sort_keys=True), self.id))
            if result.rowcount != 1:
                raise WorkerError('unsafe_resume')
        if not stable_release:
            raise WorkerError(release_state)
        if self.decision['candidate_writes']:
            candidate = self._publish_candidates(context, projection, before, after, release_state, file_receipt, downloaded_at)
            facts['elapsed_seconds'] = round(time.perf_counter() - started, 3)
            self._record_candidate_result(context, candidate, facts)
        status = 'partial' if projection.measurement_status == 'PARTIAL' else 'completed'
        return ResultEnvelope(status, facts['committed_candidates'], synthetic=False)


def stage_wide_projection(service, registry, scope, operation, *, restore_queued=False):
    """Stage a single directed measurement. The existing Worker owns lease and send fencing."""
    from .observed_live import unfinished_execution

    adapter = WideProjectionWorker(service, registry, scope, operation)
    spec = adapter.spec
    scope_hash = task_hash(spec)
    grant = AcraWideProjectionAuthorization(authorization_id=adapter.grant_id, authority_id=service.authority_id,
        scope_hash=scope_hash, valid_from=adapter.start, valid_until=adapter.end, version_policy='discover_then_lock',
        maximum_requests_per_day=adapter.quota.daily_attempts, license_version=adapter.permission_version,
        actor=adapter.approver, reference=('Native Owner ACRA wide candidate intake'
            if adapter.decision['candidate_writes'] else 'Native Owner ACRA wide transient processing measurement'))
    with service.store.queue_write('collection') as con:
        now = service.clock()
        pending = unfinished_execution(con)
        prior = con.execute('SELECT * FROM worker_runs WHERE id=? OR plan_id=?', (adapter.id, adapter.plan)).fetchone()
        if (service._governed(con) or pending and pending[0] != adapter.id
                or prior and (not restore_queued or prior['id'] != adapter.id or prior['plan_id'] != adapter.plan
                              or prior['status'] != 'queued' or prior['started_at'] is not None
                              or prior['external_pending'] or prior['scope_hash'] != scope_hash
                              or prior['authorization_id'] != adapter.grant_id)
                or pending and not prior):
            raise WorkerError('unsafe_resume')
        service._emergency_gate(con, 'sg_acra')
        require_source_available(con, now)
        used, reset = adapter.quota.day_usage(con, now)
        if used + MAX_REQUESTS > adapter.quota.daily_attempts or now + timedelta(seconds=spec.timeout_seconds) >= reset:
            raise WorkerError('request_budget')
        if not adapter.start <= now or now + timedelta(seconds=spec.timeout_seconds) >= adapter.end:
            raise WorkerError('authorization_expired')
        if prior:
            if con.execute('SELECT 1 FROM provider_usage WHERE run_id=?', (adapter.id,)).fetchone():
                raise WorkerError('unsafe_resume')
        else:
            service._insert_plan(con, spec, False, identity=adapter.plan)
            con.execute('INSERT INTO worker_authorizations(id,grant_json) VALUES(?,?)', (adapter.grant_id, grant.model_dump_json()))
            con.execute('''INSERT INTO worker_runs(id,plan_id,occurrence_key,trigger_kind,spec_json,scope_hash,authorization_id,status,created_at)
                VALUES(?,?,?,?,?,?,?,?,?)''', (adapter.id, adapter.plan, 'manual:' + adapter.operation, 'manual',
                                               spec.model_dump_json(), scope_hash, adapter.grant_id, 'queued', stamp(now)))
            with service.store.queue_scope(con, 'request'):
                con.execute('INSERT INTO worker_provider_runs(run_id,child_authorization_id,binding_hash) VALUES(?,?,?)',
                            (adapter.id, adapter.grant_id, adapter.permission_version))
            service._event(con, adapter.id, 'queued')
    service.provider_registry = WideProjectionRegistry(adapter)
    return adapter.id
