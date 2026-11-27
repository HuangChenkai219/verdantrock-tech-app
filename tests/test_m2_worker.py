"""M2 durable execution tests: temporary authority, simulated time and providers."""
from datetime import datetime, timedelta, timezone, date
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import shutil
import threading
import time

import pytest

from verdantrock_leads.worker.contracts import DailySchedule, TaskSpec, StandingAuthorization, WorkerError
from verdantrock_leads.worker.schedule import next_occurrence
from verdantrock_leads.worker.service import WorkerService
from verdantrock_leads.worker.runtime import Worker, ExecutionContext
from verdantrock_leads.lead_collection.contracts import CollectionScope,PlanLimits
from test_m1_application import stores as source_stores

UTC = timezone.utc


@pytest.fixture
def setup(tmp_path):
    current = [datetime(2026, 10, 15, 1, 0, tzinfo=UTC)]
    service = WorkerService.create(tmp_path/'worker.sqlite3', clock=lambda: current[0])
    spec = TaskSpec(scope=CollectionScope(country_code='SG', region='sg_west_tile8',
        industries=['ready_mix_concrete_manufacturer'], purposes=['registry_identity'], providers=['fixture']),
        provider='fixture', handler='offline_fixture', schedule=DailySchedule(timezone='Asia/Singapore',
        local_time='09:00:02', anchor_date=date(2026, 10, 15),missed_policy='coalesce'), fixture_steps=3,
        limits=PlanLimits(max_requests=2,max_cost_usd='0.0001'))
    plan = service.create_plan(spec, enabled=True)
    return service, current, spec, plan


def authorize(setup, **kwargs):
    s, now, spec, plan = setup
    values = dict(scope_hash=plan['scope_hash'], authority_id=s.authority_id,
        valid_from=now[0]-timedelta(seconds=1), valid_until=now[0]+timedelta(days=5),
        minimum_interval_seconds=1, maximum_runs=10, maximum_requests=5,
        maximum_cost_microusd=100, maximum_requests_per_run=2, maximum_requests_per_day=5,
        license_version='fixture-v1', actor='ISOLATED TEST', reference='Synthetic authorization only')
    values.update(kwargs)
    grant = s.install_authorization(StandingAuthorization(**values))
    s.bind_authorization(plan['plan_id'], grant['authorization_id'])
    return grant


def test_daily_tick_deduplicates_and_executes_after_due(setup):
    s, now, spec, plan = setup; authorize(setup)
    assert s.tick() == []
    now[0] += timedelta(seconds=2)
    assert len(s.tick()) == 1 and s.tick() == []
    assert Worker(s).run_once()
    run = s.history(plan['plan_id'])[0]
    assert run['status'] == 'completed' and run['checkpoint']['step'] == 3
    assert run['receipt']['synthetic'] and run['receipt']['actual_requests'] == 0
    assert s.effects(run['execution_id']) == 3
    assert s.plan(plan['plan_id'])['next_run_at'] > now[0].isoformat()


def test_concurrent_manual_enqueue_and_claim_are_atomic(setup):
    s, now, spec, plan = setup; authorize(setup)
    with ThreadPoolExecutor(4) as pool:
        runs=list(pool.map(lambda _: s.trigger(plan['plan_id'], 'same-command'), range(4)))
        claimed=list(pool.map(lambda i: s.claim('w'+str(i), lease_seconds=3), range(4)))
    assert len({r['execution_id'] for r in runs}) == 1
    assert sum(r is not None for r in claimed) == 1


def test_directed_worker_never_claims_another_run_or_recovers(setup, monkeypatch):
    service, now, _, plan = setup
    authorize(setup)
    old = service.trigger(plan['plan_id'], 'older-queued-run')
    now[0] += timedelta(seconds=2)
    selected = service.trigger(plan['plan_id'], 'directed-run')
    monkeypatch.setattr(service, 'recover', lambda: pytest.fail('unexpected recovery'))
    monkeypatch.setattr(service, 'tick', lambda: pytest.fail('unexpected scheduler'))
    worker = Worker(service)
    assert worker.run_once(execution_id=selected['execution_id'])
    assert not worker.run_once(execution_id=selected['execution_id'])
    assert service.run(old['execution_id'])['status'] == 'queued'
    assert service.run(selected['execution_id'])['status'] == 'completed'


def test_checkpoint_crash_recovery_and_fencing(setup):
    s, now, spec, plan = setup; authorize(setup)
    r=s.trigger(plan['plan_id'], 'recovery'); old=s.claim('first', lease_seconds=2)
    s.commit_step(r['execution_id'], old['lease_token'], 'one', {'step':1}, 1)
    now[0]+=timedelta(seconds=3)
    assert s.recover() == 1
    new=s.claim('second', lease_seconds=3)
    with pytest.raises(WorkerError, match='lease_lost'):
        s.commit_step(r['execution_id'], old['lease_token'], 'bad', {'step':2}, 1)
    assert new['checkpoint']['step'] == 1
    s.release(new['execution_id'],new['lease_token'])
    Worker(s).run_once()
    assert s.run(r['execution_id'])['status']=='completed'
    assert s.effects(r['execution_id'])==3


@pytest.mark.parametrize('condition', ['missing','expired','revoked','policy','frequency','scope'])
def test_authorization_fail_closed(setup, condition):
    s, now, spec, plan = setup
    grant=None
    if condition!='missing':grant=authorize(setup)
    if condition=='expired': now[0]+=timedelta(days=6)
    if condition=='revoked':s.revoke_authorization(grant['authorization_id'])
    if condition=='policy':s.set_source_policy('fixture', approved=False, license_version='fixture-v1')
    if condition=='scope':s.update_plan(plan['plan_id'],spec.model_copy(update={'fixture_steps':4}),expected_revision=1)
    if condition=='frequency':
        s.trigger(plan['plan_id'],'first');Worker(s).run_once()
    r=s.trigger(plan['plan_id'],'blocked')
    Worker(s).run_once()
    assert s.run(r['execution_id'])['status']=='blocked'
    assert s.budget()['requests']==0


def test_real_provider_cannot_be_enabled_even_with_a_fixture_grant(setup):
    from uuid import UUID
    from verdantrock_leads.lead_collection.provider_protocol import ProviderQuery, CompiledKeywords
    s, now, spec, plan = setup
    query=ProviderQuery(provider='osm',country_code=spec.scope.country_code,region=spec.scope.region,
        bbox=(103,1,104,2),industry=spec.scope.industries[0],industry_priority=1,provider_priority=1,
        purposes=spec.scope.purposes,queries=[CompiledKeywords(language='en',terms=['concrete'])],
        configuration_hash='0'*64,query_id=UUID(int=1),budget=spec.limits)
    real=spec.model_copy(update={'handler':'provider','provider':'osm',
        'scope':spec.scope.model_copy(update={'providers':['osm']}),
        'compiled_query':query,'compile_hash':'0'*64})
    # Modern OSM contracts require a compiled query and reject the untrusted
    # provider registry before even saving a disabled plan.
    TaskSpec.model_validate(real.model_dump(mode='json'))
    with pytest.raises(WorkerError,match='real_network_disabled'):s.create_plan(real)
    assert s.budget()['requests']==0 and s.history()==[]


def test_request_budget_reuses_usage_ledger_and_pending_request_never_retries(setup):
    s, now, spec, plan = setup;authorize(setup,maximum_requests=1,maximum_cost_microusd=2)
    r=s.trigger(plan['plan_id'],'request');claimed=s.claim('w',lease_seconds=2)
    ctx=ExecutionContext(s,claimed)
    ticket=ctx.reserve_request('fixture_request',2)
    assert s.budget()['requests']==1
    with pytest.raises(WorkerError,match='request_budget'):
        ctx.reserve_request('fixture_request',0)
    now[0]+=timedelta(seconds=3);s.recover()
    assert s.run(r['execution_id'])['status']=='needs_reconciliation'
    assert s.claim('next') is None
    assert s.budget()['requests']==1


def test_cost_limit_and_version_lock(setup):
    s, now, spec, plan = setup;authorize(setup,maximum_cost_microusd=1)
    s.trigger(plan['plan_id'],'cost');r=s.claim('w');ctx=ExecutionContext(s,r)
    with pytest.raises(WorkerError,match='cost_budget'):ctx.reserve_request('fixture_request',2)
    assert s.budget()['requests']==0
    ctx.lock_version('one')
    with pytest.raises(WorkerError,match='source_version_changed'):ctx.lock_version('two')


def test_cancel_pause_resume_and_waiting_need_explicit_requeue(setup):
    s, now, spec, plan = setup;authorize(setup)
    r=s.trigger(plan['plan_id'],'cancel');s.cancel(r['execution_id'])
    assert s.run(r['execution_id'])['status']=='cancelled'
    s.set_enabled(plan['plan_id'],False)
    assert s.claim('w') is None
    s.set_enabled(plan['plan_id'],True)
    r=s.trigger(plan['plan_id'],'wait');c=s.claim('w')
    s.finish(c['execution_id'],c['lease_token'],'waiting','waiting')
    assert s.claim('w') is None
    s.resume(r['execution_id'])
    Worker(s).run_once()
    assert s.run(r['execution_id'])['status']=='completed'


def test_deadline_and_safe_errors(setup):
    s, now, spec, plan=setup;authorize(setup)
    r=s.trigger(plan['plan_id'],'timeout');c=s.claim('w')
    now[0]+=timedelta(seconds=spec.timeout_seconds+1)
    with pytest.raises(WorkerError,match='task_timeout'):s.check(c['execution_id'],c['lease_token'])
    assert 'SECRET' not in str(WorkerError('SECRET request key'))


def test_authority_copy_and_formal_database_are_rejected(setup,tmp_path):
    s,*_=setup
    copy=tmp_path/'copy.sqlite3';shutil.copyfile(s.path,copy)
    with pytest.raises(WorkerError,match='authority_path_mismatch'):WorkerService(copy)
    with pytest.raises(WorkerError,match='protected_database'):
        WorkerService.create(Path('data/leads.sqlite3'))


@pytest.mark.parametrize('zone,clock,expected', [
    ('America/New_York','02:30:00','2026-03-09T06:30:00+00:00'),
    ('America/New_York','01:30:00','2026-11-01T05:30:00+00:00'),
])
def test_dst_gap_skips_day_fold_runs_once(zone,clock,expected):
    start=date(2026,3,8) if clock=='02:30:00' else date(2026,11,1)
    schedule=DailySchedule(timezone=zone,local_time=clock,anchor_date=start)
    after=datetime.combine(start,datetime.min.time(),UTC)
    assert next_occurrence(schedule,after,inclusive=True).isoformat()==expected


def test_missed_runs_coalesce_without_backlog(setup):
    s,now,spec,plan=setup;authorize(setup)
    now[0]+=timedelta(days=3,hours=2)
    assert len(s.tick())==1 and s.tick()==[]
    assert len(s.history(plan['plan_id']))==1


def test_shared_grant_budget_is_atomic_across_different_plan_ids(setup):
    s,now,spec,plan=setup;grant=authorize(setup,maximum_requests=1)
    other=s.create_plan(spec,enabled=True);s.bind_authorization(other['plan_id'],grant['authorization_id'])
    s.trigger(plan['plan_id'],'one');a=s.claim('one')
    now[0]+=timedelta(seconds=2)
    s.trigger(other['plan_id'],'two');b=s.claim('two')
    contexts=[ExecutionContext(s,r) for r in (a,b)]
    def reserve(ctx):
        try:return ctx.reserve_request('fixture_request',0)
        except WorkerError as e:return e.code
    with ThreadPoolExecutor(2) as pool:out=list(pool.map(reserve,contexts))
    assert sum(type(v) is int for v in out)==1 and 'request_budget' in out
    assert s.budget(grant['authorization_id'])['requests']==1


def test_heartbeat_extends_lease_and_public_views_hide_token(setup):
    s,now,spec,plan=setup;authorize(setup)
    r=s.trigger(plan['plan_id'],'beat');c=s.claim('w',lease_seconds=2)
    now[0]+=timedelta(seconds=1);s.heartbeat(c['execution_id'],c['lease_token'],lease_seconds=3)
    now[0]+=timedelta(seconds=2)
    assert s.recover()==0 and 'lease_token' not in s.run(r['execution_id'])
    now[0]+=timedelta(seconds=2)
    assert s.recover()==1


def test_grant_immutable_and_cannot_revoke_then_reset(setup):
    s,now,spec,plan=setup;g=authorize(setup)
    base=dict(g,actor='ISOLATED TEST',reference='Synthetic authorization only');base.pop('revoked')
    s.revoke_authorization(g['authorization_id'])
    assert s.install_authorization(StandingAuthorization(**base))['revoked']
    base['maximum_requests']+=1
    with pytest.raises(WorkerError,match='authorization_scope'):s.install_authorization(StandingAuthorization(**base))


def test_graceful_stop_requeues_safe_checkpoint_and_resumes_once(setup):
    s,now,spec,plan=setup
    spec=spec.model_copy(update={'fixture_steps':10,'step_delay_seconds':.2})
    plan=s.update_plan(plan['plan_id'],spec,expected_revision=1);authorize((s,now,spec,plan))
    run=s.trigger(plan['plan_id'],'stop');stop=threading.Event();worker=Worker(s,stop_event=stop)
    with ThreadPoolExecutor(1) as pool:
        f=pool.submit(worker.run_once)
        until=time.monotonic()+5
        while time.monotonic()<until and not s.run(run['execution_id'])['checkpoint']:time.sleep(.01)
        stop.set();assert f.result(timeout=5)
    assert s.run(run['execution_id'])['status']=='queued'
    Worker(s).run_once()
    assert s.effects(run['execution_id'])==10


def test_skip_missed_policy_has_no_catch_up(setup):
    s,now,spec,plan=setup
    spec=spec.model_copy(update={'schedule':spec.schedule.model_copy(update={'missed_policy':'skip','grace_seconds':0})})
    p=s.update_plan(plan['plan_id'],spec,expected_revision=1);authorize((s,now,spec,p))
    now[0]+=timedelta(days=2,hours=1)
    assert s.tick()==[] and s.history(p['plan_id'])==[]


def test_local_read_router_and_incremental_skip_reuse_m1(setup,source_stores):
    s,now,spec,plan=setup
    local=spec.model_copy(update={'handler':'local_query','provider':'sg_acra',
        'source_database':str(source_stores['database'].resolve()),'osm_database':str(source_stores['osm_database'].resolve()),
        'scope':spec.scope.model_copy(update={'providers':['sg_acra']})})
    p=s.create_plan(local,enabled=True);authorize((s,now,local,p),license_version='local-read-v1')
    run=s.trigger(p['plan_id'],'first');Worker(s).run_once()
    assert s.run(run['execution_id'])['status']=='completed' and s.effects(run['execution_id'])==1
    now[0]+=timedelta(seconds=2)
    run=s.trigger(p['plan_id'],'second');Worker(s).run_once()
    assert s.run(run['execution_id'])['status']=='skip_unchanged' and s.effects(run['execution_id'])==0


def test_failed_attempt_has_no_automatic_retry(setup):
    s,now,spec,plan=setup;authorize(setup)
    s.trigger(plan['plan_id'],'fail');r=s.claim('one')
    s.finish(r['execution_id'],r['lease_token'],'failed','handler_failed')
    now[0]+=timedelta(seconds=2)
    assert not Worker(s).run_once() and len(s.history(plan['plan_id']))==1


def test_request_acknowledgment_and_checkpoint_are_atomic(setup):
    s,now,spec,plan=setup;authorize(setup)
    s.trigger(plan['plan_id'],'ack');r=s.claim('w',lease_seconds=2);ctx=ExecutionContext(s,r)
    ticket=ctx.reserve_request('fixture_request',0)
    ledger=s.ledger(r['execution_id'],r['lease_token']);ledger.finish(ticket,'ok')
    s.acknowledge_request(r['execution_id'],r['lease_token'],ticket,{'step':1},1)
    now[0]+=timedelta(seconds=3);s.recover()
    run=s.run(r['execution_id'])
    assert run['status']=='queued' and run['checkpoint']=={'step':1}


def test_processing_limit_cannot_be_exceeded_by_multiple_steps(setup):
    s,now,spec,plan=setup
    spec=spec.model_copy(update={'limits':PlanLimits(max_requests=0,max_records=1)})
    p=s.update_plan(plan['plan_id'],spec,expected_revision=1);authorize((s,now,spec,p))
    r=s.trigger(p['plan_id'],'record-cap');Worker(s).run_once()
    assert s.run(r['execution_id'])['status']=='failed'
    assert s.effects(r['execution_id'])==1


def test_new_occurrence_cannot_bypass_uncertain_request(setup):
    s,now,spec,plan=setup;authorize(setup)
    s.trigger(plan['plan_id'],'uncertain');r=s.claim('w',lease_seconds=2)
    ExecutionContext(s,r).reserve_request('fixture_request',0)
    now[0]+=timedelta(seconds=3);s.recover()
    newer=s.trigger(plan['plan_id'],'new-id-does-not-reset')
    Worker(s).run_once()
    assert s.run(newer['execution_id'])['status']=='blocked'
    assert s.run(newer['execution_id'])['error_code']=='unsafe_resume'
    assert s.budget()['requests']==1


def test_local_query_cannot_process_an_unselected_industry(setup,source_stores):
    s,now,spec,plan=setup
    local=spec.model_copy(update={'handler':'local_query','provider':'sg_acra',
        'source_database':str(source_stores['database'].resolve()),'osm_database':str(source_stores['osm_database'].resolve()),
        'scope':spec.scope.model_copy(update={'providers':['sg_acra'],'industries':['concrete_products_manufacturer']})})
    p=s.create_plan(local,enabled=True);authorize((s,now,local,p),license_version='local-read-v1')
    run=s.trigger(p['plan_id'],'filtered');Worker(s).run_once()
    assert s.effects(run['execution_id'])==0


def test_partial_local_page_is_never_skip_unchanged(setup,source_stores,monkeypatch):
    from verdantrock_leads.lead_collection.service import LeadCollectionService
    s,now,spec,plan=setup
    local=spec.model_copy(update={'handler':'local_query','provider':'sg_acra',
        'source_database':str(source_stores['database'].resolve()),'osm_database':str(source_stores['osm_database'].resolve()),
        'scope':spec.scope.model_copy(update={'providers':['sg_acra']})})
    p=s.create_plan(local,enabled=True);authorize((s,now,local,p),license_version='local-read-v1')
    s.trigger(p['plan_id'],'complete');Worker(s).run_once()
    original=LeadCollectionService.query
    monkeypatch.setattr(LeadCollectionService,'query',lambda self,q:original(self,q).model_copy(update={'partial':True,'total':None}))
    now[0]+=timedelta(seconds=2)
    r=s.trigger(p['plan_id'],'partial');Worker(s).run_once()
    assert s.run(r['execution_id'])['status']=='partial'
