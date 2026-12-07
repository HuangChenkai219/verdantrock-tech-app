"""Conservatively close one unfinished wide-file attempt without reissuing it."""

import json

from ..b2b_sources.acra.wide_projection import PARSER_VERSION, REPLAYABLE_PARSER_VERSIONS, WideProjectionScope
from ..lead_collection.contracts import fingerprint, stable_id
from ..response_diagnostics import ResponseFingerprint, ResponseRejection
from . import acra_wide_projection as wide
from .acra_reconciliation import CLOSED
from .collection_live import _verified_decision
from .contracts import TaskSpec, WorkerError, task_hash


ACTION = 'acra_wide_close_unresolved'
KIND = 'acra_wide_unresolved_closure'


def _proof(registry, worker, management, con, execution):
    run = con.execute('SELECT * FROM worker_runs WHERE id=?', (execution,)).fetchone()
    if (not run or not str(run['authorization_id']).startswith(wide.PREFIX)
            or worker.authority_id != registry.binding['worker_authority']
            or worker.path != registry.management.path.parent / 'worker.sqlite3'):
        raise WorkerError('authorization_scope')
    original = run['authorization_id'].removeprefix(wide.PREFIX)
    decision, owner, _ = wide.stored_decision(registry, management, original)
    scope = WideProjectionScope.model_validate(decision['scope'])
    spec = TaskSpec.model_validate_json(run['spec_json'])
    provider = con.execute('SELECT * FROM worker_provider_runs WHERE run_id=?', (execution,)).fetchone()
    if (decision['binding'] != registry.binding or decision['operation_id'] != original
            or type(decision['candidate_writes']) is not bool or decision['retain_nonmatching_rows'] is not False
            or decision['candidate_writes'] and decision.get('retain_raw_response') is not False
            or execution != wide.execution_id(worker.authority_id, original)
            or run['plan_id'] != stable_id(wide.MODE, worker.authority_id, original, 'plan')
            or run['trigger_kind'] != 'manual' or run['occurrence_key'] != 'manual:' + original
            or run['scope_hash'] != task_hash(spec) or spec.acra_wide_scope_sha256 != decision['scope_sha256']
            or not provider or provider['child_authorization_id'] != run['authorization_id']
            or provider['binding_hash'] != fingerprint(decision)):
        raise WorkerError('authorization_scope')
    if ((run['status'], run['external_pending']) not in {('needs_reconciliation', 1), (CLOSED, 0)}
            or not run['receipt_json'] or not run['ended_at'] or run['lease_token'] or run['lease_until']
            or provider['result_json'] is not None
            or worker._governed(con)):
        raise WorkerError('unsafe_resume')
    usage = [dict(row) for row in con.execute('SELECT * FROM provider_usage WHERE run_id=? ORDER BY id', (execution,))]
    calls = [dict(row) for row in con.execute(
        'SELECT * FROM worker_provider_calls WHERE run_id=? ORDER BY usage_id', (execution,))]
    step_rows = con.execute('SELECT step_key,checkpoint_json,result_count FROM worker_steps WHERE run_id=?', (execution,)).fetchall()
    if any(step['result_count'] != 0 for step in step_rows):
        raise WorkerError('unsafe_resume')
    steps = {step['step_key']: step['checkpoint_json'] for step in step_rows}
    operations = [call['operation'] for call in calls]
    if operations == ['metadata']:
        _verify_initial_metadata_timeout(run, provider, usage, calls[0], steps)
    else:
        _verify_file_timeout(decision, scope, execution, run, provider, usage, calls, steps, operations)
    proof = fingerprint(dict(decision=decision, usage=usage, calls=calls, steps=steps,
                             receipt=run['receipt_json'], ended_at=run['ended_at']))
    return dict(state=run['status'], execution_id=execution, shard=scope.schema_profile.dataset.shard,
                outcome='UNKNOWN', requests=len(usage), entity_bytes=calls[-1]['response_bytes'], revision=proof), owner


def _verify_initial_metadata_timeout(run, provider, usage, call, steps):
    key = f"wide-response:{call['usage_id']}:rejection"
    if len(usage) != 1 or set(steps) != {key} or provider['last_error'] != 'unsafe_resume':
        raise WorkerError('unsafe_resume')
    reservation = usage[0]
    rejection = ResponseRejection.model_validate_json(steps[key])
    if ((rejection.stage, rejection.code) != ('transport', 'unsafe_resume')
            or (reservation['id'], reservation['provider'], reservation['operation'], reservation['status'],
                reservation['cost_microusd']) != (call['usage_id'], 'sg_acra', 'acra_metadata', 'UNKNOWN', 0)
            or not reservation['scheduled_at'] or call['child_authorization_id'] != run['authorization_id']
            or (call['status'], call['http_status'], call['response_bytes'], call['acknowledged'])
            != ('network_error', None, 0, 0)):
        raise WorkerError('unsafe_resume')


def _verify_file_timeout(decision, scope, execution, run, provider, usage, calls, steps, operations):
    prefix = ['metadata', 'initiate_download', 'poll_download']
    if (len(usage) != len(calls) or operations not in (prefix + ['download_file'], prefix + ['poll_download', 'download_file'])):
        raise WorkerError('unsafe_resume')
    expected_steps = set()
    for index, (reservation, call) in enumerate(zip(usage, calls, strict=True)):
        operation = call['operation']
        final = index == len(calls) - 1
        status = 200 if operation in {'metadata', 'download_file'} else 201
        key = f"wide-response:{call['usage_id']}"
        expected_steps.add(key + ':received')
        if not final:
            ack_key = f"request:{call['usage_id']}"
            if steps.get(ack_key) != '{}':
                raise WorkerError('unsafe_resume')
            expected_steps.add(ack_key)
        raw = steps.get(key + ':received')
        received = ResponseFingerprint.model_validate_json(raw) if raw else None
        if (not received or (received.execution_id, received.usage_id, received.body_bytes, received.http_status)
                != (execution, call['usage_id'], call['response_bytes'], status)
                or (received.format, received.body_state) != (('csv', 'incomplete') if final else ('json', 'complete'))
                or received.parser_version not in ((*REPLAYABLE_PARSER_VERSIONS, PARSER_VERSION) if final else (wide.CONTROL_PARSER,))
                or (reservation['id'], reservation['provider'], reservation['operation'], reservation['status'],
                    reservation['cost_microusd']) != (call['usage_id'], 'sg_acra', 'acra_' + operation,
                                                     'UNKNOWN' if final else 'ok', 0)
                or not reservation['scheduled_at'] or call['child_authorization_id'] != run['authorization_id']
                or (call['status'], call['http_status'], call['acknowledged'])
                != ('network_error' if final else 'ok', status, 0 if final else 1)):
            raise WorkerError('unsafe_resume')
    last = f"wide-response:{calls[-1]['usage_id']}"
    rejection = ResponseRejection.model_validate_json(steps[last + ':rejection']) if last + ':rejection' in steps else None
    detail = json.loads(steps[last + ':csv_structure']) if last + ':csv_structure' in steps else {}
    reason = provider['last_error']
    legacy_deadline = (reason == 'response_format' and 'receive_timeout_seconds' not in decision['scope']
                       and (detail.get('code'), detail.get('stage')) == ('time_limit', 'wide_receive'))
    if (not rejection or (rejection.stage, rejection.code) != ('projection', reason)
            or not (legacy_deadline or reason in {'file_receive_deadline', 'response_read'})
            or not 0 <= calls[-1]['response_bytes'] <= scope.maximum_bytes):
        raise WorkerError('unsafe_resume')
    allowed = {last + ':csv_structure', last + ':body_transport'}
    if set(steps) - allowed != expected_steps | {last + ':rejection'}:
        raise WorkerError('unsafe_resume')


def preview_closure(registry, worker, execution):
    with registry.management.connect() as management, worker.store.connect() as con:
        return _proof(registry, worker, management, con, execution)


def close_unresolved(registry, worker, actor, operation, execution, revision, *, verify_owner):
    operation = wide._canonical_operation(operation)
    payload = dict(execution_id=execution, revision=revision)
    management = registry.management

    def approve(con, _):
        registry._verified(con, actor, verify_owner)
        with worker.store.connect() as worker_con:
            facts, owner = _proof(registry, worker, con, worker_con, execution)
        if owner != actor.employee_id or facts['state'] != 'needs_reconciliation':
            raise WorkerError('authorization_scope')
        if facts['revision'] != revision:
            raise WorkerError('revision_conflict')
        for event in ('UPDATE', 'DELETE'):
            con.execute(f"""CREATE TRIGGER IF NOT EXISTS acra_wide_closure_no_{event.lower()} BEFORE {event} ON objects
                WHEN OLD.kind='{KIND}' BEGIN SELECT RAISE(ABORT,'immutable ACRA wide closure'); END""")
        row = management._insert(con, KIND, actor.employee_id, payload, operation)
        return dict(payload, id=row['id'])

    with management.connect() as con:
        registry._verified(con, actor, verify_owner)
    management._command(actor, operation, None, ACTION, None, payload, approve, admin=True)
    with management.connect(True) as con, worker.store.queue_write('control') as worker_con:
        registry._verified(con, actor, verify_owner)
        decision, approved_by = _verified_decision(con, management, KIND, operation, ACTION)
        facts, owner = _proof(registry, worker, con, worker_con, execution)
        if decision != payload or approved_by != actor.employee_id or owner != actor.employee_id:
            raise WorkerError('authorization_scope')
        if facts['revision'] != revision:
            raise WorkerError('revision_conflict')
        result = dict(facts, state=CLOSED, operation_id=operation)
        binding = (actor.employee_id, ACTION, execution, fingerprint(payload), json.dumps(result, sort_keys=True))
        known = worker_con.execute('SELECT actor,command,target_id,payload_hash,result_json FROM worker_commands WHERE operation_id=?',
                                   (operation,)).fetchone()
        if known:
            if tuple(known) != binding or facts['state'] != CLOSED:
                raise WorkerError('operation_conflict')
            return result
        if facts['state'] != 'needs_reconciliation':
            raise WorkerError('unsafe_resume')
        now = worker.clock().isoformat()
        worker_con.execute('UPDATE worker_runs SET status=?,external_pending=0 WHERE id=?', (CLOSED, execution))
        worker_con.execute('INSERT INTO worker_events(run_id,code,created_at) VALUES(?,?,?)', (execution, CLOSED, now))
        worker_con.execute('INSERT INTO worker_commands VALUES(?,?,?,?,?,?,?)', (operation, *binding, now))
        return result
