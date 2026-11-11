"""Fixed-clock D26.3 tests. The governed transport is only an evidence fixture."""
from datetime import datetime, timedelta, timezone
from hashlib import sha256
import multiprocessing
import os
import sqlite3
from uuid import uuid4

import pytest

from verdantrock_leads.multi_source.types import ProviderError
from verdantrock_leads.worker.store import Store

NOW = datetime(2030, 1, 31, 23, 59, tzinfo=timezone.utc)
OWNER = '10000000-0000-0000-0000-000000000001'
STAFF = '10000000-0000-0000-0000-000000000002'
GRANT = '20000000-0000-0000-0000-000000000001'
PUBLICATION = '30000000-0000-0000-0000-000000000001'
RELEASE_DECISION = '40000000-0000-0000-0000-000000000001'


def binding(country='SG', *, employee=OWNER, trigger='manual', region='west', revision='1',
            task='task-a', run='run-a'):
    return dict(company='company', provider='fixture', product='registry', account='account-a',
        dataset='sample', country=country, region=region, employee=employee, role='researcher',
        task=task, run=run, trigger=trigger, plan='plan-a' if trigger=='automatic' else None,
        publication_id=PUBLICATION, publication_revision='2',
        grant=dict(synthetic=True, id=GRANT, revision=revision, policy_revision='3',
            provider='fixture', product='registry', dataset='sample', price_version='fixture-price',
            operations=['lookup'],
            regions={'SG':['west','park'], 'MY':['west']}, subjects={'employees':[OWNER,STAFF],'roles':[]},
            publications=[{'id':PUBLICATION,'revision':'2'}],
            valid_from=(NOW-timedelta(days=1)).isoformat(), valid_until=(NOW+timedelta(days=7)).isoformat(),
            budget=dict(requests_per_run=20, requests_per_day=50, requests_per_month=100, requests_total=200,
                cost_per_run_microusd=500, cost_per_day_microusd=1000, cost_per_month_microusd=2000,
                cost_total_microusd=4000, concurrency=8, minimum_interval_seconds=1)))


def verify_fixture_evidence(usage_id, operation_id, state, evidence):
    expected=sha256((operation_id+state).encode()).hexdigest()
    return (evidence['sha256']==expected
            and (state!='RELEASED' or evidence['decision_id']==RELEASE_DECISION))


def open_governance(path, now=NOW):
    return Store(path).governed_usage(clock=lambda: now,evidence_verifier=verify_fixture_evidence)


@pytest.fixture
def env(tmp_path, monkeypatch):
    def offline(*args, **kwargs):
        pytest.fail('synthetic budget tests must not open sockets')
    monkeypatch.setattr('socket.socket.connect', offline)
    monkeypatch.setattr('socket.socket.connect_ex', offline)
    path = tmp_path/'worker.sqlite3'
    store = Store.create(path)
    store.install_usage_governance(synthetic_company='company')
    ledger = open_governance(path)
    ledger.record_region('SG','west')
    ledger.record_region('SG','park',parent='west')
    ledger.record_region('MY','west')
    ledger.approve_price('fixture','query','fixture-price',10,review_sha256='1'*64)
    for request in (binding(), binding('MY',employee=STAFF,trigger='automatic',task='task-b',run='run-b'),
                    binding(region='park',task='task-c',run='run-c')):
        for dimension,key in ledger.buckets(request):
            ledger.set_limit(dimension,key,requests_total=100,cost_total_microusd=10000,concurrency=50)
    return path,ledger


def reserve(ledger, bound, key=None, request=None, sku='query'):
    key=key or str(uuid4())
    return ledger.reserve(bound,operation_id=key,operation='lookup',sku=sku,
                          request_sha256=sha256((request or key).encode()).hexdigest())


def event(ledger, row, state, *, source='synthetic_transport', decision=None, amount=None):
    return ledger.transition(row['usage_id'],state,operation_id=row['operation_id'],
        evidence_sha256=sha256((row['operation_id']+state).encode()).hexdigest(),
        evidence_source=source, decision_id=decision, amount_microusd=amount)


def test_reservation_is_single_fact_and_idempotent(env):
    path,ledger=env
    key=str(uuid4())
    first=reserve(ledger,binding(),key)
    assert reserve(open_governance(path),binding(),key)==first
    assert first['state']=='RESERVED' and first['estimate_microusd']==10
    with pytest.raises(ProviderError,match='operation_conflict'):
        reserve(ledger,binding(),key,request='different')
    with Store(path).connect() as con:
        assert con.execute('SELECT count(*) FROM provider_usage').fetchone()[0]==1


def test_unknown_fences_rekey_and_release_requires_trusted_evidence(env):
    path,ledger=env
    first=reserve(ledger,binding(),request='same logical lookup')
    event(ledger,first,'SEND_INTENT')
    event(ledger,first,'UNKNOWN',source='synthetic_reconciler')
    reopened=open_governance(path)
    assert reopened.request(first['usage_id'])['state']=='UNKNOWN'
    with pytest.raises(ProviderError,match='unresolved_request'):
        reserve(reopened,binding('MY',employee=STAFF,trigger='automatic',task='task-b',run='run-b'),
                request='same logical lookup')
    with pytest.raises(ProviderError,match='unresolved_request'):
        reserve(reopened,binding(),request='different lookup on an unresolved run')
    with pytest.raises(ProviderError,match='release_evidence_required'):
        event(reopened,first,'RELEASED')
    with pytest.raises(ProviderError,match='release_evidence_required'):
        event(reopened,first,'RELEASED',source='synthetic_reconciler',decision=str(uuid4()))
    released=event(reopened,first,'RELEASED',source='synthetic_reconciler',decision=RELEASE_DECISION)
    assert released['state']=='RELEASED'
    assert reopened.summary('company','company')['released']==1


def test_handoff_confirmed_failure_and_delayed_billing(env):
    path,ledger=env
    row=reserve(ledger,binding())
    event(ledger,row,'SEND_INTENT')
    event(ledger,row,'HANDED_OFF')
    event(ledger,row,'UNKNOWN',source='synthetic_reconciler')
    with pytest.raises(ProviderError,match='release_evidence_required'):
        event(ledger,row,'RELEASED',source='synthetic_reconciler',decision=RELEASE_DECISION)
    ledger.transition(row['usage_id'],'CONFIRMED',operation_id=row['operation_id'],
        evidence_sha256=sha256((row['operation_id']+'CONFIRMED').encode()).hexdigest(),
        evidence_source='synthetic_reconciler',outcome='provider_failure')
    view=ledger.summary('account','account-a')
    assert (view['sent'],view['confirmed'],view['reserved_microusd'],view['actual_microusd'])==(1,1,10,None)
    assert view['real_sent']==view['net_new']==0
    reopened=open_governance(path)
    settled=event(reopened,row,'SETTLED',source='synthetic_reconciler',amount=13)
    assert settled['state']=='SETTLED' and reopened.summary('company','company')['actual_microusd']==13
    assert event(reopened,row,'SETTLED',source='synthetic_reconciler',amount=13)==settled


def _process_reserve(path, payload, barrier, results):
    ledger=open_governance(path)
    barrier.wait(timeout=20)
    try:
        results.put(('success',reserve(ledger,payload)['usage_id']))
    except ProviderError as error:
        results.put(('blocked',error.code))


@pytest.mark.parametrize(('caps','reason'), [
    ({'requests_total':1},'request_budget'),
    ({'concurrency':1},'concurrency_budget'),
])
def test_two_processes_contend_for_shared_account(env,caps,reason):
    path,ledger=env
    ledger.set_limit('account','account-a',**caps)
    ctx=multiprocessing.get_context('spawn')
    barrier,results=ctx.Barrier(2),ctx.Queue()
    payloads=(binding(),binding('MY',employee=STAFF,trigger='automatic',task='task-b',run='run-b'))
    workers=[ctx.Process(target=_process_reserve,args=(path,payload,barrier,results)) for payload in payloads]
    for worker in workers:
        worker.start()
    try:
        actual=[results.get(timeout=25) for _ in workers]
        assert sorted(item[0] for item in actual)==['blocked','success']
        assert ('blocked',reason) in actual
        assert ledger.summary('account','account-a')['requests_charged']==1
    finally:
        for worker in workers:
            worker.join(10)
            if worker.is_alive():
                worker.terminate()
                worker.join(10)
    assert all(worker.exitcode==0 for worker in workers)


def test_parent_region_and_missing_dimension_intersect(env):
    _,ledger=env
    ledger.set_limit('region','SG:west',requests_total=1)
    reserve(ledger,binding(region='park',task='task-c',run='run-c'))
    assert ledger.summary('region','SG:park')['requests_charged']==1
    assert ledger.summary('region','SG:west')['requests_charged']==1
    with pytest.raises(ProviderError,match='request_budget'):
        reserve(ledger,binding())
    with pytest.raises(ProviderError,match='budget_policy_missing'):
        reserve(ledger,binding('MY',task='unconfigured-task',run='unconfigured-run'))
    assert ledger.summary('company','company')['requests_charged']==1


def test_utc_day_month_and_cost_limits(env):
    path,ledger=env
    ledger.set_limit('account','account-a',requests_daily=1,requests_monthly=1,cost_total_microusd=20)
    reserve(open_governance(path,NOW-timedelta(days=1)),binding())
    with pytest.raises(ProviderError,match='request_budget'):
        reserve(ledger,binding())
    feb=open_governance(path,NOW+timedelta(minutes=1))
    reserve(feb,binding())
    assert feb.summary('account','account-a')['periods_utc']==dict(
        daily={'requests':1,'charged_microusd':10},monthly={'requests':1,'charged_microusd':10},
        total={'requests':2,'charged_microusd':20})
    next_day=open_governance(path,NOW+timedelta(days=2))
    ledger.set_limit('account','account-a',requests_daily=1,cost_total_microusd=20)
    with pytest.raises(ProviderError,match='cost_budget'):
        reserve(next_day,binding())


def test_grant_renewal_keeps_stable_cumulative_bucket(env):
    _,ledger=env
    original=binding()
    original['grant']['budget'].update(requests_per_run=1,requests_per_day=1,
                                       requests_per_month=1,requests_total=1)
    reserve(ledger,original)
    renewed=binding('MY',employee=STAFF,trigger='automatic',task='task-b',run='run-b',revision='2')
    renewed['grant']['budget'].update(original['grant']['budget'])
    with pytest.raises(ProviderError,match='request_budget'):
        reserve(ledger,renewed)
    assert ledger.summary('grant_revision',f'{GRANT}:1')['requests_charged']==1
    assert ledger.summary('grant_revision',f'{GRANT}:2')['requests_charged']==0
    assert ledger.summary('grant',GRANT)['requests_charged']==1


def test_price_is_immutable_and_unknown_sku_or_version_cannot_reserve(env):
    _,ledger=env
    with pytest.raises(ProviderError,match='budget_definition_conflict'):
        ledger.approve_price('fixture','query','fixture-price',0,review_sha256='1'*64)
    with pytest.raises(ProviderError,match='budget_definition_conflict'):
        ledger.approve_price('fixture','query','fixture-price',10,review_sha256='2'*64)
    with pytest.raises(ProviderError,match='price_unapproved'):
        reserve(ledger,binding(),sku='unreviewed')
    changed=binding()
    changed['grant']['price_version']='unapproved-v2'
    with pytest.raises(ProviderError,match='price_unapproved'):
        reserve(ledger,changed)
    with pytest.raises(ProviderError,match='invalid_price'):
        ledger.approve_price('fixture','query','other-price',1.01,review_sha256='1'*64)
    assert ledger.summary('company','company')['requests_charged']==0


def test_unverified_proof_cannot_release_or_claim_handoff(env):
    path,ledger=env
    row=reserve(ledger,binding())
    no_verifier=Store(path).governed_usage(clock=lambda:NOW)
    event(no_verifier,row,'SEND_INTENT')
    with pytest.raises(ProviderError,match='usage_evidence_required'):
        event(no_verifier,row,'HANDED_OFF')
    with pytest.raises(ProviderError,match='release_evidence_required'):
        event(no_verifier,row,'RELEASED',source='synthetic_reconciler',decision=RELEASE_DECISION)
    assert ledger.request(row['usage_id'])['state']=='SEND_INTENT'


def test_scope_filters_and_operation_receipt_are_not_cross_country(env):
    _,ledger=env
    first=reserve(ledger,binding())
    second=reserve(ledger,binding('MY',employee=STAFF,trigger='automatic',task='task-b',run='run-b'))
    assert ledger.summary('company','company',countries=['SG'])['requests_charged']==1
    detail=ledger.summary('operation',first['operation_id'],countries=['SG'])
    assert detail['request']==first
    assert set(detail['binding']['grant']['regions'])=={'SG'}
    assert 'subjects' not in detail['binding']['grant']
    assert ledger.summary('manual','task-a')['requests_charged']==1
    assert ledger.summary('plan','plan-a')['requests_charged']==1
    for dimension,key in [('usage',str(second['usage_id'])),('operation',second['operation_id'])]:
        with pytest.raises(ProviderError,match='usage_not_found'):
            ledger.summary(dimension,key,countries=['SG'])
    with pytest.raises(ProviderError,match='budget_scope_denied'):
        ledger.summary('country','MY',countries=['SG'])


def _crash_after_fact(path):
    from verdantrock_leads.worker import usage_governance
    original=usage_governance.insert_usage

    def interrupted(*args):
        original(*args)
        os._exit(73)

    usage_governance.insert_usage=interrupted
    reserve(open_governance(path),binding())


def test_process_death_after_fact_insert_rolls_back_everything(env):
    path,ledger=env
    process=multiprocessing.get_context('spawn').Process(target=_crash_after_fact,args=(path,))
    process.start()
    try:
        process.join(25)
        assert process.exitcode==73
    finally:
        if process.is_alive():
            process.terminate()
            process.join(10)
    with Store(path).connect() as con:
        for table in ('provider_usage','usage_request_context','usage_request_buckets','usage_request_events'):
            assert con.execute(f'SELECT count(*) FROM {table}').fetchone()[0]==0
    assert reserve(ledger,binding())['state']=='RESERVED'


def test_legacy_migration_retains_rows_and_cannot_activate_with_history(tmp_path):
    from verdantrock_leads.multi_source.config import Limits
    from verdantrock_leads.multi_source.usage import UsageLedger
    from verdantrock_leads.worker.contracts import WorkerError
    from verdantrock_leads.worker.service import WorkerService

    path=tmp_path/'worker.sqlite3'
    store=Store.create(path)
    legacy=UsageLedger(path,initialize=False,clock=lambda:NOW)
    limits=Limits(max_requests_per_run=3,max_requests_per_day=3,monthly_budget_usd=0)
    legacy.reserve('fixture','legacy-run','fixture_request','offline_simulation',0,limits)
    with store.connect() as con:
        before=[tuple(r) for r in con.execute('SELECT * FROM provider_usage')]
    store.install_usage_governance()
    store.install_usage_governance()
    with pytest.raises(WorkerError,match='protected_database'):
        store.install_usage_governance(synthetic_company='company')
    with pytest.raises(ProviderError,match='usage_governance_unconfigured'):
        store.governed_usage()
    with store.connect() as con:
        assert [tuple(r) for r in con.execute('SELECT * FROM provider_usage')]==before
        assert con.execute('SELECT version_num FROM alembic_version').fetchone()[0]=='worker0005'
    legacy.reserve('fixture','legacy-run','fixture_request','offline_simulation',0,limits)
    assert WorkerService(path).budget()['requests']==2


def test_legacy_writers_cannot_bypass_governed_authority(env):
    from verdantrock_leads.multi_source.config import Limits
    from verdantrock_leads.multi_source.usage import UsageLedger

    path,ledger=env
    row=reserve(ledger,binding())
    legacy=UsageLedger(path,initialize=False,clock=lambda:NOW)
    with pytest.raises(ProviderError,match='usage_governed_writer_required'):
        legacy.reserve('fixture','other-run','fixture_request','offline_simulation',0,
                       Limits(max_requests_per_run=3,max_requests_per_day=3,monthly_budget_usd=0))
    with pytest.raises(ProviderError,match='usage_governed_writer_required'):
        legacy.finish(row['usage_id'],'ok')
    with Store(path).connect(True) as con:
        with pytest.raises(sqlite3.IntegrityError,match='usage_fact_immutable'):
            con.execute('UPDATE provider_usage SET status=? WHERE id=?',('ok',row['usage_id']))
    assert ledger.summary('company','company')['requests_charged']==1


def test_reserve_using_real_d262_fixture_snapshot(env,tmp_path):
    from test_d26_2_standing import Harness
    from verdantrock_leads.worker.usage_policy import SyntheticGrant

    _,ledger=env
    root=tmp_path/'m3'
    root.mkdir()
    owner=Harness(root)
    evidence=owner.apply('standing_evidence',{'evidence':owner.evidence()})[0]['result']
    draft=owner.apply('standing_draft',{'terms':owner.terms(evidence)})[0]['result']
    approved=owner.change('approve',owner.change('submit',draft),reason='fixture budget integration')
    active=owner.change('activate',approved)
    reference=SyntheticGrant.from_standing(active,evidence)
    bound=binding(employee=owner.owner)
    bound.update(grant=reference.model_dump(mode='json'),publication_id=owner.publication['id'],
                 publication_revision=owner.publication['revision'])
    ledger.approve_price('fixture','query','free-v1',0,review_sha256='1'*64)
    for dimension,key in ledger.buckets(bound):
        ledger.set_limit(dimension,key,requests_total=100,cost_total_microusd=10000,concurrency=50)
    fixed=open_governance(env[0],owner.now)
    receipt=fixed.reserve(bound,operation_id=str(uuid4()),operation='query',sku='query',request_sha256='b'*64)
    assert receipt['estimate_microusd']==0 and receipt['state']=='RESERVED'
    detail=fixed.summary('usage',str(receipt['usage_id']))
    assert detail['binding']['grant']['revision']==active['revision']
    assert detail['binding']['grant']['policy_revision']==owner.policy['revision']
    assert active['worker_execution_ref'] is None


def test_existing_budget_route_filters_and_keeps_default_contract(env):
    from starlette.requests import Request
    from verdantrock_leads.api.app import create_app
    from verdantrock_leads.api.auth import ApiError, Principal
    from verdantrock_leads.worker.service import WorkerService

    path,ledger=env
    first=reserve(ledger,binding())
    second=reserve(ledger,binding('MY',employee=STAFF,trigger='automatic',task='task-b',run='run-b'))
    app=create_app()
    app.state.worker=WorkerService(path,clock=lambda:NOW)
    endpoint=next(r.endpoint for r in app.routes if r.path=='/v1/worker/budget')
    request=Request({'type':'http'})
    request.state.request_id='fixture'
    principal=Principal(employee_id=OWNER,role='admin',countries=['SG'])
    legacy=endpoint(request,principal)['data']
    assert legacy['requests']==0 and legacy['governed_view_available']
    view=endpoint(request,principal,'operation',first['operation_id'])['data']
    assert view['request']==first and view['net_new']==0
    with pytest.raises(ApiError,match='usage_not_found'):
        endpoint(request,principal,'usage',str(second['usage_id']))
    with pytest.raises(ApiError,match='invalid_input'):
        endpoint(request,principal,dimension='usage')


def test_different_providers_and_skus_share_company_budget(env):
    _,ledger=env
    reserve(ledger,binding())
    other=binding('MY',employee=STAFF,trigger='automatic',task='task-b',run='run-b')
    other['provider']=other['grant']['provider']='fixture-two'
    other['grant']['id']=str(uuid4())
    ledger.approve_price('fixture-two','details','fixture-price',15,review_sha256='2'*64)
    for dimension,key in ledger.buckets(other):
        ledger.set_limit(dimension,key,requests_total=100,cost_total_microusd=10000)
    ledger.set_limit('company','company',requests_total=2,cost_total_microusd=24)
    with pytest.raises(ProviderError,match='cost_budget'):
        reserve(ledger,other,sku='details')
    ledger.set_limit('company','company',requests_total=2,cost_total_microusd=25)
    assert reserve(ledger,other,sku='details')['estimate_microusd']==15
    assert ledger.summary('company','company')['charged_microusd']==25
    assert ledger.summary('provider','fixture-two')['requests_charged']==1
    assert ledger.summary('account','account-a')['requests_charged']==2


def _exit_with_committed_usage(path, key, confirmed):
    ledger=open_governance(path)
    row=reserve(ledger,binding(),key)
    if confirmed:
        event(ledger,row,'SEND_INTENT')
        event(ledger,row,'HANDED_OFF')
        state='CONFIRMED'
        ledger.transition(row['usage_id'],state,operation_id=key,
            evidence_sha256=sha256((key+state).encode()).hexdigest(),
            evidence_source='synthetic_transport',outcome='success')
    os._exit(74)


@pytest.mark.parametrize('confirmed',[False,True])
def test_committed_usage_survives_process_exit_before_send_or_billing(env,confirmed):
    path,ledger=env
    key=str(uuid4())
    process=multiprocessing.get_context('spawn').Process(target=_exit_with_committed_usage,args=(path,key,confirmed))
    process.start()
    try:
        process.join(25)
        assert process.exitcode==74
    finally:
        if process.is_alive():
            process.terminate()
            process.join(10)
    view=ledger.summary('operation',key)
    row=view['request']
    assert row['state']==('CONFIRMED' if confirmed else 'RESERVED')
    assert view['reserved_microusd']==10 and view['actual_microusd'] is None
    assert reserve(ledger,binding(),key)==row
    if confirmed:
        settled=event(ledger,row,'SETTLED',source='synthetic_reconciler',amount=7)
        assert settled['billed_microusd']==7
    else:
        event(ledger,row,'UNKNOWN',source='synthetic_reconciler')
        assert ledger.summary('operation',key)['requests_charged']==1
    with Store(path).connect() as con:
        assert con.execute('SELECT count(*) FROM provider_usage').fetchone()[0]==1
