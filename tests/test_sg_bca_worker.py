from datetime import datetime, timedelta, timezone
from uuid import uuid4

import pytest

from test_sg_bca import UEN, document, encode, record
from verdantrock_leads.worker.contracts import WorkerError
from verdantrock_leads.worker.runtime import Worker
from verdantrock_leads.worker.service import WorkerService
from verdantrock_leads.worker.sg_bca import BcaLookupDecision, stage_lookup


@pytest.mark.parametrize(('mode', 'state', 'ledger_status'), [
    ('success', 'completed', 'ok'),
    ('bad_scope', 'failed', 'format_error'),
    ('bad_fields', 'failed', 'format_error'),
    ('timeout', 'needs_reconciliation', 'UNKNOWN'),
])
def test_directed_bca_worker_matches_receives_and_accounts_once(tmp_path, mode, state, ledger_status):
    worker = WorkerService.create(tmp_path / 'worker.sqlite3')
    now = datetime.now(timezone.utc)
    decision = BcaLookupDecision(operation_id=uuid4(), owner_id=uuid4(), worker_authority=worker.authority_id,
        uen=UEN, issued_at=now, valid_until=now + timedelta(minutes=5), synthetic=True)
    outbound = []

    def send(_context, plan):
        outbound.append(plan)
        if mode == 'timeout':
            raise TimeoutError('DO_NOT_PERSIST_FIXTURE')
        value = (record(uen_no='203099999B') if mode == 'bad_scope' else
                 record(DO_NOT_PERSIST_FIXTURE='DO_NOT_PERSIST_FIXTURE') if mode == 'bad_fields' else record())
        return 200, 'application/json', encode(document(value))

    execution = stage_lookup(worker, decision, lambda approved: approved == decision, fixture_transport=send)
    assert WorkerService(worker.path).claim('background-worker') is None
    with pytest.raises(WorkerError, match='real_network_disabled'):
        Worker(worker).run_once()
    assert Worker(worker).run_once(execution_id=execution)
    assert worker.run(execution)['status'] == state
    assert len(outbound) == 1
    assert worker.effects(execution) == int(mode == 'success')
    with worker.store.connect() as con:
        assert con.execute('SELECT status FROM provider_usage WHERE run_id=?', (execution,)).fetchone()[0] == ledger_status
        diagnostic = str([tuple(x) for x in con.execute('SELECT checkpoint_json FROM worker_steps WHERE run_id=?', (execution,))])
    if mode == 'bad_scope':
        assert 'source_response_fingerprint.v1' in diagnostic and 'bca_response_scope' in diagnostic
    if mode == 'bad_fields':
        assert 'bca_row_scope' in diagnostic and 'unknown_field_count' in diagnostic
    assert 'DO_NOT_PERSIST_FIXTURE' not in diagnostic and UEN not in diagnostic
    assert not Worker(worker).run_once(execution_id=execution)


def test_no_real_stage_accepts_a_callable_or_fixture_transport(tmp_path):
    worker = WorkerService.create(tmp_path / 'worker.sqlite3')
    now = worker.clock()
    decision = BcaLookupDecision(operation_id=uuid4(), owner_id=uuid4(), worker_authority=worker.authority_id,
        uen=UEN, issued_at=now, valid_until=now + timedelta(minutes=5), synthetic=False)
    with pytest.raises(WorkerError, match='authorization_scope'):
        stage_lookup(worker, decision, lambda _: True, fixture_transport=lambda *_: None)
