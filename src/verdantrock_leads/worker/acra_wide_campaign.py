"""Owner-reviewed, resumable intake of each admitted ACRA shard once."""

from copy import copy
from datetime import datetime, timedelta
from hashlib import sha256
import json

import psutil

from ..b2b_sources.acra.collection_plan import INDUSTRIES, SHARDS, IndustryQuery
from ..b2b_sources.acra.rights_revisions import RightsError
from ..b2b_sources.acra.wide_projection import WideDatasetSchema, WideProjectionScope
from ..lead_collection.contracts import fingerprint, stable_id
from . import acra_wide_projection as wide
from .acra_quota import AcraCQuota, require_source_available
from .collection_live import _verified_decision, approve_collection_rights, collection_terms, policy, standing_datasets
from .contracts import WorkerError
from .observed_live import unfinished_execution
from .runtime import Worker


KIND = 'acra_wide_campaign_revision'
ACTION = 'acra_wide_campaign_review'
REVOCATION = 'acra_wide_campaign_revocation'
REVOKE_ACTION = 'acra_wide_campaign_revoke'
LIFETIME = timedelta(days=30)
DAILY_REQUESTS = 30


def measurement_scope(shard):
    dataset = next((row for row in standing_datasets() if row.shard == shard), None)
    if dataset is None:
        raise WorkerError('authorization_scope')
    queries = tuple(IndustryQuery(code=code, side=side) for code in INDUSTRIES for side in ('primary', 'secondary'))
    return WideProjectionScope(schema_profile=WideDatasetSchema(dataset=dataset), queries=queries,
        maximum_bytes=64 * 1024 * 1024, maximum_scanned_rows=500_000, maximum_matching_rows=5_000)


def _target(service, registry):
    if (service.authority_id != registry.binding['worker_authority']
            or service.path != registry.management.path.parent / 'worker.sqlite3'
            or service.collection_only or service.execution_fence is not None):
        raise WorkerError('authorization_scope')


def _inputs():
    return {name: sha256((wide.CONFIG / name).read_bytes()).hexdigest()
            for name in ('acra_batch.yaml', 'acra_batch_catalog.yaml', 'acra_automation_admission.yaml')}


def _accepted_b(service, registry):
    """Prove the accepted historical B receipt before excluding it from the queue."""
    selected = measurement_scope('B')
    with service.store.connect() as con:
        rows = con.execute('''SELECT r.id,r.authorization_id,r.status,p.result_json FROM worker_runs r
            JOIN worker_steps s ON s.run_id=r.id AND s.step_key=?
            JOIN worker_provider_runs p ON p.run_id=r.id
            WHERE r.authorization_id LIKE ? AND r.status IN ('completed','partial')
            AND r.external_pending=0 ORDER BY r.ended_at DESC''', (wide.CANDIDATE_PROOF, wide.PREFIX + '%')).fetchall()
    with registry.management.connect() as con:
        for row in rows:
            operation = row['authorization_id'].removeprefix(wide.PREFIX)
            if not con.execute('SELECT 1 FROM objects WHERE kind=? AND natural_key=?', (wide.KIND, operation)).fetchone():
                continue
            value, _, _ = wide.stored_decision(registry, con, operation)
            scope = WideProjectionScope.model_validate(value['scope'])
            if (value['candidate_writes'] and scope.schema_profile.dataset == selected.schema_profile.dataset
                    and {query.key for query in scope.queries} == {query.key for query in selected.queries}):
                proof = wide.candidate_result_proof(service, registry, row['id'])
                if proof:
                    facts = json.loads(row['result_json']) if row['result_json'] else {}
                    accounting = service.provider_status(row['id'])
                    return dict(execution_id=row['id'], original_status=row['status'],
                                requests=accounting['canonical_reservations'], records=facts.get('records_scanned'),
                                matches=facts.get('distinct_matching_uen_count'), **proof)
    raise WorkerError('authorization_missing')


def current(registry, *, con=None):
    if con is None:
        with registry.management.connect() as db:
            return current(registry, con=db)
    row = con.execute('SELECT natural_key FROM objects WHERE kind=? ORDER BY rowid DESC LIMIT 1', (KIND,)).fetchone()
    return _verified_decision(con, registry.management, KIND, row[0], ACTION) if row else (None, None)


def _revoked(registry, con, identity):
    row = con.execute('''SELECT natural_key FROM objects WHERE kind=? AND json_extract(value,'$.campaign_id')=?
        ORDER BY rowid DESC LIMIT 1''', (REVOCATION, identity)).fetchone()
    return bool(row and _verified_decision(con, registry.management, REVOCATION, row[0], REVOKE_ACTION)[0])


def child_decision(registry, con, operation, *, active):
    row = con.execute('''SELECT o.natural_key FROM objects o, json_each(o.value,'$.children') item
        WHERE o.kind=? AND json_extract(item.value,'$.decision.operation_id')=?''', (KIND, operation)).fetchall()
    if len(row) != 1:
        raise WorkerError('authorization_scope' if row else 'authorization_missing')
    grant, owner = _verified_decision(con, registry.management, KIND, row[0][0], ACTION)
    child = next(item for item in grant['children'] if item['decision']['operation_id'] == operation)
    if (grant['binding'] != registry.binding or child['shard'] == 'B'
            or child['decision']['campaign_id'] != grant['campaign_id']
            or operation != stable_id(KIND, grant['campaign_id'], child['shard'])):
        raise WorkerError('authorization_scope')
    if active:
        if _revoked(registry, con, grant['campaign_id']):
            raise WorkerError('authorization_revoked')
        if grant['input_sha256'] != _inputs():
            raise WorkerError('configuration_changed')
    return child['decision'], owner, LIFETIME


def _persist(registry, actor, operation, kind, action, value, verify_owner, prepare):
    def save(con, _):
        registry._verified(con, actor, verify_owner)
        prepare(con)
        for event in ('UPDATE', 'DELETE'):
            con.execute(f"""CREATE TRIGGER IF NOT EXISTS acra_wide_campaign_no_{event.lower()} BEFORE {event} ON objects
                WHEN OLD.kind IN ('{KIND}','{REVOCATION}') BEGIN SELECT RAISE(ABORT,'immutable ACRA wide campaign'); END""")
        saved = registry.management._insert(con, kind, actor.employee_id, value, operation)
        return {'id': saved['id'], **value}

    return registry.management._command(actor, operation, None, action, None, value, save, admin=True)


def _rights_expansion(registry, scopes):
    groups = {}
    revisions = {}
    for scope in scopes:
        dataset = scope.schema_profile.dataset
        dataset_registry = registry.for_dataset(dataset)
        try:
            prior = dataset_registry.require()
        except RightsError:
            with registry.management.connect() as con:
                if dataset_registry._latest(con):
                    raise WorkerError('source_rights') from None
            prior = None
        revisions[dataset.dataset_id] = prior.revision_id if prior else None
        if prior and all(prior.permits(query) for query in scope.queries):
            continue
        terms = prior.terms if prior else collection_terms()
        groups.setdefault(terms.model_dump_json(), (terms, [], {}))
        _, datasets, queries = groups[terms.model_dump_json()]
        datasets.append(dataset)
        queries[dataset.dataset_id] = scope.queries
    return revisions, list(groups.values())


def _review_inputs(service, registry):
    _target(service, registry)
    if policy(registry) != DAILY_REQUESTS:
        raise WorkerError('request_budget')
    inputs = _inputs()
    scopes = [measurement_scope(shard) for shard in SHARDS if shard != 'B']
    completed_b = _accepted_b(service, registry)
    target = wide.candidate_target(registry).value
    revisions, groups = _rights_expansion(registry, scopes)
    intent = fingerprint(dict(inputs=inputs, rights=revisions, completed_b=completed_b, target=target, daily=DAILY_REQUESTS,
                              scopes=[scope.review_preview()['scope_sha256'] for scope in scopes]))
    return intent, inputs, scopes, completed_b, target, groups


def review_intent(service, registry):
    return _review_inputs(service, registry)[0]


def review(service, registry, actor, operation, *, verify_owner, expected_intent=None):
    """Persist one finite queue behind the native session and append-only rights."""
    _target(service, registry)
    operation = wide._canonical_operation(operation)
    prior, approver = current(registry)
    if prior:
        if prior['campaign_id'] != operation or approver != actor.employee_id:
            raise WorkerError('operation_conflict')
        with registry.management.connect() as con:
            registry._verified(con, actor, verify_owner)
        return status(service, registry)
    intent, inputs, scopes, completed_b, target, groups = _review_inputs(service, registry)
    if expected_intent is not None and intent != expected_intent:
        raise WorkerError('revision_conflict')
    now = registry.clock()
    for terms, datasets, queries in groups:
        approve_collection_rights(registry, actor, stable_id(KIND, operation, terms.model_dump_json()), terms,
            tuple(datasets), verify_owner=verify_owner, standing_scope=True, queries_by_dataset=queries)
    children = []
    for scope in scopes:
        rights = wide._rights(registry, scope)
        bound = wide.candidate_scope(registry, scope, rights, None, target=target)
        end = min(now + LIFETIME, datetime.fromisoformat(bound['content_until']))
        if now + timedelta(seconds=wide.execution_timeout(scope)) >= end:
            raise WorkerError('authorization_expired')
        shard = scope.schema_profile.dataset.shard
        child_id = stable_id(KIND, operation, shard)
        decision = wide.decision_payload(registry, child_id, scope, rights, now, end, DAILY_REQUESTS,
                                         candidate_writes=True, candidate_bound=bound)
        decision['campaign_id'] = operation
        children.append(dict(shard=shard, decision=decision))
    deadline = min(datetime.fromisoformat(item['decision']['valid_until']) for item in children)
    for child in children:
        child['decision']['valid_until'] = deadline.isoformat()
    value = dict(campaign_id=operation, binding=registry.binding, input_sha256=inputs, previously_committed_b=completed_b,
                 review_intent_sha256=intent,
                 valid_until=deadline.isoformat(), children=children)

    def prepare(con):
        if current(registry, con=con)[0] is not None:
            raise WorkerError('operation_conflict')
        if policy(registry, con=con) != DAILY_REQUESTS:
            raise WorkerError('request_budget')
        if _inputs() != inputs:
            raise WorkerError('configuration_changed')

    _persist(registry, actor, operation, KIND, ACTION, value, verify_owner, prepare)
    return status(service, registry)


def revoke(registry, actor, operation, *, verify_owner):
    """Stop future sends while preserving the original queue and request history."""
    operation = wide._canonical_operation(operation)
    grant, owner = current(registry)
    if not grant or owner != actor.employee_id:
        raise WorkerError('authorization_scope')
    value = dict(campaign_id=grant['campaign_id'], binding=registry.binding, revoked=True)
    return _persist(registry, actor, operation, REVOCATION, REVOKE_ACTION, value, verify_owner, lambda _: None)


def _child_status(con, service, item):
    decision = item['decision']
    execution = wide.execution_id(service.authority_id, decision['operation_id'])
    row = con.execute('''SELECT r.status,r.error_code,r.external_pending,r.started_at,r.lease_until,p.result_json,p.last_error,
        p.binding_hash,r.authorization_id,(SELECT count(*) FROM provider_usage u WHERE u.run_id=r.id) AS requests
        FROM worker_runs r LEFT JOIN worker_provider_runs p ON p.run_id=r.id WHERE r.id=?''', (execution,)).fetchone()
    if row and (row['binding_hash'] != fingerprint(decision) or row['authorization_id'] != wide.PREFIX + decision['operation_id']):
        raise WorkerError('authorization_scope')
    result = json.loads(row['result_json']) if row and row['result_json'] else {}
    state = 'queued' if row is None else 'needs_reconciliation' if row['external_pending'] else row['status']
    if row and row['status'] == 'running' and row['lease_until'] > service.clock().timestamp():
        state = 'running'
    return dict(shard=item['shard'], execution_id=execution, state=state,
        error=(row['last_error'] or row['error_code']) if row else None,
        staged=row is not None, started=bool(row and row['started_at']),
        requests=row['requests'] if row else 0,
        records=result.get('records_scanned'), matches=result.get('distinct_matching_uen_count'),
        completeness=result.get('source_completeness', 'UNKNOWN' if row else None),
        committed_candidates=result.get('committed_candidates'), candidate_receipt_id=result.get('candidate_receipt_id'))


def status(service, registry):
    """Read the signed queue, current UTC usage and measured candidate evidence."""
    _target(service, registry)
    now = service.clock()
    with registry.management.connect() as con:
        grant, _ = current(registry, con=con)
        if grant and grant['binding'] != registry.binding:
            raise WorkerError('authorization_scope')
        revoked = bool(grant and _revoked(registry, con, grant['campaign_id']))
        maximum = policy(registry, con=con)
    with service.store.connect() as con:
        used, reset = AcraCQuota(maximum).day_usage(con, now)
        budget = dict(daily_requests=maximum, used_requests=used, reset_at=reset.isoformat())
        if not grant:
            return dict(state='authorization_missing', total_shards=len(SHARDS), pending_shards=None, shards=[], **budget)
        children = [_child_status(con, service, item) for item in grant['children']]
        pending = unfinished_execution(con)
        try:
            if service._governed(con):
                raise WorkerError('real_network_disabled')
            require_source_available(con, now)
            service._emergency_gate(con, 'sg_acra')
            hold = None
        except WorkerError as error:
            hold = error.code
    records = {item['shard']:item for item in children}
    records['B'] = dict(shard='B', state='previously_committed', completeness='UNKNOWN', **grant['previously_committed_b'])
    remaining = [child for child in children if child['state'] == 'queued']
    state = 'queued'
    if any(child['state'] == 'running' for child in children):
        state = 'running'
    elif any(child['state'] == 'needs_reconciliation' for child in children):
        state = 'needs_reconciliation'
    elif revoked:
        state = 'revoked'
    elif not remaining:
        state = ('completed' if all(child['candidate_receipt_id'] and child['state'] in {'completed', 'partial'}
                                    for child in children) else 'completed_with_errors')
    elif hold:
        state = hold
    elif pending and pending[0] != remaining[0]['execution_id']:
        state = 'blocked_by_pending_execution'
    else:
        next_child = next(item for item in grant['children'] if item['shard'] == remaining[0]['shard'])
        decision = next_child['decision']
        scope = WideProjectionScope.model_validate(decision['scope'])
        try:
            latest_end = now + timedelta(seconds=wide.execution_timeout(scope))
            if latest_end >= datetime.fromisoformat(grant['valid_until']):
                raise WorkerError('authorization_expired')
            wide.require_decision(registry, scope, decision['operation_id'])
        except WorkerError as error:
            state = error.code
        else:
            if used + wide.MAX_REQUESTS > maximum or latest_end >= reset:
                state = 'waiting_budget'
    return dict(state=state, campaign_id=grant['campaign_id'], total_shards=len(SHARDS), pending_shards=len(remaining),
                valid_until=grant['valid_until'], shards=[records[shard] for shard in SHARDS], **budget)


def _recover_expired_lease(service, registry, grant):
    if grant['binding'] != registry.binding:
        raise WorkerError('authorization_scope')
    attempts = {wide.execution_id(service.authority_id, decision['operation_id']):decision
                for decision in (item['decision'] for item in grant['children'])}
    with service.store.queue_write('recover') as con:
        placeholders = ','.join('?' for _ in attempts)
        rows = con.execute(f"""SELECT * FROM worker_runs WHERE ((status='running' AND lease_until<=?)
            OR (status='queued' AND started_at IS NOT NULL)) AND id IN ({placeholders})""",
            (service.clock().timestamp(), *attempts)).fetchall()
        for row in rows:
            decision = attempts[row['id']]
            bound = con.execute('SELECT child_authorization_id,binding_hash FROM worker_provider_runs WHERE run_id=?',
                                (row['id'],)).fetchone()
            if (not bound or tuple(bound) != (wide.PREFIX + decision['operation_id'], fingerprint(decision))
                    or row['authorization_id'] != bound['child_authorization_id']):
                raise WorkerError('authorization_scope')
            reserved = con.execute("SELECT 1 FROM provider_usage WHERE run_id=? AND status IN ('reserved','UNKNOWN')",
                                   (row['id'],)).fetchone()
            terminal = 'needs_reconciliation' if row['external_pending'] or reserved else 'failed'
            service._terminal(con, row, terminal, 'unsafe_resume' if terminal == 'needs_reconciliation' else 'interrupted',
                              verified_real=True)


def dispatch_once(service, registry, *, stop_event=None, allow_dispatch=None):
    """Restore a queued child after restart or stage the next child under the same ledger."""
    _target(service, registry)
    grant, _ = current(registry)
    if (not grant or stop_event is not None and stop_event.is_set()
            or allow_dispatch is not None and not allow_dispatch()):
        return status(service, registry)
    _recover_expired_lease(service, registry, grant)
    progress = status(service, registry)
    if progress['state'] != 'queued':
        return progress
    shard = next(child['shard'] for child in progress['shards'] if child['state'] == 'queued')
    item = next(child for child in grant['children'] if child['shard'] == shard)
    decision = item['decision']
    scope = WideProjectionScope.model_validate(decision['scope'])
    if psutil.virtual_memory().available < 4 * scope.maximum_bytes:
        return {**progress, 'state': 'resource_limit'}
    runner = copy(service)
    execution = wide.stage_wide_projection(runner, registry, scope, decision['operation_id'], restore_queued=True)
    if ((stop_event is None or not stop_event.is_set())
            and (allow_dispatch is None or allow_dispatch())):
        # The scheduler may stop between children. A leased request sequence settles its own ledger.
        Worker(runner, lease_seconds=90).run_once(execution_id=execution)
    return status(service, registry)
