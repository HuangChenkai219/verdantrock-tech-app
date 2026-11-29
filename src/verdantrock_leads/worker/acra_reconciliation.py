"""Owner-attended closure of an evidenced, still-booked ACRA network attempt."""
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
import json
import re
import sqlite3

from ..b2b_sources.acra.observed_stores import ObservedStoreSeal
from ..b2b_sources.acra.network_errors import CATEGORIES, STAGES
from ..lead_collection.contracts import fingerprint, stable_id
from .acra_retry import RETRYABLE_HTTP_STATUSES
from .collection_live import MODE, PREFIX, LiveCollectionScope, _batch, _spec, _verified_decision
from .contracts import WorkerError, task_hash
from .observed_acra import CHILD_PREFIX


ACTION = 'acra_collection_close_unresolved'
KIND = 'acra_collection_unresolved_closure'
CLOSED = 'closed_unresolved'
PHASES = {'metadata': 'observe_before', 'initiate_download': 'observed_download',
          'poll_download': 'observed_download', 'download_file': 'observed_download'}


def _read_only(path):
    con = sqlite3.connect(Path(path).as_uri() + '?mode=ro', uri=True)
    con.row_factory = sqlite3.Row
    return closing(con)


def _target(registry, worker, management_con, batch_id, execution_id):
    draft, owner = _batch(management_con, registry, batch_id)
    child = next((item for item in draft['children'] if item['execution'] == execution_id), None)
    if (child is None
            or draft['batch_id'] != batch_id or draft['binding'] != registry.binding
            or worker.authority_id != registry.binding['worker_authority']
            or Path(worker.path) != registry.management.path.parent / 'worker.sqlite3'):
        raise WorkerError('authorization_scope')
    try:
        seal = ObservedStoreSeal(registry.binding, draft['seal'])
    except (OSError, ValueError, sqlite3.Error):
        raise WorkerError('authorization_scope') from None
    return draft, child, owner, seal


def _request_prefix(calls, *, allow_metadata_retry):
    operations = [row['operation'] for row in calls]
    success_path = ['metadata', 'initiate_download', 'poll_download']
    retry = bool(allow_metadata_retry and calls[0]['operation']=='metadata' and
                 calls[0]['status']=='http_error' and calls[0]['http_status'] in RETRYABLE_HTTP_STATUSES)
    prefix = (['metadata'] if retry else []) + success_path
    possible = [prefix + ['download_file']]
    if not retry:
        possible.append(prefix + ['poll_download', 'download_file'])
    if not any(operations == path[:len(operations)] for path in possible):
        raise WorkerError('unsafe_resume')
    before = []
    for index, call in enumerate(calls):
        final = index == len(calls)-1
        if final:
            expected = ('network_error', None, 0)
        elif retry and index==0:
            expected = ('http_error', call['http_status'], 1)
        else:
            expected = ('ok', 200 if call['operation']=='metadata' else 201, 1)
        if (call['status'], call['http_status'], call['acknowledged']) != expected:
            raise WorkerError('unsafe_resume')
        if call['operation']=='metadata' and call['status']=='ok':
            before.append(('observe_before',call['acra_call_id']))
    return before


def _protocol_evidence(seal, execution_id, provider, calls, before, expected_scope):
    grant = provider['child_authorization_id']
    with _read_only(seal.protocol) as protocol, _read_only(seal.candidate) as candidates:
        protocol.execute('BEGIN')
        candidates.execute('BEGIN')
        scope = protocol.execute('SELECT grant_id,scope_json FROM observed_c_runs WHERE execution_id=?',
                                 (execution_id,)).fetchone()
        version = protocol.execute('SELECT execution_id,synthetic,phase,error_code FROM version_batches WHERE authorization_id=?',
                                   (grant,)).fetchone()
        metadata = protocol.execute('SELECT phase,call_id FROM observed_c_metadata WHERE execution_id=?',
                                    (execution_id,)).fetchall()
        mirrored = {row['id']: row for row in protocol.execute("""SELECT c.*, v.phase FROM calls c
            JOIN version_calls v ON v.call_id=c.id WHERE c.grant_id=? AND v.authorization_id=?""", (grant, grant))}
        observed_scope = json.loads(scope['scope_json']) if scope else {}
        if (not scope or scope['grant_id'] != grant
                or any(observed_scope.get(key) != value for key, value in expected_scope.items())
                or not version or tuple(version) != (execution_id, 0, 'failed', 'network_error')
                or [tuple(row) for row in metadata] != before
                or set(mirrored) != {row['acra_call_id'] for row in calls}
                or candidates.execute('SELECT 1 FROM acra_c_candidate_receipts WHERE execution_id=?', (execution_id,)).fetchone()
                or protocol.execute('SELECT 1 FROM observed_c_files WHERE execution_id=?', (execution_id,)).fetchone()
                or protocol.execute('SELECT 1 FROM observed_c_snapshots WHERE execution_id=?', (execution_id,)).fetchone()):
            raise WorkerError('unsafe_resume')
    for call in calls:
        mirror = mirrored[call['acra_call_id']]
        mirror_status = 'http_error' if mirror['status'] == 'api_http_error' else mirror['status']
        if (mirror['phase'] != PHASES[call['operation']] or mirror['ended_at'] is None or mirror_status!=call['status']
                or any(mirror[key] != call[key] for key in ('operation', 'http_status', 'response_bytes'))):
            raise WorkerError('unsafe_resume')
    diagnostic = json.loads(mirrored[calls[-1]['acra_call_id']]['diagnostic_json'] or '{}')
    category, stage, fence = (diagnostic.get(key) for key in ('category', 'stage', 'file_fence'))
    if (not isinstance(category,str) or category not in CATEGORIES or not isinstance(stage,str) or stage not in STAGES
            or diagnostic.get('diagnostic_kind') != 'network_transport'
            or diagnostic.get('http_response_received') is not False
            or diagnostic.get('http_status') is not None
            or (calls[-1]['operation']=='download_file' and
                (not isinstance(fence,str) or not re.fullmatch(r'[a-f0-9]{64}',fence)))):
        raise WorkerError('unsafe_resume')
    return [dict(mirrored[row['acra_call_id']]) for row in calls], category


def _inspect(worker, con, draft, child, seal):
    execution = child['execution']
    selection = LiveCollectionScope.model_validate(child['selection'])
    requested = datetime.fromisoformat(draft['issued_at']).astimezone(timezone.utc).date()
    expected_scope = task_hash(_spec(selection, requested))
    owner_scope = fingerprint(dict(draft=draft, child=child))
    run = con.execute('SELECT * FROM worker_runs WHERE id=?', (execution,)).fetchone()
    provider = con.execute('SELECT * FROM worker_provider_runs WHERE run_id=?', (execution,)).fetchone()
    plan = con.execute('SELECT scope_hash,enabled FROM worker_plans WHERE id=?', (child['plan'],)).fetchone()
    expected_grant = CHILD_PREFIX + stable_id(MODE, worker.authority_id, execution)
    trigger = draft.get('delegation', {}).get('trigger', 'manual')
    occurrence = ('daily:' if trigger=='schedule' else 'manual:') + child['operation']
    if (not run or not provider or not plan or tuple(plan) != (expected_scope, 0)
            or (run['plan_id'], run['trigger_kind'], run['scope_hash'], run['authorization_id'], run['occurrence_key'])
            != (child['plan'], trigger, expected_scope, PREFIX + child['operation'], occurrence)
            or (provider['child_authorization_id'], provider['binding_hash']) != (expected_grant, owner_scope)):
        raise WorkerError('authorization_scope')
    if (run['status'], run['external_pending']) not in {('needs_reconciliation', 1), (CLOSED, 0)}:
        raise WorkerError('unsafe_resume')
    if (worker._governed(con) or not run['ended_at'] or not run['receipt_json']
            or run['lease_token'] is not None or run['lease_until'] is not None or provider['result_json'] is not None
            or con.execute('SELECT 1 FROM worker_steps WHERE run_id=?', (execution,)).fetchone()):
        raise WorkerError('unsafe_resume')
    usage = con.execute('SELECT * FROM provider_usage WHERE run_id=? ORDER BY id', (execution,)).fetchall()
    calls = con.execute('SELECT * FROM worker_provider_calls WHERE run_id=? ORDER BY usage_id', (execution,)).fetchall()
    if len(usage)!=len(calls) or not 1<=len(calls)<=5:
        raise WorkerError('unsafe_resume')
    before = _request_prefix(calls, allow_metadata_retry='delegation' in draft)
    for reservation, call in zip(usage, calls, strict=True):
        if ((reservation['id'], reservation['provider'], reservation['operation'], reservation['status'], reservation['cost_microusd'])
             != (call['usage_id'], 'sg_acra', 'acra_' + call['operation'], call['status'], 0)
                or not reservation['scheduled_at'] or call['child_authorization_id']!=expected_grant):
            raise WorkerError('unsafe_resume')
    if calls[-1]['response_bytes'] != 0:
        raise WorkerError('unsafe_resume')
    protocol, failure = _protocol_evidence(seal, execution, provider, calls, before,
        dict(approved_owner_scope=owner_scope, mode=MODE, synthetic=False, execution_id=execution,
             dataset_id=selection.dataset.dataset_id, plan_id=child['plan'], worker_scope=expected_scope,
             authorization_id=run['authorization_id'], operation_id=child['operation'],
             rights_revision=child['rights_revision'], worker_authority=worker.authority_id))
    revision = fingerprint(dict(scope=owner_scope, usage=[dict(row) for row in usage],
                                calls=[dict(row) for row in calls], protocol=protocol,
                                receipt=run['receipt_json'], ended_at=run['ended_at']))
    return dict(batch_id=draft['batch_id'], execution_id=execution, shard=selection.dataset.shard,
                state=run['status'], revision=revision, outcome='UNKNOWN', failure=failure,
                reservations=len(usage), settled=sum(row['acknowledged'] for row in calls))


def preview_closure(registry, worker, batch_id, execution_id):
    """Read the exact target and expose only a sanitized revision and attempt counts."""
    with registry.management.connect() as management_con, worker.store.connect() as worker_con:
        draft, child, _, seal = _target(registry, worker, management_con, batch_id, execution_id)
        return _inspect(worker, worker_con, draft, child, seal)


def close_unresolved(registry, worker, actor, operation, batch_id, execution_id, revision, *, verify_owner):
    """Journal approval first, then apply the same operation in the Worker authority."""
    management = registry.management
    payload = dict(batch_id=batch_id, execution_id=execution_id, revision=revision)

    def approve(con, _):
        registry._verified(con, actor, verify_owner)
        draft, child, owner, seal = _target(registry, worker, con, batch_id, execution_id)
        if owner != actor.employee_id:
            raise WorkerError('authorization_scope')
        with worker.store.connect() as worker_con:
            before = _inspect(worker, worker_con, draft, child, seal)
        if before['state'] != 'needs_reconciliation':
            raise WorkerError('unsafe_resume')
        if before['revision'] != revision:
            raise WorkerError('revision_conflict')
        for event in ('UPDATE', 'DELETE'):
            con.execute(f"""CREATE TRIGGER IF NOT EXISTS acra_closure_no_{event.lower()} BEFORE {event} ON objects
                WHEN OLD.kind='{KIND}' BEGIN SELECT RAISE(ABORT,'immutable ACRA unresolved closure'); END""")
        decision = management._insert(con, KIND, actor.employee_id, payload, operation)
        return dict(payload, id=decision['id'])

    with management.connect() as con:
        registry._verified(con, actor, verify_owner)
    management._command(actor, operation, None, ACTION, None, payload, approve, admin=True)
    # The existing Management lock keeps Owner revocation out of the apply
    # window. A crash between stores leaves a replayable, approved operation.
    with management.connect(True) as con, worker.store.queue_write('control') as worker_con:
        registry._verified(con, actor, verify_owner)
        approval, approved_by = _verified_decision(con, management, KIND, operation, ACTION)
        draft, child, batch_owner, seal = _target(registry, worker, con, batch_id, execution_id)
        if approval != payload or approved_by != actor.employee_id or batch_owner != actor.employee_id:
            raise WorkerError('authorization_scope')
        current = _inspect(worker, worker_con, draft, child, seal)
        if current['revision'] != revision:
            raise WorkerError('revision_conflict')
        known = worker_con.execute("""SELECT actor,command,target_id,payload_hash,result_json
            FROM worker_commands WHERE operation_id=?""", (operation,)).fetchone()
        binding = (actor.employee_id, ACTION, execution_id, fingerprint(payload))
        result = dict(current, state=CLOSED, operation_id=operation)
        if known:
            if tuple(known) != (*binding, json.dumps(result, sort_keys=True)) or current['state'] != CLOSED:
                raise WorkerError('operation_conflict')
            return result
        if current['state'] != 'needs_reconciliation':
            raise WorkerError('unsafe_resume')
        registry._verified(con, actor, verify_owner)
        now = worker.clock().isoformat()
        worker_con.execute('UPDATE worker_runs SET status=?,external_pending=0 WHERE id=?', (CLOSED, execution_id))
        worker_con.execute('INSERT INTO worker_events(run_id,code,created_at) VALUES(?,?,?)', (execution_id, CLOSED, now))
        worker_con.execute('INSERT INTO worker_commands VALUES(?,?,?,?,?,?,?)',
                           (operation, *binding, json.dumps(result, sort_keys=True), now))
        return result
