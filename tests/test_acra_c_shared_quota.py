"""Offline tests for the ACRA C policy on the canonical usage table."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

import pytest

from verdantrock_leads.multi_source.config import Limits
from verdantrock_leads.multi_source.usage import UsageLedger
from verdantrock_leads.worker.contracts import WorkerError


@pytest.fixture
def ledger(tmp_path, monkeypatch):
    from verdantrock_leads.worker.acra_quota import AcraCQuota

    now = [datetime(2026, 11, 27, 12, tzinfo=timezone.utc)]
    monkeypatch.setattr("verdantrock_leads.multi_source.usage.time.time", lambda: now[0].timestamp())
    ledger = UsageLedger(tmp_path / "usage.sqlite3", clock=lambda: now[0])
    with ledger.connect() as db:
        db.execute("CREATE TABLE worker_provider_calls(usage_id INTEGER PRIMARY KEY,http_status INTEGER)")
    ledger.reservation_recorder = AcraCQuota().record
    return ledger, now


def consume(ledger, run, operation):
    return ledger.reserve("sg_acra", run, "acra_" + operation, "acra_free_api", 0,
                          Limits(max_requests_per_run=20, max_requests_per_day=100))


def slot(ledger, identity):
    with ledger.connect() as db:
        return db.execute("SELECT scheduled_at FROM provider_usage WHERE id=?", (identity,)).fetchone()[0]


def seed(ledger, run, operation, when, *, state="ok", scheduled=True, http=None):
    with ledger.connect() as db:
        value = db.execute("INSERT INTO provider_usage(provider,run_id,created_at,operation,sku,"
                           "cost_microusd,status,scheduled_at) VALUES('sg_acra',?,?,?,?,0,?,?)",
                           (run, when.isoformat(), operation, "acra_free_api", state,
                            when.timestamp() if scheduled else 0)).lastrowid
        if http is not None:
            db.execute("INSERT INTO worker_provider_calls VALUES(?,?)", (value, http))


def test_six_attempts_independent_file_and_api_budgets(ledger):
    ledger, now = ledger
    operations = ["metadata", "initiate_download", "poll_download", "poll_download", "download_file", "metadata"]
    starts = []
    for operation in operations:
        ticket = consume(ledger, "approved-run", operation)
        starts.append(slot(ledger, ticket))
        now[0] = datetime.fromtimestamp(starts[-1], timezone.utc) + timedelta(milliseconds=1)
        ledger.finish(ticket, "ok")
    assert len(starts) == 6 and starts[-1] - starts[0] >= 65
    with pytest.raises(WorkerError, match="request_budget"):
        consume(ledger, "new-run", "metadata")


@pytest.mark.parametrize("operation,used", [
    ("initiate_download", ["initiate_download"]),
    ("poll_download", ["poll_download", "poll_download"]),
    ("download_file", ["download_file"]),
    ("metadata", ["metadata", "metadata"]),
])
def test_operation_caps_are_fail_closed(ledger, operation, used):
    ledger, now = ledger
    for i, previous in enumerate(used):
        seed(ledger, "same-run", "acra_" + previous, now[0] - timedelta(seconds=14 * (i + 1)))
    assert ledger.summary()["requests"] == len(used)
    with pytest.raises(WorkerError, match="request_budget"):
        consume(ledger, "same-run", operation)
    assert ledger.summary()["requests"] == len(used)


@pytest.mark.parametrize("state,http,error", [
    ("network_error", None, "unsafe_resume"),
    ("reserved", None, "unsafe_resume"),
    ("http_error", 429, "api_http_error"),
    ("http_error", 403, "api_http_error"),
])
def test_stopped_run_never_reserves_again(ledger, state, http, error):
    ledger, now = ledger
    seed(ledger, "stopped", "acra_metadata", now[0], state=state, http=http)
    with pytest.raises(WorkerError, match=error):
        consume(ledger, "stopped", "initiate_download")
    assert ledger.summary()["requests"] == 1


def test_shared_windows_count_known_legacy_and_file_attempts(ledger):
    ledger, now = ledger
    # Five requests have bunched up before this C pilot. The oldest has no
    # legacy scheduled_at; its canonical creation time still consumes a slot.
    for i in range(5):
        seed(ledger, f"other-{i}", ("acra_download_file" if i == 3 else "some_other_acra_endpoint"),
             now[0] - timedelta(seconds=20 - 2*i), scheduled=i != 0)
    ticket = consume(ledger, "pilot", "metadata")
    assert slot(ledger, ticket) == (now[0] + timedelta(seconds=40)).timestamp()
    with pytest.raises(WorkerError, match="request_budget"):
        consume(ledger, "another", "metadata")


def test_legacy_prior_attempt_cannot_be_inherited_as_new_budget(ledger):
    ledger, now = ledger
    seed(ledger, "old-run", "acra_c_metadata_discovery", now[0] - timedelta(days=2))
    with pytest.raises(WorkerError, match="authorization_scope"):
        consume(ledger, "old-run", "metadata")


def test_day_boundary_requires_fresh_utc_reservation(ledger):
    ledger, now = ledger
    now[0] = now[0].replace(hour=23, minute=59, second=56)
    seed(ledger, "other", "acra_download_file", now[0] - timedelta(seconds=2))
    with pytest.raises(WorkerError, match="rate_limit_busy"):
        consume(ledger, "pilot", "metadata")
    now[0] += timedelta(seconds=15)
    assert slot(ledger, consume(ledger, "pilot", "metadata")) == now[0].timestamp()


def test_concurrent_transactions_do_not_double_allocate_last_slot(ledger):
    ledger, now = ledger
    for i in range(5):
        seed(ledger, f"other-{i}", "acra_metadata", now[0] - timedelta(minutes=i+2))

    def attempt(name):
        try:
            return consume(ledger, name, "metadata")
        except WorkerError as error:
            return error.code

    with ThreadPoolExecutor(max_workers=2) as executor:
        result = list(executor.map(attempt, ("one", "two")))
    assert sorted(type(value).__name__ for value in result) == ["int", "str"]
    assert "request_budget" in result and ledger.summary()["requests"] == 6


def test_real_start_revalidates_other_queued_slots(ledger):
    from verdantrock_leads.worker.acra_quota import AcraCQuota

    ledger, now = ledger
    a = consume(ledger, "a", "metadata")
    b = consume(ledger, "b", "metadata")
    assert slot(ledger, b) - slot(ledger, a) == 13
    with ledger.connect() as db:
        db.execute("BEGIN IMMEDIATE")
        with pytest.raises(WorkerError, match="rate_limit_busy"):
            AcraCQuota().start(db, a, now[0] + timedelta(seconds=7))
def test_shared_rate_hold_persists_without_releasing_usage(tmp_path):
    import sqlite3
    from datetime import datetime, timedelta, timezone

    from verdantrock_leads.worker.acra_quota import note_source_cooldown, require_source_available, source_cooldown
    from verdantrock_leads.worker.contracts import WorkerError

    path=tmp_path/'cooldown.sqlite3'
    now=datetime(2026,11,29,0,0,tzinfo=timezone.utc)
    with sqlite3.connect(path) as con:
        con.execute('CREATE TABLE worker_meta(key TEXT PRIMARY KEY,value TEXT NOT NULL)')
        note_source_cooldown(con,now,{'retry_after_status':'valid','retry_after_seconds':120})
    with sqlite3.connect(path) as con:
        assert source_cooldown(con)['not_before']==(now+timedelta(seconds=120)).isoformat()
        with pytest.raises(WorkerError,match='rate_limit_busy'):
            require_source_available(con,now+timedelta(seconds=119))
        require_source_available(con,now+timedelta(seconds=120))
        note_source_cooldown(con,now,{'retry_after_status':'too_long','retry_after_seconds':None})
        with pytest.raises(WorkerError,match='rate_limit_busy'):
            require_source_available(con,now+timedelta(days=1))
