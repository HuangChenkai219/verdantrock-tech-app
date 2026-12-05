"""Directed ACRA nine-column measurement with a separate native Owner decision."""

from copy import copy
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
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
from ..b2b_sources.acra.observed_binding import compare_observations, observe
from ..b2b_sources.acra.pinned_csv import CsvRejected
from ..b2b_sources.acra.rights_revisions import RightsError
from ..b2b_sources.acra.wide_projection import WideDatasetSchema, WideProjectionScope, receive_wide_projection
from ..lead_collection.contracts import fingerprint, stable_id
from ..multi_source.types import ProviderError
from ..response_diagnostics import ResponseFingerprint, ResponseRejection
from .acra_quota import AcraCQuota, note_source_cooldown, require_source_available
from .acra_retry import parse_retry_after
from .collection_live import _verified_decision, policy, standing_datasets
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
CONFIG = Path(__file__).resolve().parents[3] / 'config'
CONTROL_PARSER = 'acra.wide_control.v1'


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


def review(registry, actor, operation, scope, *, verify_owner):
    """Persist explicit fresh authority for bounded transient non-match processing."""
    operation = _canonical_operation(operation)
    scope = reviewed_scope(scope)
    rights = _rights(registry, scope)
    now = registry.clock()
    valid_until = min(now + REVIEW_LIFETIME, rights.review_expires_at,
                      rights.terms.source_content_until or rights.review_expires_at)
    payload = dict(operation_id=operation, binding=registry.binding, scope=scope.model_dump(mode='json'),
                   scope_sha256=scope.review_preview()['scope_sha256'], rights_revision=rights.revision_id,
                   issued_at=now.isoformat(), valid_until=valid_until.isoformat(), daily_requests=policy(registry),
                   transport='filtered_download_nine_columns', maximum_requests=MAX_REQUESTS,
                   local_transient_processing=True, retain_nonmatching_rows=False, candidate_writes=False,
                   cost_microusd=0)

    def persist(con, _):
        registry._verified(con, actor, verify_owner)
        for event in ('UPDATE', 'DELETE'):
            con.execute(f"""CREATE TRIGGER IF NOT EXISTS acra_wide_no_{event.lower()} BEFORE {event} ON objects
                WHEN OLD.kind='{KIND}' BEGIN SELECT RAISE(ABORT,'immutable ACRA wide decision'); END""")
        row = registry.management._insert(con, KIND, actor.employee_id, payload, operation)
        return {'id': row['id'], **payload}

    result = registry.management._command(actor, operation, None, ACTION, None, payload, persist, admin=True)
    return {key: value for key, value in result.items() if key != 'id'}


def require_decision(registry, scope, operation):
    scope = reviewed_scope(scope)
    with registry.management.connect() as con:
        value, approver = _verified_decision(con, registry.management, KIND, _canonical_operation(operation), ACTION)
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
            or value['candidate_writes'] is not False or value['cost_microusd'] != 0
            or value['operation_id'] != operation or value['maximum_requests'] != MAX_REQUESTS):
        raise WorkerError('authorization_scope')
    start, end = (datetime.fromisoformat(value[key]) for key in ('issued_at', 'valid_until'))
    if not start <= registry.clock() < end or end - start > REVIEW_LIFETIME:
        raise WorkerError('authorization_expired')
    if value['daily_requests'] != policy(registry):
        raise WorkerError('request_budget')
    _rights(registry, scope, value['rights_revision'])
    return value, approver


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
            limits=dict(profile=MODE, max_requests=MAX_REQUESTS, max_records=min(1000, self.scope.maximum_matching_rows),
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
                        declared_bytes=None, deadline=time.monotonic() + 20):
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
        with requests.Session() as session:
            session.trust_env = False
            session.mount('https://', requests.adapters.HTTPAdapter(max_retries=0))
            headers = {'Accept':'text/csv' if is_file else 'application/json', 'Accept-Encoding':'identity'}
            try:
                with session.request('GET', url, headers=headers, json=body, timeout=(10,20),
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
                     source_completeness=projection.source_completeness, retained_rows=0, committed_candidates=0)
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
        status = 'partial' if projection.measurement_status == 'PARTIAL' else 'completed'
        return ResultEnvelope(status, 0, synthetic=False)


def stage_wide_projection(service, registry, scope, operation):
    """Stage a single directed measurement. The existing Worker owns lease and send fencing."""
    from .observed_live import unfinished_execution

    adapter = WideProjectionWorker(service, registry, scope, operation)
    spec = adapter.spec
    scope_hash = task_hash(spec)
    grant = AcraWideProjectionAuthorization(authorization_id=adapter.grant_id, authority_id=service.authority_id,
        scope_hash=scope_hash, valid_from=adapter.start, valid_until=adapter.end, version_policy='discover_then_lock',
        maximum_requests_per_day=adapter.quota.daily_attempts, license_version=adapter.permission_version,
        actor=adapter.approver, reference='Native Owner ACRA wide transient processing measurement')
    with service.store.queue_write('collection') as con:
        now = service.clock()
        if (service._governed(con) or unfinished_execution(con)
                or con.execute('SELECT 1 FROM worker_runs WHERE id=? OR plan_id=?', (adapter.id, adapter.plan)).fetchone()):
            raise WorkerError('unsafe_resume')
        service._emergency_gate(con, 'sg_acra')
        require_source_available(con, now)
        used, reset = adapter.quota.day_usage(con, now)
        if used + MAX_REQUESTS > adapter.quota.daily_attempts or now + timedelta(seconds=spec.timeout_seconds) >= reset:
            raise WorkerError('request_budget')
        if not adapter.start <= now or now + timedelta(seconds=spec.timeout_seconds) >= adapter.end:
            raise WorkerError('authorization_expired')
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
