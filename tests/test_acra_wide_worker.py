from uuid import uuid4

import pytest

from test_acra_c_rights_revisions import registry, workspace
from test_acra_c_observed_live_bridge import bridge
from test_acra_wide_projection import scope


def test_wide_review_is_distinct_from_existing_exact_rights(registry, scope):
    from verdantrock_leads.worker import acra_wide_projection
    from verdantrock_leads.worker.collection_live import approve_collection_rights, collection_terms, pilot_datasets
    from verdantrock_leads.worker.contracts import WorkerError

    rights, _, owner, _, actor, _ = registry
    verify = lambda con: owner._current(con)
    original = approve_collection_rights(rights, actor, str(uuid4()), collection_terms(), pilot_datasets(), verify_owner=verify)
    operation = str(uuid4())
    with pytest.raises(WorkerError, match='authorization_missing'):
        acra_wide_projection.require_decision(rights, scope, operation)

    decision = acra_wide_projection.review(rights, actor, operation, scope, verify_owner=verify)
    saved, approver = acra_wide_projection.require_decision(rights, scope, operation)
    assert decision == saved
    assert approver == actor.employee_id
    assert not saved['retain_nonmatching_rows'] and not saved['candidate_writes']
    assert rights.for_dataset(scope.schema_profile.dataset).require().revision_id == original['revisions'][-1]['revision_id']

    modified = scope.model_copy(update={'maximum_bytes': scope.maximum_bytes + 1})
    with pytest.raises(WorkerError, match='authorization_scope'):
        acra_wide_projection.require_decision(rights, modified, operation)


def test_native_measurement_scope_uses_reviewed_shard_and_all_target_industries():
    from dev_acra_wide_review import measurement_scope
    from verdantrock_leads.b2b_sources.acra.collection_plan import INDUSTRIES
    from verdantrock_leads.b2b_sources.acra.pinned_csv import COLUMNS
    from verdantrock_leads.worker.contracts import WorkerError

    selected = measurement_scope('B')
    assert selected.schema_profile.dataset.shard == 'B'
    assert selected.schema_profile.columns == COLUMNS
    assert (selected.maximum_bytes, selected.maximum_scanned_rows, selected.maximum_matching_rows) == (
        64 * 1024 * 1024, 500_000, 5_000)
    assert {(query.code, query.side) for query in selected.queries} == {
        (code, side) for code in INDUSTRIES for side in ('primary', 'secondary')}
    assert {rule['columnName'] for rule in selected.review_preview()['request_body']['filters']} == {
        'entity_type_description', 'entity_status_description'}
    with pytest.raises(WorkerError, match='authorization_scope'):
        measurement_scope('not-a-shard')


def test_wide_campaign_signs_one_durable_child_per_remaining_admitted_shard(registry, monkeypatch):
    from verdantrock_leads.worker import acra_wide_background as background
    from verdantrock_leads.worker import acra_wide_campaign as campaign
    from verdantrock_leads.worker import acra_wide_projection as wide
    from verdantrock_leads.worker.collection_live import append_policy
    from verdantrock_leads.worker.contracts import WorkerError
    from verdantrock_leads.worker.service import WorkerService

    original, _, owner, _, actor, clock = registry
    service = WorkerService.create(original.management.path.parent / 'worker.sqlite3', clock=lambda: clock[0])
    original.binding['worker_authority'] = service.authority_id
    verify = lambda con: owner._current(con)
    append_policy(original, actor, str(uuid4()), verify_owner=verify, maximum=30)
    monkeypatch.setattr(wide, 'candidate_target', lambda _: type('Seal', (), {'value': {'fixture': True}})())
    accepted_b = {'execution_id': str(uuid4()), 'candidate_receipt_id': 'b-receipt'}
    monkeypatch.setattr(campaign, '_accepted_b', lambda *_: accepted_b)

    operation = str(uuid4())
    campaign.review(service, original, actor, operation, verify_owner=verify)
    reopened = WorkerService(service.path, clock=service.clock)
    status = campaign.status(reopened, original)
    assert status['state'] == 'queued' and status['campaign_id'] == operation
    assert status['total_shards'] == 27 and status['pending_shards'] == 26
    assert next(child for child in status['shards'] if child['shard'] == 'B')['state'] == 'previously_committed'
    assert len({child['execution_id'] for child in status['shards']}) == 27
    grant, _ = campaign.current(original)
    child = next(child for child in grant['children'] if child['shard'] == 'D')
    scope = campaign.measurement_scope('D')
    decision, _ = wide.require_decision(original, scope, child['decision']['operation_id'])
    assert decision['candidate_writes'] is True and decision['daily_requests'] == 30
    with pytest.raises(WorkerError, match='authorization_scope'):
        wide.require_decision(original, campaign.measurement_scope('A'), child['decision']['operation_id'])
    assert not background.enabled(original, operation)
    with pytest.raises(WorkerError, match='authorization_scope'):
        background.configure(original, actor, uuid4(), str(uuid4()), True, verify_owner=verify)
    background.configure(original, actor, uuid4(), operation, True, verify_owner=verify)
    assert background.enabled(original, operation) and not background.enabled(original, str(uuid4()))
    background.configure(original, actor, uuid4(), operation, False, verify_owner=verify)
    assert not background.enabled(original, operation)
    background.configure(original, actor, uuid4(), operation, True, verify_owner=verify)
    assert campaign.current(original)[0] == grant
    assert campaign.status(reopened, original)['used_requests'] == 0
    campaign.revoke(original, actor, str(uuid4()), verify_owner=verify)
    assert campaign.status(reopened, original)['state'] == 'revoked'
    assert not background.enabled(original, operation)
    with pytest.raises(WorkerError, match='authorization_revoked'):
        wide.require_decision(original, scope, child['decision']['operation_id'])


def test_native_cancel_keeps_wide_decision_and_ledger_empty(registry, monkeypatch):
    from contextlib import nullcontext
    from types import SimpleNamespace

    import dev_acra_wide_review as native
    from verdantrock_leads.b2b_sources.acra.rights_revisions import RightsRegistry
    from verdantrock_leads.worker.collection_live import approve_collection_rights, collection_terms
    from verdantrock_leads.worker.service import WorkerService

    original, _, owner, _, actor, clock = registry
    clock[0] = clock[0].replace(hour=12, minute=0, second=0, microsecond=0)
    directory = original.management.path.parent
    service = WorkerService.create(directory / 'worker.sqlite3', clock=lambda: clock[0])
    rights = RightsRegistry(original.management, {**original.binding, 'worker_authority': service.authority_id}, clock=service.clock)
    dataset = native.measurement_scope('B').schema_profile.dataset
    approve_collection_rights(rights, actor, str(uuid4()), collection_terms(), [dataset],
        standing_scope=True, verify_owner=lambda con: owner._current(con))
    with original.management.connect() as con:
        employee = original.management.get(actor.employee_id, con=con)
    monkeypatch.setattr(native, '_targets', lambda *_: (owner, {}, rights, service))
    monkeypatch.setattr(owner, 'require_existing', lambda _: employee)
    monkeypatch.setattr(native, 'idle_or_safe_start', lambda *_: nullcontext())
    monkeypatch.setattr(native.psutil, 'virtual_memory', lambda: SimpleNamespace(available=10**9))
    monkeypatch.setattr(native.wide, 'candidate_target', lambda *_: None)

    def reject(_, message, title, flags):
        assert all(word in message for word in ('B 分片', '隔离候选库', '原 CSV、非命中行和隔离行不留存', '0/6'))
        assert title == 'ACRA · B 分片宽投影候选采集' and flags == 0x124
        return 7

    assert native.native_wide_measurement(directory, {}, str(uuid4()), 'B', reject) == {'state': 'cancelled'}
    with original.management.connect() as con:
        assert not con.execute('SELECT 1 FROM objects WHERE kind=?', (native.wide.KIND,)).fetchone()
    with service.store.connect() as con:
        assert not con.execute('SELECT 1 FROM provider_usage').fetchone()
        assert not con.execute('SELECT 1 FROM worker_runs').fetchone()


@pytest.mark.parametrize(('interrupt','documented','writes'), [
    (False, False, None), (True, False, None), ('metadata', False, None), (False, True, None),
    (False, True, 'partial'), (False, True, 'zero'), (False, True, 'unstable'), (True, True, 'interrupted'),
    (False, True, 'campaign'),
    (False, True, 'blocked_retry'), (True, True, 'closed_retry'),
])
def test_wide_directed_worker_reserves_shared_quota_and_persists_fingerprints(registry, scope, monkeypatch, request,
                                                                           interrupt, documented, writes):
    from contextlib import contextmanager, nullcontext
    from datetime import timedelta
    from io import BytesIO
    import json
    from types import SimpleNamespace

    import requests

    from test_acra_collection import shard_fixture
    from test_acra_wide_projection import company, make_csv
    import dev_acra_wide_review as native
    from dev_acra_wide_review import measurement_scope
    from verdantrock_leads.api.auth import Principal
    from verdantrock_leads.b2b_sources.acra.isolated_candidates import CandidateStore
    from verdantrock_leads.b2b_sources.acra.rights_revisions import RightsRegistry
    from verdantrock_leads.worker import acra_wide_campaign, acra_wide_projection
    from verdantrock_leads.worker.collection_live import append_policy, approve_collection_rights, collection_terms, pilot_datasets
    from verdantrock_leads.worker.contracts import WorkerError
    from verdantrock_leads.worker.runtime import ExecutionContext, Worker
    from verdantrock_leads.worker.service import WorkerService

    campaign_run = writes in {'campaign', 'blocked_retry', 'closed_retry'}
    original, _, owner, _, actor, clock = registry
    clock[0] = clock[0].replace(hour=12, minute=0, second=0, microsecond=0)
    service = WorkerService.create(original.management.path.parent / 'worker.sqlite3', clock=lambda: clock[0])
    rights = RightsRegistry(original.management, {**original.binding, 'worker_authority': service.authority_id}, clock=service.clock)
    verify = lambda con: owner._current(con)
    if writes:
        service, _, target, rights, _, existing, *_ = request.getfixturevalue('bridge')
        clock = [service.clock().replace(hour=12, minute=0, second=0, microsecond=0)]
        if campaign_run:
            clock[0] += timedelta(days=1)
        service.clock = rights.clock = lambda: clock[0]
        actor = Principal(employee_id=existing.employee, role='admin', countries=['SG'])
        verify = lambda con: rights.management.get(actor.employee_id, con=con)
    if documented:
        scope = scope.model_copy(update={'schema_profile': measurement_scope('B').schema_profile})
        if writes == 'partial':
            scope = measurement_scope('B')
        datasets = [scope.schema_profile.dataset]
    else:
        datasets = pilot_datasets()
    approve_collection_rights(rights, actor, str(uuid4()), collection_terms(), datasets,
                              standing_scope=documented, verify_owner=verify)
    operation = str(uuid4())
    if campaign_run:
        append_policy(rights, actor, str(uuid4()), verify_owner=verify, maximum=30)
        monkeypatch.setattr(acra_wide_campaign, '_accepted_b', lambda *_: {
            'execution_id': str(uuid4()), 'candidate_receipt_id': 'original-b-receipt'})
        acra_wide_campaign.review(service, rights, actor, operation, verify_owner=verify)
        grant, _ = acra_wide_campaign.current(rights)
        first = grant['children'][0]
        assert first['shard'] == 'A'
        scope = measurement_scope(first['shard'])
        operation = first['decision']['operation_id']
    else:
        with pytest.raises(WorkerError, match='authorization_missing'):
            acra_wide_projection.stage_wide_projection(service, rights, scope, operation)
        candidate_deadline = None
        if writes:
            with pytest.raises(WorkerError, match='source_rights'):
                acra_wide_projection.review(rights, actor, operation, scope, verify_owner=verify, candidate_writes=True)
            dataset = scope.schema_profile.dataset
            candidate_deadline = clock[0] + timedelta(days=1)
            approve_collection_rights(rights, actor, str(uuid4()), collection_terms(), datasets, verify_owner=verify,
                standing_scope=True, queries_by_dataset={dataset.dataset_id:scope.queries})
        acra_wide_projection.review(rights, actor, operation, scope, verify_owner=verify, candidate_writes=bool(writes),
                                   candidate_content_deadline=candidate_deadline)

    metadata = shard_fixture(scope.schema_profile.dataset, variation=not documented)[1]
    if documented:
        fields = metadata['data']['columnMetadata']['metaMapping']
        for name in scope.schema_profile.columns:
            fields[name]['dataType'] = {'uen': 'Text (UEN)', 'registration_incorporation_date': 'Date (YYYY-MM-DD)'}.get(name, 'Text')
    document = json.dumps(metadata).encode()
    if writes == 'unstable':
        metadata['data']['lastUpdatedAt'] = '2026-02-02T01:00:00.000Z'
    after_document = json.dumps(metadata).encode()
    match = company()
    match[6] = 'Manufacture of ready-mix concrete'
    match[8] = 'Production of pre-cast components'
    rows = [match, company(2, primary='99999' if writes == 'partial' else '41001', secondary='N.A.')]
    if documented and writes != 'zero':
        discarded = company(3, primary='23951', secondary='N.A.')
        discarded[8] = 'UNVERIFIED SECONDARY DESCRIPTION'
        rows.append(discarded)
    if writes == 'zero':
        rows = rows[1:]
    if writes == 'partial':
        rows.append(company(4, primary='3951'))
        rows.extend([company(number)[0], *match[1:]] for number in range(5, 29))

        original_connect = CandidateStore.connect

        @contextmanager
        def small_write_cache(store, **options):
            with original_connect(store, **options) as connection:
                if options.get('write'):
                    assert connection.execute('PRAGMA journal_mode').fetchone()[0] == 'delete'
                    connection.execute('PRAGMA cache_size=6')
                yield connection

        monkeypatch.setattr(CandidateStore, 'connect', small_write_cache)
    raw = make_csv(scope, *rows)
    private_url = 'https://data.gov.sg/file.csv?temporary=sensitive-fixture'
    responses = [
        (200, 'application/json', document),
        (201, 'application/json', b'{"code":0,"data":{"message":"started"}}'),
        (201, 'application/json', json.dumps({'code':0,'data':{'status':'SUCCESS','url':private_url}}).encode()),
        (200, 'text/csv', raw),
        (200, 'application/json', after_document),
    ]
    fixtures = iter(responses)
    sent = []

    class Interrupted:
        def read(self, _):
            raise TimeoutError('private fixture exception')

    @contextmanager
    def exchange(session, method, url, **options):
        assert method == 'GET' and not session.trust_env and not options['allow_redirects'] and options['verify']
        assert options['timeout'] == (10, 45 if url == private_url else 20)
        assert options['json'] == scope.review_preview()['request_body'] if url.endswith('-download') else options['json'] is None
        with service.store.connect() as con:
            assert con.execute("SELECT count(*) FROM worker_provider_calls WHERE status='sending'").fetchone()[0] == 1
        sent.append(url)
        if interrupt == 'metadata':
            raise requests.ConnectTimeout('private fixture exception')
        status, media, body = next(fixtures)
        stream = Interrupted() if interrupt and url == private_url else BytesIO(body)
        yield SimpleNamespace(status_code=status, headers={'Content-Type':media}, raw=stream)

    def advance(context, seconds):
        context.service.heartbeat(context.execution_id, context.token)
        clock[0] += timedelta(seconds=seconds + .001)
        context.check()

    monkeypatch.setattr(requests.Session, 'request', exchange)
    monkeypatch.setattr(ExecutionContext, 'delay', advance)
    original_accept = CandidateStore.accept_wide
    if writes == 'blocked_retry':
        def refuse_candidate_write(*_args):
            raise WorkerError('authorization_scope')

        monkeypatch.setattr(CandidateStore, 'accept_wide', refuse_candidate_write)
    execution = acra_wide_projection.stage_wide_projection(service, rights, scope, operation)
    with pytest.raises(WorkerError, match='real_network_disabled'):
        Worker(service).run_once()
    if writes == 'campaign':
        service = WorkerService(service.path, clock=service.clock)
        clock[0] = clock[0].replace(hour=23, minute=58)
        status = acra_wide_campaign.dispatch_once(service, rights)
        assert status['state'] == 'waiting_budget' and not sent
        clock[0] = (clock[0] + timedelta(days=1)).replace(hour=12, minute=0)
        permits = iter((True, False))
        staged = acra_wide_campaign.dispatch_once(service, rights, allow_dispatch=lambda: next(permits))
        assert staged['shards'][0]['execution_id'] == execution
        assert staged['shards'][0]['state'] == 'queued' and not sent and staged['used_requests'] == 0
        status = acra_wide_campaign.dispatch_once(service, rights)
        assert status['state'] == 'queued' and status['pending_shards'] == 25
        assert status['used_requests'] == 5 and status['daily_requests'] == 30
        assert status['shards'][0]['execution_id'] == execution
        assert status['shards'][1]['candidate_receipt_id'] == 'original-b-receipt'
    else:
        assert Worker(service).run_once(execution_id=execution)
    run = service.run(execution)
    with service.store.connect() as con:
        calls = list(con.execute('SELECT u.status,c.acknowledged FROM provider_usage u JOIN worker_provider_calls c ON c.usage_id=u.id WHERE u.run_id=? ORDER BY u.id', (execution,)))
        facts, last_error = con.execute('SELECT result_json,last_error FROM worker_provider_runs WHERE run_id=?', (execution,)).fetchone()
        checkpoints = list(con.execute('SELECT checkpoint_json FROM worker_steps WHERE run_id=? AND step_key LIKE ?', (execution, 'wide-response:%:received')))
    assert all('sensitive-fixture' not in row[0] and 'SYNTHETIC' not in row[0] for row in checkpoints)
    if interrupt == 'metadata':
        assert len(sent) == 1 and run['status'] == 'needs_reconciliation' and run['external_pending']
        assert [tuple(row) for row in calls] == [('UNKNOWN', 0)]
        assert not checkpoints and facts is None and last_error == 'unsafe_resume'
    elif interrupt:
        assert len(sent) == 4 and run['status'] == 'needs_reconciliation' and run['external_pending'], last_error
        assert [tuple(row) for row in calls] == [('ok', 1)] * 3 + [('UNKNOWN', 0)]
        assert facts is None
        assert any(json.loads(row[0])['body_state'] == 'incomplete' for row in checkpoints)
        assert last_error == 'response_read'
        if writes == 'closed_retry':
            child = acra_wide_campaign.status(service, rights)['shards'][0]
            assert child['recovery_action'] == 'reconcile'
    elif writes:
        assert len(sent) == 5 and not run['external_pending'], run
        assert [tuple(row) for row in calls] == [('ok', 1)] * 5
        result = json.loads(facts)
        reopened = CandidateStore(target.path, clock=lambda: clock[0],
            require_revision=lambda revision: rights.for_dataset(scope.schema_profile.dataset).require(revision).revision_id)
        receipt = reopened.receipt(execution)
        if writes == 'unstable':
            assert result['release_state'] != 'identical'
            assert receipt is None and not result['candidate_transaction_committed']
            assert acra_wide_projection.candidate_result_proof(service, rights, execution) is None
        elif writes == 'blocked_retry':
            assert run['status'] == 'blocked' and run['error_code'] == 'authorization_scope'
            assert result['distinct_matching_uen_count'] == 1 and receipt is None
        else:
            expected = 25 if writes == 'partial' else int(writes == 'campaign')
            assert run['status'] == ('partial' if expected else 'completed'), (last_error, run)
            assert result['candidate_receipt_id'] == receipt['receipt_id']
            assert result['committed_candidates'] == receipt['candidate_count'] == expected
            if writes == 'partial':
                assert result['excluded_rows_by_reason']['invalid_primary_ssic_code'] == 1
                assert result['records_scanned'] == len(rows) and result['quarantined_rows'] == 2
            assert service.effects(execution) == expected
            assert result['source_completeness'] == 'UNKNOWN' and result['candidate_transaction_committed']
            assert not receipt['raw_file_retained']
            assert len(reopened.list(shard=scope.schema_profile.dataset.shard, code='43904')['items']) == expected
            assert receipt['source_receipt_id'] == result['source_receipt_id']
            expiry = clock[0] + timedelta(days=30) if writes == 'campaign' else candidate_deadline
            assert receipt['retention']['candidate'].startswith(expiry.date().isoformat())
            if writes == 'partial':
                prior = acra_wide_campaign._accepted_b(service, rights)
                assert prior['execution_id'] == execution and prior['candidate_receipt_id'] == receipt['receipt_id']
                assert prior['original_status'] == 'partial' and prior['requests'] == 5
            if writes == 'campaign':
                with pytest.raises(WorkerError, match='authorization_scope'):
                    native._campaign_retry(service, rights, actor, scope)
                child = next(item for item in grant['children'] if item['shard'] == 'C')
                second = acra_wide_projection.stage_wide_projection(service, rights, measurement_scope('C'),
                                                                  child['decision']['operation_id'])
                assert service.claim('fixture', lease_seconds=5, execution_id=second)
                clock[0] += timedelta(seconds=6)
                cold = WorkerService(service.path, clock=service.clock)
                acra_wide_campaign._recover_expired_lease(cold, rights, grant)
                crashed = cold.run(second)
                assert crashed['status'] == 'failed' and not crashed['receipt']['synthetic']
                assert crashed['receipt']['actual_requests'] == 0
                assert acra_wide_campaign.status(cold, rights)['pending_shards'] == 24
            original_time = clock[0]
            clock[0] += timedelta(minutes=30)
            facts_after_expiry = acra_wide_projection.candidate_result_proof(service, rights, execution)
            assert facts_after_expiry == {key:result[key] for key in facts_after_expiry}
            clock[0] = original_time
    else:
        assert len(sent) == 5 and run['status'] == ('partial' if documented else 'completed') and not run['external_pending'], last_error
        assert [tuple(row) for row in calls] == [('ok', 1)] * 5
        result = json.loads(facts)
        assert result['records_scanned'] == len(rows) and result['distinct_matching_uen_count'] == 1
        assert result['measurement_status'] == ('PARTIAL' if documented else 'MEASURED')
        assert result['excluded_rows_by_reason'] == ({'secondary_description_without_code': 1} if documented else {})
        assert result['quarantined_rows'] == int(documented) and result['duplicate_rows'] == 0
        assert result['records_scanned'] == (result['distinct_matching_uen_count'] + result['quarantined_rows']
                                            + result['duplicate_rows'] + result['non_target_rows'])
        assert result['primary_matched_companies'] == result['secondary_matched_companies'] == 1
        assert result['ssic_reference_version'] == '2025'
        assert result['release_state'] == 'identical' and result['source_completeness'] == 'UNKNOWN'
        assert result['matching_by_industry_any_side'] == {'23951': 1, '43904': 1}
        assert result['full_schema_sha256_before'] == result['full_schema_sha256_after']
        assert result['projected_schema_sha256_before'] == result['projected_schema_sha256_after']
        assert result['elapsed_seconds'] >= 0
        assert result['retained_rows'] == result['committed_candidates'] == 0
    assert len(sent) == len(checkpoints) + int(interrupt == 'metadata')
    with pytest.raises(WorkerError, match='unsafe_resume'):
        acra_wide_projection.stage_wide_projection(service, rights, scope, operation)
    if interrupt:
        from verdantrock_leads.worker.acra_wide_reconciliation import close_unresolved, preview_closure

        proof, original_owner = preview_closure(rights, service, execution)
        completed_calls = [] if interrupt == 'metadata' else [('ok', 1)] * 3
        assert original_owner == actor.employee_id
        assert proof['requests'] == len(completed_calls) + 1 and proof['outcome'] == 'UNKNOWN'
        if interrupt == 'metadata':
            assert proof['entity_bytes'] == 0
        if writes:
            assert CandidateStore(target.path).receipt(execution) is None
            assert acra_wide_projection.candidate_result_proof(service, rights, execution) is None
        closure_id = str(uuid4())
        with pytest.raises(WorkerError, match='revision_conflict'):
            close_unresolved(rights, service, actor, closure_id, execution, '0' * 64, verify_owner=verify)
        result = close_unresolved(rights, service, actor, closure_id, execution, proof['revision'], verify_owner=verify)
        assert result['state'] == 'closed_unresolved' and result['outcome'] == 'UNKNOWN'
        assert close_unresolved(rights, service, actor, closure_id, execution, proof['revision'], verify_owner=verify) == result
        assert service.run(execution)['external_pending'] == 0
        with service.store.connect() as con:
            saved = con.execute('SELECT u.status,c.acknowledged FROM provider_usage u JOIN worker_provider_calls c ON c.usage_id=u.id WHERE u.run_id=? ORDER BY u.id',
                                (execution,)).fetchall()
        assert list(map(tuple, saved)) == completed_calls + [('UNKNOWN', 0)]
        assert len(sent) == proof['requests']
    if writes in {'blocked_retry', 'closed_retry'}:
        directory = rights.management.path.parent
        employee = rights.management.get(actor.employee_id)
        owner = SimpleNamespace(require_existing=lambda _: employee, _current=verify,
            _reusable=lambda *_: True, _backup=lambda: None)
        monkeypatch.setattr(native, '_targets', lambda *_: (owner, {}, rights, service))
        monkeypatch.setattr(native, 'idle_or_safe_start', lambda *_: nullcontext())
        monkeypatch.setattr(native.psutil, 'virtual_memory', lambda: SimpleNamespace(available=10**9))
        monkeypatch.setattr(CandidateStore, 'accept_wide', original_accept)
        original_requests = list(map(tuple, calls))
        original_status = service.run(execution)['status']
        original_count = len(sent)

        retry_shard = scope.schema_profile.dataset.shard
        native_run = lambda dialog: native.native_wide_measurement(directory, {}, str(uuid4()), retry_shard, dialog)
        retry_time = clock[0]
        clock[0] = retry_time.replace(hour=23, minute=58)
        with pytest.raises(WorkerError, match='request_budget'):
            native_run(lambda *_: pytest.fail('review at UTC boundary'))
        clock[0] = retry_time
        assert native_run(lambda *_: 7) == {'state': 'cancelled'}
        with rights.management.connect() as con:
            assert not con.execute('SELECT 1 FROM objects WHERE kind=?', (native.wide.KIND,)).fetchone()
        with pytest.raises(WorkerError, match='authorization_scope'):
            native._campaign_retry(service, rights, actor, measurement_scope('D'))

        interrupt = False
        fixtures = iter(responses)
        followup = native_run(lambda *_: 6)
        assert followup['state'] == 'partial' and followup['committed_candidates'] == 1
        assert followup['execution_id'] != execution and followup['candidate_receipt_id']
        assert native_run(lambda *_: pytest.fail('repeat review')) == followup
        assert len(sent) == original_count + 5
        assert service.run(execution)['status'] == original_status
        reopened = WorkerService(service.path, clock=service.clock)
        progress = acra_wide_campaign.status(reopened, rights)
        original_child = next(item for item in progress['shards'] if item['shard'] == retry_shard)
        assert original_child['execution_id'] == execution and original_child['state'] == original_status
        assert original_child['recovery']['execution_id'] == followup['execution_id']
        assert original_child['recovery']['candidate_receipt_id'] == followup['candidate_receipt_id']
        assert original_child['recovery']['committed_candidates'] == 1
        assert original_child['recovery_action'] is None
        assert progress['committed_shards'] == 2 and progress['pending_shards'] == 25
        assert progress['used_requests'] == original_count + 5
        with monkeypatch.context() as patch:
            patch.setattr(acra_wide_projection, 'candidate_result_proof', lambda *_: None)
            unverified = acra_wide_campaign.status(reopened, rights)
            assert unverified['committed_shards'] == 1 and unverified['state'] == 'queued'
            assert unverified['shards'][0]['recovery'] == {'state': 'recovery_unverified'}
        with service.store.connect() as con:
            saved = con.execute('SELECT u.status,c.acknowledged FROM provider_usage u JOIN worker_provider_calls c ON c.usage_id=u.id WHERE u.run_id=? ORDER BY u.id',
                                (execution,)).fetchall()
        assert list(map(tuple, saved)) == original_requests
