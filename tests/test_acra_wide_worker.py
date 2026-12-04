from uuid import uuid4

import pytest

from test_acra_c_rights_revisions import registry, workspace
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


@pytest.mark.parametrize('interrupt', [False, True])
def test_wide_directed_worker_reserves_shared_quota_and_persists_fingerprints(registry, scope, monkeypatch, interrupt):
    from contextlib import contextmanager
    from datetime import timedelta
    from io import BytesIO
    import json
    from types import SimpleNamespace

    import requests

    from test_acra_collection import shard_fixture
    from test_acra_wide_projection import company, make_csv
    from verdantrock_leads.b2b_sources.acra.rights_revisions import RightsRegistry
    from verdantrock_leads.worker import acra_wide_projection
    from verdantrock_leads.worker.collection_live import approve_collection_rights, collection_terms, pilot_datasets
    from verdantrock_leads.worker.contracts import WorkerError
    from verdantrock_leads.worker.runtime import ExecutionContext, Worker
    from verdantrock_leads.worker.service import WorkerService

    original, _, owner, _, actor, clock = registry
    clock[0] = clock[0].replace(hour=12, minute=0, second=0, microsecond=0)
    service = WorkerService.create(original.management.path.parent / 'worker.sqlite3', clock=lambda: clock[0])
    rights = RightsRegistry(original.management, {**original.binding, 'worker_authority': service.authority_id}, clock=service.clock)
    verify = lambda con: owner._current(con)
    approve_collection_rights(rights, actor, str(uuid4()), collection_terms(), pilot_datasets(), verify_owner=verify)
    operation = str(uuid4())
    with pytest.raises(WorkerError, match='authorization_missing'):
        acra_wide_projection.stage_wide_projection(service, rights, scope, operation)
    acra_wide_projection.review(rights, actor, operation, scope, verify_owner=verify)

    metadata = shard_fixture(scope.schema_profile.dataset, variation=True)[1]
    document = json.dumps(metadata).encode()
    match = company()
    match[6] = 'Manufacture of ready-mix concrete'
    match[8] = 'Production of pre-cast components'
    raw = make_csv(scope, match, company(2, primary='41001', secondary='N.A.'))
    private_url = 'https://data.gov.sg/file.csv?temporary=sensitive-fixture'
    fixtures = iter([
        (200, 'application/json', document),
        (201, 'application/json', b'{"code":0,"data":{"message":"started"}}'),
        (201, 'application/json', json.dumps({'code':0,'data':{'status':'SUCCESS','url':private_url}}).encode()),
        (200, 'text/csv', raw),
        (200, 'application/json', document),
    ])
    sent = []

    class Interrupted:
        def read(self, _):
            raise TimeoutError('private fixture exception')

    @contextmanager
    def exchange(session, method, url, **options):
        assert method == 'GET' and not session.trust_env and not options['allow_redirects'] and options['verify']
        assert options['json'] == scope.review_preview()['request_body'] if url.endswith('-download') else options['json'] is None
        with service.store.connect() as con:
            assert con.execute("SELECT count(*) FROM worker_provider_calls WHERE status='sending'").fetchone()[0] == 1
        status, media, body = next(fixtures)
        sent.append(url)
        stream = Interrupted() if interrupt and url == private_url else BytesIO(body)
        yield SimpleNamespace(status_code=status, headers={'Content-Type':media}, raw=stream)

    def advance(context, seconds):
        context.service.heartbeat(context.execution_id, context.token)
        clock[0] += timedelta(seconds=seconds + .001)
        context.check()

    monkeypatch.setattr(requests.Session, 'request', exchange)
    monkeypatch.setattr(ExecutionContext, 'delay', advance)
    execution = acra_wide_projection.stage_wide_projection(service, rights, scope, operation)
    with pytest.raises(WorkerError, match='real_network_disabled'):
        Worker(service).run_once()
    assert Worker(service).run_once(execution_id=execution)
    run = service.run(execution)
    with service.store.connect() as con:
        calls = list(con.execute('SELECT u.status,c.acknowledged FROM provider_usage u JOIN worker_provider_calls c ON c.usage_id=u.id WHERE u.run_id=? ORDER BY u.id', (execution,)))
        facts, last_error = con.execute('SELECT result_json,last_error FROM worker_provider_runs WHERE run_id=?', (execution,)).fetchone()
        checkpoints = list(con.execute('SELECT checkpoint_json FROM worker_steps WHERE run_id=? AND step_key LIKE ?', (execution, 'wide-response:%:received')))
    assert all('sensitive-fixture' not in row[0] and 'SYNTHETIC' not in row[0] for row in checkpoints)
    if interrupt:
        assert len(sent) == 4 and run['status'] == 'needs_reconciliation' and run['external_pending'], last_error
        assert [tuple(row) for row in calls] == [('ok', 1)] * 3 + [('UNKNOWN', 0)]
        assert facts is None
        assert any(json.loads(row[0])['body_state'] == 'incomplete' for row in checkpoints)
        assert last_error == 'response_read'
    else:
        assert len(sent) == 5 and run['status'] == 'completed' and not run['external_pending'], last_error
        assert [tuple(row) for row in calls] == [('ok', 1)] * 5
        result = json.loads(facts)
        assert result['records_scanned'] == 2 and result['distinct_matching_uen_count'] == 1
        assert result['release_state'] == 'identical' and result['source_completeness'] == 'UNKNOWN'
        assert result['retained_rows'] == result['committed_candidates'] == 0
    assert len(sent) == len(checkpoints)
    with pytest.raises(WorkerError, match='unsafe_resume'):
        acra_wide_projection.stage_wide_projection(service, rights, scope, operation)
