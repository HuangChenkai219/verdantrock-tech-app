"""The standing execution path uses a no-socket transport and temporary SQLite."""
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from datetime import date, timedelta
import multiprocessing
from threading import Event

import pytest

from test_d26_2_standing import Harness
from verdantrock_leads.worker.contracts import TaskSpec, WorkerError
from verdantrock_leads.worker.runtime import ExecutionContext, Worker
from verdantrock_leads.worker.service import WorkerService
from verdantrock_leads.worker.store import Store


@pytest.fixture
def env(tmp_path, monkeypatch):
    def no_network(*args, **kwargs):
        pytest.fail('D26.4 must never connect to a socket')
    monkeypatch.setattr('socket.socket.connect',no_network)
    monkeypatch.setattr('socket.socket.connect_ex',no_network)
    root=tmp_path/'management'
    root.mkdir()
    m=Harness(root)
    evidence=m.apply('standing_evidence',{'evidence':m.evidence()})[0]['result']
    draft=m.apply('standing_draft',{'terms':m.terms(evidence,valid_until=m.time(days=6))})[0]['result']
    active=m.change('activate',m.change('approve',m.change('submit',draft),reason='fixture'))
    path=tmp_path/'worker.sqlite3'
    Store.create(path).install_usage_governance(synthetic_company='company')
    service=WorkerService(path,clock=lambda:m.now)
    from verdantrock_leads.worker.execution_fence import ExecutionFence, FixtureRoute, SyntheticTransport
    route=FixtureRoute(product='registry',dataset='sample',account='fixture-account',operation='query',sku='query')
    transport=SyntheticTransport()
    fence=ExecutionFence(service,m.runtime,route,transport)
    service.set_source_policy('fixture',approved=True,license_version=m.manifest['source_policy_sha256'])
    spec=TaskSpec.model_validate(dict(scope=dict(country_code='SG',region='west',industries=['ready_mix'],
        providers=['fixture'],purposes=['registry_identity']),provider='fixture',handler='offline_fixture',
        schedule=dict(anchor_date=date(2030,1,2),local_time='00:00:00'),
        limits=dict(max_requests=1,max_records=1,max_cost_usd=0)))
    fence.ledger.record_region('SG','west')
    fence.ledger.approve_price('fixture','query','free-v1',0,review_sha256='3'*64)
    plan=fence.create_plan(spec,grant_id=active['id'],employee_id=m.owner,publication_id=m.publication['id'])
    with service.store.connect() as con:
        r=con.execute('SELECT * FROM worker_plans WHERE id=?',(plan['plan_id'],)).fetchone()
        keys=fence.bucket_keys(con,r)
    for dim,key in keys:
        fence.ledger.set_limit(dim,key,requests_total=50,cost_total_microusd=0,concurrency=10)
    return m,service,fence,transport,plan['plan_id'],active


def claimed(env, key='manual-one'):
    _,service,_,_,plan,_=env
    run=service.trigger(plan,key)
    claimed=service.claim('test-worker')
    assert claimed['execution_id']==run['execution_id']
    return ExecutionContext(service,claimed)


def test_worker_executes_original_run_and_replay_only_reads(env):
    _,service,fence,transport,plan,_=env
    first=service.trigger(plan,'original')
    assert Worker(service).run_once()
    after=service.run(first['execution_id'])
    assert after['status']=='completed' and after['receipt']['actual_requests']==0
    receipt=fence.receipt(first['execution_id'])
    assert receipt['request']['state']=='CONFIRMED'
    assert transport.count==1
    assert service.trigger(plan,'original')['execution_id']==first['execution_id']
    assert not Worker(service).run_once()
    assert transport.count==1 and fence.ledger.summary('company','company')['requests_charged']==1


def test_owner_revoke_between_intent_and_handoff_never_reaches_transport(env):
    m,_,fence,transport,_,active=env
    context=claimed(env)
    ticket=fence.prepare(context)
    m.change('revoke',active,reason='stop before handoff')
    with pytest.raises(WorkerError,match='authorization_revoked'):
        fence.handoff(context,ticket)
    assert transport.count==0
    assert fence.receipt(context.execution_id)['request']['handed_off'] is False


def test_handoff_timeout_reopens_with_original_usage(env):
    m,service,fence,transport,plan,_=env
    transport.outcome='timeout'
    run=service.trigger(plan,'timed-out')
    assert Worker(service).run_once()
    state=service.run(run['execution_id'])
    assert state['status']=='needs_reconciliation'
    receipt=fence.receipt(run['execution_id'])
    assert receipt['request']['state']=='UNKNOWN' and receipt['request']['handed_off']
    from verdantrock_leads.worker.execution_fence import ExecutionFence, SyntheticTransport
    reopened=WorkerService(service.path,clock=lambda:m.now)
    restarted=ExecutionFence(reopened,m.runtime,fence.route,SyntheticTransport())
    assert restarted.receipt(run['execution_id'])['request']==receipt['request']
    assert service.trigger(plan,'timed-out')['execution_id']==run['execution_id']
    assert transport.count==1 and restarted.transport.count==0


@pytest.mark.parametrize(('change','code'),[
    ('pause','authorization_paused'),('revoke','authorization_revoked'),('expire','authorization_expired'),
    ('decision','authorization_revoked'),('policy','authorization_revoked'),
    ('publication','configuration_changed'),('evidence','configuration_changed'),
    ('employee','authorization_scope'),('source','source_rights'),('price','price_unapproved'),
])
def test_current_authority_change_blocks_new_enqueue(env,change,code):
    m,service,fence,transport,plan,active=env
    if change in {'pause','revoke'}:
        m.change(change,active,reason='synthetic operator stop')
    elif change=='expire':
        m.now+=timedelta(days=6)
    elif change in {'decision','policy'}:
        target=m.policy if change=='policy' else m.service.get(active['owner_decision_id'])
        m.apply('revoke',dict(target_id=target['id'],revision=target['revision'],reason='synthetic stop'))
    elif change=='publication':
        with m.service.connect(True) as con:
            m.service._update(con,m.publication,dict(m.publication['value'],status='revoked'))
    elif change=='evidence':
        m.apply('standing_evidence',dict(evidence=m.evidence(evidence_version='evidence-v2'),
            previous=active['terms']['evidence']))
    elif change=='employee':
        with m.service.connect(True) as con:
            employee=m.service.get(m.owner,con=con)
            m.service._update(con,employee,dict(employee['value'],enabled=False))
    elif change=='source':
        service.set_source_policy('fixture',approved=False,license_version='changed')
    else:
        fence.hold_price('free-v1')
    with pytest.raises(WorkerError,match=code):
        service.trigger(plan,'blocked')
    assert transport.count==0 and fence.ledger.summary('company','company')['requests_charged']==0


@pytest.mark.parametrize(('changes','error'),[
    ({'country_code':'MY'},'authorization_scope'),
    ({'region':'east'},'authorization_scope'),
    ({'provider':'sg_acra'},'real_network_disabled'),
])
def test_unapproved_plan_scope_rolls_back_creation(env,changes,error):
    m,service,fence,_,plan,active=env
    raw=service.plan(plan)['spec']
    if 'provider' in changes:
        raw['provider']='sg_acra'
        raw['scope']['providers']=['sg_acra']
        raw['handler']='provider'
    else:
        raw['scope'].update(changes)
    with pytest.raises(WorkerError,match=error):
        fence.create_plan(TaskSpec.model_validate(raw),grant_id=active['id'],employee_id=m.owner,
                          publication_id=m.publication['id'])
    assert len(service.plans())==1


@pytest.mark.parametrize(('limits','code'),[
    ({'requests_total':0},'request_budget'),({'concurrency':0},'concurrency_budget')
])
def test_budget_blocks_before_original_fact_exists(env,limits,code):
    _,service,fence,transport,plan,_=env
    fence.ledger.set_limit('account','fixture-account',**limits)
    run=service.trigger(plan,'blocked-budget')
    assert Worker(service).run_once()
    assert service.run(run['execution_id'])['error_code']==code
    assert transport.count==0 and fence.ledger.summary('company','company')['requests_charged']==0


@pytest.mark.parametrize(('change','code'),[
    ('price','price_unapproved'),('budget','request_budget'),('plan','plan_paused'),
    ('worker','run_paused'),('tamper','unsafe_resume')
])
def test_handoff_revalidates_after_intent(env,change,code):
    _,service,fence,transport,plan,_=env
    context=claimed(env)
    ticket=fence.prepare(context)
    if change=='price':
        fence.hold_price('free-v1')
    elif change=='budget':
        fence.ledger.set_limit('account','fixture-account',requests_total=0)
    elif change=='plan':
        service.set_enabled(plan,False)
    elif change=='worker':
        service.pause_run(context.execution_id)
    else:
        ticket=replace(ticket,usage_id=ticket.usage_id+1)
    with pytest.raises(WorkerError,match=code):
        fence.handoff(context,ticket)
    assert transport.count==0


def test_existing_pause_resume_and_auto_toggle_share_budget_without_owner_prompt(env):
    m,service,fence,transport,plan,active=env
    fence.set_automatic(False)
    assert service.tick()==[]
    manual=service.trigger(plan,'manual-while-auto-off')
    paused=m.change('pause',active,reason='pause approved source')
    assert service.claim('first-worker') is None
    assert service.run(manual['execution_id'])['status']=='queued'
    m.change('resume',paused)
    assert Worker(service).run_once()
    fence.ledger.set_limit('company','company',requests_total=1)
    fence.set_automatic(True)
    m.now+=timedelta(days=1)  # No fresh Windows Owner session remains.
    auto_ids=service.tick()
    assert len(auto_ids)==1
    assert Worker(service).run_once()
    assert service.run(auto_ids[0])['error_code']=='request_budget'
    assert transport.count==1


def test_committed_handoff_survives_revoke_and_confirms_only_original(env):
    m,_,fence,transport,_,active=env
    context=claimed(env)
    ticket=fence.prepare(context)
    handle=fence.handoff(context,ticket)
    m.change('revoke',active,reason='after handoff')
    with pytest.raises(WorkerError,match='unsafe_resume'):
        fence.complete(context.execution_id,replace(handle,outcome='provider_failure'))
    assert fence.complete(context.execution_id,handle)=='success'
    assert fence.complete(context.execution_id,handle)=='success'
    assert fence.receipt(context.execution_id)['request']['usage_id']==ticket.usage_id
    assert transport.count==1


def test_handoff_serializes_concurrent_revocation_and_ticket_replay(env,monkeypatch):
    m,_,fence,transport,_,active=env
    context=claimed(env)
    ticket=fence.prepare(context)
    entered,attempted,release=Event(),Event(),Event()
    order=[]
    original=transport.handoff

    def controlled(ticket):
        entered.set()
        assert release.wait(8)
        order.append('handoff')
        return original(ticket)

    def revoke():
        attempted.set()
        m.change('revoke',active,reason='racing revoke')
        order.append('revoked')

    monkeypatch.setattr(transport,'handoff',controlled)
    with ThreadPoolExecutor(2) as pool:
        delivery=pool.submit(fence.handoff,context,ticket)
        assert entered.wait(8)
        revocation=pool.submit(revoke)
        try:
            assert attempted.wait(8) and not revocation.done()
        finally:
            release.set()
        delivery.result(timeout=10)
        revocation.result(timeout=10)
    assert order==['handoff','revoked']
    with pytest.raises(WorkerError,match='authorization_revoked'):
        fence.handoff(context,ticket)
    assert transport.count==1


def test_interruption_after_intent_requires_reconciliation_not_resend(env):
    m,service,fence,transport,plan,_=env
    context=claimed(env)
    ticket=fence.prepare(context)
    m.now+=timedelta(seconds=31)
    assert service.recover()==1
    assert service.run(context.execution_id)['status']=='needs_reconciliation'
    assert fence.receipt(context.execution_id)['request']['state']=='UNKNOWN'
    with pytest.raises(WorkerError,match='lease_lost'):
        fence.handoff(context,ticket)
    m.now+=timedelta(days=1)
    service.trigger(plan,'different-task-key-next-day')
    assert Worker(service).run_once()
    assert transport.count==0 and fence.ledger.summary('company','company')['requests_charged']==1


def test_reserved_only_recovery_uses_same_usage(env,monkeypatch):
    m,service,fence,transport,_,_=env
    context=claimed(env)
    with monkeypatch.context() as patch:
        def interrupted(*args,**kwargs):
            raise RuntimeError('fixture process lost')
        patch.setattr(fence.ledger,'transition',interrupted)
        with pytest.raises(RuntimeError,match='fixture process lost'):
            fence.prepare(context)
    before=fence.receipt(context.execution_id)['request']
    assert before['state']=='RESERVED'
    m.now+=timedelta(seconds=31)
    assert service.recover()==1
    assert Worker(service).run_once()
    after=fence.receipt(context.execution_id)['request']
    assert after['state']=='CONFIRMED' and after['usage_id']==before['usage_id']
    assert transport.count==1


def test_two_worker_instances_share_leases_and_authority(env):
    m,service,fence,transport,plan,_=env
    from verdantrock_leads.worker.execution_fence import ExecutionFence, SyntheticTransport
    other=WorkerService(service.path,clock=lambda:m.now)
    alternate=SyntheticTransport()
    ExecutionFence(other,m.runtime,fence.route,alternate)
    run=service.trigger(plan,'single-occurrence')
    with ThreadPoolExecutor(2) as pool:
        outcomes=list(pool.map(lambda worker:worker.run_once(),[Worker(service),Worker(other)]))
    assert outcomes.count(True)==1
    assert transport.count+alternate.count==1
    assert fence.receipt(run['execution_id'])['request']['state']=='CONFIRMED'


def test_untrusted_transport_and_second_ledger_fail_closed(env,tmp_path):
    m,_,fence,_,_,_=env
    from verdantrock_leads.worker.execution_fence import ExecutionFence, SyntheticTransport
    path=tmp_path/'second.sqlite3'
    Store.create(path).install_usage_governance(synthetic_company='company')
    service=WorkerService(path,clock=lambda:m.now)
    with pytest.raises(WorkerError,match='real_network_disabled'):
        ExecutionFence(service,m.runtime,fence.route,object())
    with pytest.raises(WorkerError,match='authority_path_mismatch'):
        ExecutionFence(service,m.runtime,fence.route,SyntheticTransport())


def _isolated_worker(path, host, manifest, route, now, barrier, results):
    from verdantrock_leads.management.owner_runtime import OwnerRuntime
    from verdantrock_leads.management.service import ManagementService
    from verdantrock_leads.worker.execution_fence import ExecutionFence, SyntheticTransport
    m3=ManagementService(host.workspace_path/'management.db',isolated_root=host.workspace_path)
    runtime=OwnerRuntime(m3,host,policy_document_sha256='c'*64,code_sha256='d'*64,
                         clock=lambda:now,standing_manifests=[manifest])
    service=WorkerService(path,clock=lambda:now)
    transport=SyntheticTransport()
    ExecutionFence(service,runtime,route,transport)
    barrier.wait(timeout=20)
    results.put((Worker(service).run_once(),transport.count))


def test_independent_worker_processes_cannot_duplicate_handoff(env):
    m,service,fence,_,plan,_=env
    run=service.trigger(plan,'single-process-shared-occurrence')
    ctx=multiprocessing.get_context('spawn')
    barrier,results=ctx.Barrier(2),ctx.Queue()
    workers=[ctx.Process(target=_isolated_worker,
        args=(service.path,m.host,m.manifest,fence.route,m.now,barrier,results)) for _ in range(2)]
    for worker in workers:
        worker.start()
    try:
        actual=[results.get(timeout=30) for _ in workers]
        assert sorted(actual)==[(False,0),(True,1)]
    finally:
        for worker in workers:
            worker.join(10)
            if worker.is_alive():
                worker.terminate()
                worker.join(10)
    assert all(worker.exitcode==0 for worker in workers)
    assert fence.receipt(run['execution_id'])['request']['state']=='CONFIRMED'
    assert fence.ledger.summary('company','company')['requests_charged']==1


def test_ungoverned_worker_cannot_change_prepared_queue(env):
    m,service,fence,transport,_,_=env
    context=claimed(env)
    ticket=fence.prepare(context)
    m.now+=timedelta(seconds=31)
    plain=WorkerService(service.path,clock=lambda:m.now)
    for action in (plain.tick,lambda:plain.claim('unconfigured'),plain.recover):
        with pytest.raises(WorkerError,match='real_network_disabled'):
            action()
    assert plain.run(context.execution_id)['status']=='running'
    assert fence.receipt(context.execution_id)['request']['usage_id']==ticket.usage_id
    assert transport.count==0
