"""D18 original Worker safety controls: isolated SQLite only, no real collection."""
from datetime import date, datetime, timedelta, timezone
import sys
from types import ModuleType

import pytest

from verdantrock_leads.lead_collection.contracts import CollectionScope, PlanLimits, fingerprint
from verdantrock_leads.worker.contracts import DailySchedule, StandingAuthorization, TaskSpec, WorkerError, task_hash
from verdantrock_leads.worker.runtime import ExecutionContext, Worker
from verdantrock_leads.worker.schedule import latest_due, next_occurrence
from verdantrock_leads.worker.service import WorkerService

UTC = timezone.utc


@pytest.fixture
def worker(tmp_path):
    now = [datetime(2026, 10, 24, 0, 0, tzinfo=UTC)]
    service = WorkerService.create(tmp_path/'worker.sqlite3', clock=lambda: now[0])
    spec = TaskSpec(scope=CollectionScope(country_code='SG', region='sg_west_tile8',
        industries=['ready_mix_concrete_manufacturer'], purposes=['registry_identity'], providers=['fixture']),
        provider='fixture', handler='offline_fixture', fixture_steps=3,
        schedule=DailySchedule(anchor_date=date(2026, 10, 24)),
        limits=PlanLimits(max_requests=3, max_cost_usd='0.0001'))
    plan = service.create_plan(spec, enabled=True)
    grant = StandingAuthorization(scope_hash=plan['scope_hash'], authority_id=service.authority_id,
        valid_from=now[0]-timedelta(seconds=1), valid_until=now[0]+timedelta(days=5),
        minimum_interval_seconds=1, maximum_runs=10, maximum_requests=10,
        maximum_requests_per_run=3, maximum_requests_per_day=10, maximum_cost_microusd=100,
        license_version='fixture-v1', actor='offline test', reference='D18 synthetic test only')
    service.install_authorization(grant); service.bind_authorization(plan['plan_id'], grant.authorization_id)
    return service, now, spec, plan


def test_d25_dst_gap_fold_and_local_time_identity():
    def schedule(zone, day, clock):
        return DailySchedule(timezone=zone, anchor_date=day, local_times=[clock])
    spring=date(2026,3,8)
    fall=date(2026,11,1)
    assert next_occurrence(schedule('America/New_York',spring,'02:30:00'),datetime(2026,3,8,tzinfo=UTC))==datetime(2026,3,9,6,30,tzinfo=UTC)
    repeated=schedule('America/New_York',fall,'01:30:00')
    first=next_occurrence(repeated,datetime(2026,11,1,tzinfo=UTC))
    assert first==datetime(2026,11,1,5,30,tzinfo=UTC)
    assert next_occurrence(repeated,first)==datetime(2026,11,2,6,30,tzinfo=UTC)
    assert next_occurrence(schedule('Asia/Singapore',fall,'01:30:00'),datetime(2026,11,1,tzinfo=UTC))==datetime(2026,11,1,17,30,tzinfo=UTC)


@pytest.mark.parametrize('has_checkpoint',[False,True])
def test_d25_lease_expiry_fences_old_worker_and_preserves_run(worker,has_checkpoint):
    s, now, _, plan=worker
    run=s.trigger(plan['plan_id'],'d25-expired')
    claimed=s.claim('old',lease_seconds=3)
    if has_checkpoint:
        s.commit_step(run['execution_id'],claimed['lease_token'],'one',{'step':1},1)
    other=WorkerService(s.path,clock=lambda:now[0])
    assert other.recover()==0
    now[0]+=timedelta(seconds=4)
    assert other.recover()==1
    with pytest.raises(WorkerError,match='lease_lost'):
        s.commit_step(run['execution_id'],claimed['lease_token'],'stale',{'step':2},1)
    assert other.run(run['execution_id'])['checkpoint']==({'step':1} if has_checkpoint else {})
    assert Worker(other).run_once()
    assert other.run(run['execution_id'])['receipt']['processed_records']==3
    assert len(other.history())==1 and other.effects(run['execution_id'])==3


def test_dev_local_dispatch_preserves_legacy_queue_and_schedule(worker):
    service, now, _, plan = worker
    run = service.trigger(plan['plan_id'], 'legacy-queued')
    now[0] += timedelta(days=1)
    scoped = WorkerService(service.path, clock=lambda: now[0], collection_only=True)
    assert scoped.tick() == []
    assert scoped.claim('dev-local') is None
    assert scoped.recover() == 0
    assert service.run(run['execution_id'])['status'] == 'queued'
    assert service.plan(plan['plan_id'])['next_run_at'] == plan['next_run_at']


def test_pause_continue_persists_original_id_and_checkpoint(worker):
    s, now, spec, plan = worker
    run = s.trigger(plan['plan_id'], 'pause')
    claimed = s.claim('first')
    s.commit_step(run['execution_id'], claimed['lease_token'], 'one', {'step':1}, 1)
    s.pause_run(run['execution_id'])
    with pytest.raises(WorkerError, match='run_paused'):
        s.check(run['execution_id'], claimed['lease_token'])
    s.finish(run['execution_id'], claimed['lease_token'], 'paused', 'run_paused')
    other = WorkerService(s.path, clock=lambda: now[0])
    assert other.run(run['execution_id'])['status'] == 'paused'
    assert other.claim('none') is None
    now[0] += timedelta(hours=1)
    other.set_enabled(plan['plan_id'], False)
    resumed = other.continue_run(run['execution_id'])
    assert resumed['execution_id'] == run['execution_id']
    assert resumed['checkpoint'] == {'step':1}
    Worker(other).run_once()
    assert other.run(run['execution_id'])['status'] == 'completed'
    assert other.effects(run['execution_id']) == 3


def test_queued_pause_cancel_and_legacy_resume_are_distinct(worker):
    s, _, _, plan = worker
    run = s.trigger(plan['plan_id'], 'queued')
    assert s.pause_run(run['execution_id'])['status'] == 'paused'
    with pytest.raises(WorkerError, match='unsafe_resume'): s.resume(run['execution_id'])
    assert s.claim('none') is None
    s.cancel(run['execution_id'])
    assert s.run(run['execution_id'])['status'] == 'cancelled'
    with pytest.raises(WorkerError, match='unsafe_resume'): s.continue_run(run['execution_id'])


def test_manual_enqueue_and_inflight_ignore_disabled_schedule(worker):
    s, now, _, plan = worker
    run = s.trigger(plan['plan_id'], 'manual')
    s.set_enabled(plan['plan_id'], False)
    assert s.claim('manual')['execution_id'] == run['execution_id']
    # D18 calls the original enqueue transaction after its separate task gate.
    s.cancel(run['execution_id'])
    claimed = s.run(run['execution_id'], internal=True)
    s.finish(claimed['execution_id'], claimed['lease_token'], 'cancelled', 'cancelled')
    now[0] += timedelta(seconds=2)
    with s.store.connect(True) as con:
        p = con.execute('SELECT * FROM worker_plans WHERE id=?', (plan['plan_id'],)).fetchone()
        identity = s._enqueue(con, p, 'manual:d18', 'manual')
    assert s.claim('independent')['execution_id'] == identity


@pytest.mark.parametrize('action', ['pause', 'cancel'])
def test_unknown_inflight_never_reports_control_success(worker, action):
    s, now, _, plan = worker
    run = s.trigger(plan['plan_id'], 'unknown')
    claimed = s.claim('first', lease_seconds=2)
    ExecutionContext(s, claimed).reserve_request('fixture_request', 0)
    getattr(s, 'pause_run' if action == 'pause' else 'cancel')(run['execution_id'])
    now[0] += timedelta(seconds=3)
    s.recover()
    state = s.run(run['execution_id'])
    assert state['status'] == 'needs_reconciliation'
    assert state['external_pending'] == 1
    with pytest.raises(WorkerError, match='unsafe_resume'): s.continue_run(run['execution_id'])


def test_control_waits_for_known_request_checkpoint_before_pause(worker):
    s, _, _, plan = worker
    run = s.trigger(plan['plan_id'], 'settle')
    claimed = s.claim('first')
    ledger = s.ledger(run['execution_id'], claimed['lease_token'])
    ticket = ledger.reserve('fixture', run['execution_id'], 'fixture_request', 'offline_simulation', 0,
        s.request_limits(run['execution_id']))
    s.pause_run(run['execution_id'])
    assert s.run(run['execution_id'])['status'] == 'running'
    ledger.finish(ticket, 'ok')
    s.acknowledge_request(run['execution_id'], claimed['lease_token'], ticket, {'step':1}, 1)
    with pytest.raises(WorkerError, match='run_paused'): s.check(run['execution_id'], claimed['lease_token'])
    s.finish(run['execution_id'], claimed['lease_token'], 'paused', 'run_paused')
    assert s.run(run['execution_id'])['status'] == 'paused'


def test_emergency_revision_durable_audit_and_reservation_gate(worker):
    s, now, _, plan = worker
    run = s.trigger(plan['plan_id'], 'emergency')
    claimed = s.claim('first')
    assert s.emergency_state()['revision'] == 0
    result = s.control_emergency('*', True, actor='admin', reason='Offline safety stop', expected_revision=0)
    assert result['stopped'] is True and result['revision'] == 1
    with pytest.raises(WorkerError, match='revision_conflict'):
        s.control_emergency('*', False, actor='admin', reason='stale', expected_revision=0)
    with pytest.raises(WorkerError, match='emergency_stopped'): s.check(run['execution_id'], claimed['lease_token'])
    with pytest.raises(WorkerError, match='emergency_stopped'):
        ExecutionContext(s, claimed).reserve_request('fixture_request', 0)
    assert s.budget()['requests'] == 0
    other = WorkerService(s.path, clock=lambda: now[0])
    assert other.emergency_state()['reason'] == 'Offline safety stop'
    with other.store.connect() as con:
        assert con.execute('SELECT count(*) FROM worker_control_audit').fetchone()[0] == 1
    other.control_emergency('*', False, actor='admin', reason='Resolved', expected_revision=1)
    s.check(run['execution_id'], claimed['lease_token'])


def test_provider_emergency_does_not_stop_unrelated_scope(worker):
    s, _, _, plan = worker
    s.control_emergency('sg_acra', True, actor='admin', reason='Provider stop', expected_revision=0)
    s.trigger(plan['plan_id'], 'unaffected')
    assert Worker(s).run_once()
    assert s.history()[0]['status'] == 'completed'
    s.control_emergency('fixture', True, actor='admin', reason='Fixture stop', expected_revision=0)
    with pytest.raises(WorkerError, match='emergency_stopped'): s.trigger(plan['plan_id'], 'blocked')


def test_emergency_keeps_queued_run_and_original_manual_replay(worker):
    s, _, _, plan=worker
    original=s.trigger(plan['plan_id'],'before-stop')
    s.control_emergency('*',True,'admin','Offline stop',0)
    assert s.claim('blocked') is None
    assert s.run(original['execution_id'])['status']=='queued'
    assert s.trigger(plan['plan_id'],'before-stop')['execution_id']==original['execution_id']
    s.control_emergency('*',False,'admin','Resolved',1)
    assert s.claim('resumed')['execution_id']==original['execution_id']


def test_daily_times_keep_each_slot_and_coalesce_latest(worker):
    s, now, spec, original = worker
    s.set_enabled(original['plan_id'], False)
    schedule = DailySchedule(anchor_date=date(2026, 10, 24), local_times=['09:00','13:00:00','17:00'])
    assert next_occurrence(schedule, now[0]).hour == 9
    assert next_occurrence(schedule, now[0]+timedelta(hours=9)).hour == 13
    assert latest_due(schedule, now[0], now[0]+timedelta(hours=16)).hour == 13
    plan = s.create_plan(spec.model_copy(update={'schedule':schedule}), enabled=True)
    now[0] += timedelta(hours=9)
    first = s.tick()
    now[0] += timedelta(hours=4)
    second = s.tick()
    assert len(first) == 1 and len(second) == 1 and first != second
    assert s.run(first[0])['occurrence_key'] != s.run(second[0])['occurrence_key']


def test_legacy_task_hash_stays_identical_without_new_times(worker):
    _, _, spec, _ = worker
    original = spec.model_dump(mode='json', exclude={'acra_selection','compiled_query','compile_hash'})
    original['schedule'].pop('local_times', None)
    assert task_hash(spec) == fingerprint(original)


def test_delegated_request_budget_check_runs_inside_reservation_transaction(worker, monkeypatch):
    s, _, _, plan = worker
    # An integration seam is injected here to verify the original UsageLedger
    # invokes the D18 authority before reserving, within BEGIN IMMEDIATE.
    module = ModuleType('verdantrock_leads.worker.autonomy')
    module.check_run = lambda *args: None
    def deny(service, con, row, provider, operation, cost):
        assert service is s and con.in_transaction
        assert row['id'] == run['execution_id'] and provider == 'fixture'
        raise WorkerError('cost_budget')
    module.check_reservation = deny
    monkeypatch.setitem(sys.modules, module.__name__, module)
    run = s.trigger(plan['plan_id'], 'reservation-gate')
    claimed = s.claim('first')
    with pytest.raises(WorkerError, match='cost_budget'):
        ExecutionContext(s, claimed).reserve_request('fixture_request', 0)
    assert s.budget()['requests'] == 0
    assert s.run(run['execution_id'])['external_pending'] == 0


@pytest.mark.parametrize('times', [[], ['25:00'], ['09:00','09:00:00'], ['09:0']])
def test_invalid_daily_times_are_rejected(times):
    with pytest.raises(ValueError): DailySchedule(anchor_date=date(2026, 10, 24), local_times=times)


def test_old_authority_is_not_implicitly_upgraded_for_controls(worker):
    from alembic import command
    from alembic.config import Config
    from verdantrock_leads.worker.store import ROOT
    s, now, _, plan = worker
    config=Config();config.set_main_option('script_location',str(ROOT/'worker_migrations'))
    config.set_main_option('sqlalchemy.url','sqlite:///'+s.path.as_posix())
    command.downgrade(config,'worker0003')
    reopened=WorkerService(s.path,clock=lambda:now[0])
    with pytest.raises(WorkerError,match='schema_version'):reopened.emergency_state()
    run=reopened.trigger(plan['plan_id'],'legacy')
    with pytest.raises(WorkerError,match='schema_version'):reopened.pause_run(run['execution_id'])
    assert Worker(reopened).run_once()
    assert reopened.run(run['execution_id'])['status']=='completed'
    with reopened.store.connect() as con:
        assert con.execute('SELECT version_num FROM alembic_version').fetchone()[0]=='worker0003'


def test_missing_autonomy_module_blocks_child_plan_even_without_first_run_reference(worker,monkeypatch):
    import builtins
    s, _, _, plan=worker
    run=s.trigger(plan['plan_id'],'missing-control')
    with s.store.connect(True) as con:
        con.execute("INSERT INTO worker_collection_grants VALUES('grant','employee','{}',1,0,'admin','now','now')")
        con.execute("INSERT INTO worker_collection_tasks VALUES('task','employee','grant','{}',1,'active',1,'now','now')")
        con.execute('INSERT INTO worker_collection_children VALUES(?,NULL,?,?,NULL)',
            (plan['plan_id'],'task','SG'))
    original=builtins.__import__
    def missing(name,*args,**kwargs):
        if name=='autonomy' or name.endswith('.autonomy'):raise ImportError('unavailable')
        return original(name,*args,**kwargs)
    monkeypatch.setattr(builtins,'__import__',missing)
    assert s.claim('blocked') is None
    state=s.run(run['execution_id'])
    assert state['status']=='blocked' and state['error_code']=='authorization_missing'
    assert s.budget()['requests']==0
