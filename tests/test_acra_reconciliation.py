"""An unknown live-style file attempt stays booked after an attended local close."""

from uuid import uuid4
from contextlib import contextmanager
from pathlib import Path

import pytest

from test_acra_c_observed_binding import forbid_external_http
from test_acra_c_observed_live_bridge import bridge
from test_acra_c_metadata import response_data
from verdantrock_leads.api.auth import ApiError, Principal
from verdantrock_leads.b2b_sources.acra.batch import load_batch_config
from verdantrock_leads.b2b_sources.acra.observed_stores import ObservedStoreSeal, describe
from verdantrock_leads.worker.acra_provider import OfflineAcraTransport, ProviderRegistry
from verdantrock_leads.worker.collection_live import (
    CollectionLiveApproval, append_policy, approve_batch, approve_collection_rights,
    collection_terms, draft_batch, pilot_datasets,
)
from verdantrock_leads.worker.contracts import WorkerError
from verdantrock_leads.worker.observed_live import unfinished_execution
from verdantrock_leads.worker.runtime import Worker


@pytest.fixture
def shard():
    return 'Others'


@pytest.fixture
def failing_call():
    return 4


@pytest.fixture
def timed_out(bridge, monkeypatch, shard, failing_call):
    import json
    import requests

    worker, protocol, candidates, rights, _, existing, _, _, _ = bridge
    actor = Principal(employee_id=existing.employee, role='admin', countries=['SG'])
    verify = lambda con: rights.management.get(actor.employee_id, con=con)
    (dataset,) = (profile for profile in pilot_datasets() if profile.shard == shard)
    approve_collection_rights(rights, actor, str(uuid4()), collection_terms(), (dataset,), verify_owner=verify)
    append_policy(rights, actor, str(uuid4()), verify_owner=verify)
    seal = ObservedStoreSeal(rights.binding, describe(candidates.path, protocol.path, candidates.installed()))
    protocol.import_catalog([dataset.model_dump()], source='official_page')
    draft = draft_batch(rights, seal, dataset_ids=[dataset.dataset_id])
    approve_batch(rights, actor, draft, verify_owner=verify)
    metadata = response_data()['data']
    metadata.update(datasetId=dataset.dataset_id, name=dataset.name)
    for field in metadata['columnMetadata']['metaMapping'].values():
        field['dataType'] = 'Text'
    metadata['columnMetadata']['metaMapping']['uen']['dataType'] = 'Text (UEN)'
    if shard == 'A':
        metadata['columnMetadata']['metaMapping']['registration_incorporation_date']['dataType'] = 'Date (YYYY-MM-DD)'
    offline = OfflineAcraTransport([
        (200, json.dumps({'code': 0, 'data': metadata}).encode(), 'application/json'),
        (201, b'{"code":0,"data":{"message":"started"}}'),
        (201, b'{"code":0,"data":{"status":"SUCCESS","url":"https://data.gov.sg/test.csv"}}'),
    ])
    requests_seen = []

    def fake_request(_session, method, url, **options):
        requests_seen.append(method)
        if len(requests_seen)==failing_call:
            raise requests.ReadTimeout('synthetic transport handoff followed by a timeout')
        return offline.request(method, url, **options)

    monkeypatch.setattr(requests.Session, 'request', fake_request)
    child = draft['children'][0]
    approval = CollectionLiveApproval(rights, actor.employee_id, draft, child, lambda con, now: True)
    original = worker.provider_registry.adapter
    worker.provider_registry = ProviderRegistry.for_acra_c_pilot(
        protocol, original.engine, original.legacy, load_batch_config('config'), approval,
    )
    worker.provider_registry.adapter.observed_store_seal = seal
    execution = approval.stage(worker, draft, child)
    assert Worker(worker, lease_seconds=250).run_once(execution_id=execution)
    assert worker.run(execution)['status'] == 'needs_reconciliation'
    assert len(requests_seen) == failing_call
    return rights, worker, actor, verify, draft['batch_id'], execution, requests_seen


def _durable_source_rows(worker):
    with worker.store.connect() as con:
        return {table: [tuple(row) for row in con.execute(f'SELECT * FROM {table} ORDER BY rowid')]
                for table in ('provider_usage', 'worker_provider_calls', 'worker_provider_runs', 'worker_steps')}


def test_only_original_unknown_child_is_closed_and_remains_unsettled(timed_out):
    from verdantrock_leads.api.app import _run
    from verdantrock_leads.worker.acra_reconciliation import close_unresolved, preview_closure

    rights, worker, actor, verify, batch, execution, requests_seen = timed_out
    before = _durable_source_rows(worker)
    original_receipt = worker.run(execution)['receipt']
    paths = (rights.binding['protocol'], rights.binding['candidate'])
    hashes = {path: Path(path).read_bytes() for path in paths}
    preview = preview_closure(rights, worker, batch, execution)
    assert preview['failure'] == 'read_timeout'
    assert (preview['reservations'], preview['settled'], preview['outcome']) == (4, 3, 'UNKNOWN')
    assert 'usage_id' not in preview and 'call_id' not in preview
    operation = str(uuid4())
    result = close_unresolved(rights, worker, actor, operation, batch, execution, preview['revision'], verify_owner=verify)
    assert result['state'] == 'closed_unresolved'
    assert close_unresolved(rights, worker, actor, operation, batch, execution, preview['revision'], verify_owner=verify) == result
    with pytest.raises(ApiError, match='owner_session_required'):
        close_unresolved(rights, worker, actor, operation, batch, execution, preview['revision'], verify_owner=lambda _: None)
    with pytest.raises(WorkerError, match='unsafe_resume'):
        close_unresolved(rights, worker, actor, str(uuid4()), batch, execution, preview['revision'], verify_owner=verify)
    run = worker.run(execution)
    assert (run['status'], run['external_pending'], run['receipt']) == ('closed_unresolved', 0, original_receipt)
    assert _run(run).status == 'closed_unresolved'
    assert run['provider_execution']['settled_calls'] == 3
    assert _durable_source_rows(worker) == before
    assert all(Path(path).read_bytes() == original for path, original in hashes.items())
    with worker.store.connect() as con:
        assert unfinished_execution(con) is None
    assert [row['code'] for row in worker.logs(execution)].count('closed_unresolved') == 1
    assert len(requests_seen) == 4


def test_close_rejects_wrong_revision_wrong_run_and_missing_owner(timed_out):
    from verdantrock_leads.worker.acra_reconciliation import close_unresolved, preview_closure

    rights, worker, actor, verify, batch, execution, requests_seen = timed_out
    operation = str(uuid4())
    before = _durable_source_rows(worker)
    preview = preview_closure(rights, worker, batch, execution)
    with pytest.raises(ApiError, match='owner_session_required'):
        close_unresolved(rights, worker, actor, operation, batch, execution, preview['revision'], verify_owner=lambda _: None)
    with pytest.raises(WorkerError, match='revision_conflict'):
        close_unresolved(rights, worker, actor, operation, batch, execution, '0' * 64, verify_owner=verify)
    with pytest.raises(WorkerError, match='authorization_scope'):
        preview_closure(rights, worker, batch, str(uuid4()))
    assert worker.run(execution)['status'] == 'needs_reconciliation'
    assert _durable_source_rows(worker) == before
    assert len(requests_seen) == 4


@pytest.mark.parametrize('shard', ['A'])
@pytest.mark.parametrize('failing_call', [1, 2, 3, 4])
def test_exact_timeouts_close_across_shards_and_download_stages(timed_out, failing_call):
    from verdantrock_leads.worker.acra_reconciliation import close_unresolved, preview_closure

    rights, worker, actor, verify, batch, execution, requests_seen = timed_out
    before = _durable_source_rows(worker)
    preview = preview_closure(rights, worker, batch, execution)
    assert (preview['shard'], preview['reservations'], preview['settled']) == ('A', failing_call, failing_call-1)
    result = close_unresolved(rights, worker, actor, str(uuid4()), batch, execution, preview['revision'], verify_owner=verify)
    assert result['state'] == 'closed_unresolved'
    assert _durable_source_rows(worker) == before
    assert len(requests_seen) == failing_call


def test_same_owner_operation_recovers_after_worker_transaction_rolls_back(timed_out, monkeypatch):
    from verdantrock_leads.worker.acra_reconciliation import ACTION, KIND, close_unresolved, preview_closure

    rights, worker, actor, verify, batch, execution, requests_seen = timed_out
    operation = str(uuid4())
    before = _durable_source_rows(worker)
    revision = preview_closure(rights, worker, batch, execution)['revision']
    queue_write = worker.store.queue_write

    @contextmanager
    def interrupted(action):
        with queue_write(action) as con:
            yield con
            raise RuntimeError('simulated interruption before worker commit')

    with monkeypatch.context() as patch:
        patch.setattr(worker.store, 'queue_write', interrupted)
        with pytest.raises(RuntimeError, match='simulated interruption'):
            close_unresolved(rights, worker, actor, operation, batch, execution, revision, verify_owner=verify)
    assert worker.run(execution)['status'] == 'needs_reconciliation'
    with rights.management.connect() as con:
        assert con.execute('SELECT count(*) FROM objects WHERE kind=? AND natural_key=?', (KIND, operation)).fetchone()[0] == 1
    result = close_unresolved(rights, worker, actor, operation, batch, execution, revision, verify_owner=verify)
    assert result['state'] == 'closed_unresolved'
    with worker.store.connect() as con:
        assert con.execute('SELECT command FROM worker_commands WHERE operation_id=?', (operation,)).fetchone()[0] == ACTION
    assert [row['code'] for row in worker.logs(execution)].count('closed_unresolved') == 1
    assert _durable_source_rows(worker) == before
    assert len(requests_seen) == 4
