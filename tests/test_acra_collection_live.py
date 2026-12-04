"""Attended ACRA collection boundaries; these tests never call the source."""
from uuid import uuid4

import pytest

from test_acra_c_rights_revisions import registry, workspace
from test_acra_c_observed_binding import forbid_external_http
from test_acra_c_observed_live_bridge import bridge


def test_collection_rights_approval_is_atomic_and_revocation_is_per_dataset(registry):
    from verdantrock_leads.b2b_sources.acra.rights_revisions import RightsError, ReviewTerms
    from verdantrock_leads.worker.collection_live import pilot_datasets, approve_collection_rights

    legacy, _, owner, _, actor, _ = registry
    verify=lambda con:owner._current(con)
    options=ReviewTerms(processing_country='CN',storage_country='CN',local_only_attested=True)
    c=legacy.approve(actor,str(uuid4()),options,verify_owner=verify)
    datasets=pilot_datasets()
    operation=str(uuid4())
    result=approve_collection_rights(legacy,actor,operation,options,datasets,verify_owner=verify)
    assert approve_collection_rights(legacy,actor,operation,options,datasets,verify_owner=verify)==result
    registries=[legacy.for_dataset(dataset) for dataset in datasets]
    assert [r.require().rights.grant.dataset_id for r in registries]==[d.dataset_id for d in datasets]
    registries[0].revoke(actor,str(uuid4()),result['revisions'][0]['revision_id'],verify_owner=verify)
    with pytest.raises(RightsError):
        registries[0].require()
    assert registries[1].require().revision_id==result['revisions'][1]['revision_id']
    assert legacy.require().revision_id==c['revision_id']


def test_discovery_profile_does_not_issue_a_standing_grant(registry):
    from verdantrock_leads.b2b_sources.acra.rights_revisions import RightsError
    from verdantrock_leads.worker.acra_standing import StandingScope, review
    from verdantrock_leads.worker.collection_live import append_policy

    legacy,_,owner,_,actor,_=registry
    verify=lambda con:owner._current(con)
    append_policy(legacy,actor,str(uuid4()),verify_owner=verify)
    with pytest.raises(RightsError,match='acra_candidate_rights_unverified'):
        review(legacy,actor,str(uuid4()),StandingScope(shards=['B']),verify_owner=verify)


def test_multi_query_batch_keeps_exact_scopes_distinct_and_uses_original_authority(registry):
    from types import SimpleNamespace

    from verdantrock_leads.b2b_sources.acra.collection_plan import IndustryQuery
    from verdantrock_leads.worker.acra_automation_schedule import AcraAutomationSchedule
    from verdantrock_leads.worker.acra_standing import StandingScope, configure, derive_batch, review, verify_delegation
    from verdantrock_leads.worker.collection_live import append_policy, approve_collection_rights, collection_terms, pilot_datasets
    from verdantrock_leads.worker.contracts import WorkerError

    rights, _, owner, _, actor, _ = registry
    verify = lambda con: owner._current(con)
    a, others = pilot_datasets()
    first = IndustryQuery()
    second = IndustryQuery(code='23940', side='secondary')
    missing = IndustryQuery(code='23940', side='primary')
    approve_collection_rights(rights, actor, str(uuid4()), collection_terms(), [a, others],
        verify_owner=verify, standing_scope=True,
        queries_by_dataset={a.dataset_id: [first, second], others.dataset_id: [first]})
    append_policy(rights, actor, str(uuid4()), verify_owner=verify)
    review(rights, actor, str(uuid4()), StandingScope(shards=['A','Others'], queries={'A':[first,second]}), verify_owner=verify)
    key = uuid4()
    seal = SimpleNamespace(value={})
    requested = [missing, second, first]
    batch, exclusions = derive_batch(rights, seal, key, ['Others', 'A'], records=20, used=30,
        mode='manual', queries=requested)
    assert exclusions == {'A/23940/primary':'authorization_scope', 'Others/23940/primary':'authorization_scope',
                          'Others/23940/secondary':'authorization_scope'}
    assert batch['maximum_requests'] == 18
    assert {(row['selection']['dataset']['shard'], row['selection']['code'], row['selection']['side'])
        for row in batch['children']} == {('A', '23951', 'primary'), ('A', '23940', 'secondary'), ('Others', '23951', 'primary')}
    assert len({row['execution'] for row in batch['children']}) == 3
    with rights.management.connect() as con:
        for child in batch['children']:
            assert verify_delegation(rights, con, batch, child) == actor.employee_id
    assert derive_batch(rights, seal, key, ['A', 'Others'], records=20, used=0,
        mode='manual', queries=list(reversed(requested))) == (None, {'batch':'duplicate_occurrence'})
    with pytest.raises(ValueError, match='invalid_batch_selection'):
        derive_batch(rights, seal, uuid4(), ['A'], records=20, used=0, mode='manual', queries=[first,first])
    with pytest.raises(WorkerError, match='authorization_scope'):
        configure(rights, actor, str(uuid4()), AcraAutomationSchedule(enabled=True, shards=['A', 'Others'],
                  queries=[first,second]), verify_owner=verify)
    revision = str(uuid4())
    configure(rights, actor, revision, AcraAutomationSchedule(enabled=True, shards=['A'], queries=[first,second]),
              verify_owner=verify)
    with pytest.raises(WorkerError, match='plan_paused'):
        derive_batch(rights, seal, uuid4(), ['A'], records=20, used=0, mode='schedule',
            queries=[first], schedule_revision=revision)
    scheduled, exclusions = derive_batch(rights, seal, uuid4(), ['A'], records=20, used=0, mode='schedule',
        queries=[second,first], schedule_revision=revision)
    assert not exclusions and scheduled['maximum_requests'] == 12
    assert scheduled['delegation']['schedule_revision'] == revision


def test_expanded_rights_keep_previous_content_visible_until_original_expiry(registry,monkeypatch):
    from datetime import timedelta

    from verdantrock_leads.b2b_sources.acra.collection_plan import IndustryQuery
    from verdantrock_leads.b2b_sources.acra.rights_revisions import RightsError
    from verdantrock_leads.worker.collection_live import (
        CollectionRightsAccess, approve_collection_rights, collection_terms, pilot_datasets,
    )

    legacy, _, owner, _, actor, _ = registry
    verify=lambda con:owner._current(con)
    dataset=pilot_datasets()[0]
    dataset_rights=legacy.for_dataset(dataset)
    current_time=legacy.clock()
    legacy.clock=lambda:current_time
    dataset_rights.clock=legacy.clock
    prior=approve_collection_rights(legacy,actor,str(uuid4()),collection_terms(),[dataset],verify_owner=verify)
    previous=prior['revisions'][0]['revision_id']
    expires=dataset_rights.require().review_expires_at
    current_time+=timedelta(days=1)
    result=approve_collection_rights(legacy,actor,str(uuid4()),collection_terms(),[dataset],verify_owner=verify,
        standing_scope=True,queries_by_dataset={dataset.dataset_id:[IndustryQuery(),IndustryQuery(code='23940',side='secondary')]})
    current=result['revisions'][0]['revision_id']
    access=CollectionRightsAccess(legacy)
    with pytest.raises(RightsError):
        dataset_rights.require(previous)
    assert [revision.revision_id for revision in dataset_rights.content_revisions()]==[current,previous]
    assert dataset_rights.content_revisions()[1].review_expires_at==expires
    original_connect=legacy.management.connect
    scans=0

    def count_connection(*args,**kwargs):
        nonlocal scans
        scans+=1
        return original_connect(*args,**kwargs)

    monkeypatch.setattr(legacy.management,'connect',count_connection)
    assert access.require(previous)==previous
    assert scans==1
    current_time=expires
    with pytest.raises(RightsError):
        access.require(previous)
    assert access.require(current)==current
    dataset_rights.revoke(actor,str(uuid4()),current,verify_owner=verify)
    with pytest.raises(RightsError):
        access.require()


@pytest.mark.parametrize('status,receipt,expected',[
    ('completed',True,'UNKNOWN'),('needs_reconciliation',True,'UNKNOWN'),
    ('blocked',False,'OVER_LIMIT'),('partial',True,'PARTIAL'),
])
def test_result_completeness_is_independent_of_transaction(status,receipt,expected):
    from verdantrock_leads.worker.collection_live import completeness

    error='row_limit' if status=='blocked' else None
    assert completeness(status,error,committed=receipt)==expected


def test_daily_wait_uses_canonical_reservations_including_unknown():
    from datetime import datetime, timedelta, timezone
    import sqlite3

    from verdantrock_leads.worker.acra_quota import AcraCQuota
    from verdantrock_leads.worker.collection_live import standing_budget_wait

    now=datetime(2026,11,29,12,tzinfo=timezone.utc)
    with sqlite3.connect(':memory:') as con:
        con.execute('CREATE TABLE provider_usage(provider,created_at,scheduled_at,status)')
        con.executemany('INSERT INTO provider_usage VALUES(?,?,?,?)',
                        [('sg_acra',now.isoformat(),0,'UNKNOWN')]*25)
        quota=AcraCQuota(30)
        reset=standing_budget_wait(con,quota,now,timeout_seconds=240)
        assert reset==now.replace(hour=0)+timedelta(days=1)
        assert standing_budget_wait(con,quota,reset,timeout_seconds=240) is None
        assert con.execute('SELECT count(*) FROM provider_usage').fetchone()==(25,)


@pytest.mark.parametrize('limited,mode,retry',[(False,'attended',False),(True,'attended',False),
    (False,'schedule',False),(False,'manual',False),(False,'manual',True),(False,'disable_schedule',False),
    (False,'industry',False),(False,'cross_day',False)])
def test_attended_collection_uses_directed_worker_and_shared_ledger(bridge,monkeypatch,limited,mode,retry):
    from datetime import datetime, timedelta, timezone
    import json
    import requests

    from test_acra_c_metadata import response_data
    from test_task5_2_5_batch import payload
    from verdantrock_leads.api.auth import Principal
    from verdantrock_leads.b2b_sources.acra.batch import load_batch_config
    from verdantrock_leads.b2b_sources.acra.collection_plan import IndustryQuery
    from verdantrock_leads.b2b_sources.acra.observed_stores import ObservedStoreSeal, describe
    from verdantrock_leads.worker.acra_provider import OfflineAcraTransport, ProviderRegistry
    from verdantrock_leads.worker.acra_automation_schedule import AcraAutomationSchedule
    from verdantrock_leads.worker.acra_standing import StandingScope, configure, derive_batch, review
    from verdantrock_leads.worker.collection_live import (
        CollectionLiveApproval, append_policy, approve_batch, approve_collection_rights, change_batch_state, collection_terms,
        draft_batch, pilot_datasets, summary,
    )
    from verdantrock_leads.worker.contracts import WorkerError
    from verdantrock_leads.worker.runtime import ExecutionContext, Worker
    from verdantrock_leads.worker.service import WorkerService

    service,protocol,candidates,rights,_,existing,_,_,_=bridge
    if mode=='cross_day':
        clock=[service.clock().replace(hour=12,minute=0,second=0,microsecond=0)]
        monkeypatch.setattr(service,'clock',lambda:clock[0])
        monkeypatch.setattr(rights,'clock',service.clock)

        def advance(context,seconds):
            clock[0]+=timedelta(seconds=seconds+(.005 if seconds else 0))
            context.check()

        monkeypatch.setattr(ExecutionContext,'delay',advance)
    actor=Principal(employee_id=existing.employee,role='admin',countries=['SG'])
    verify=lambda con:rights.management.get(actor.employee_id,con=con)
    profiles=pilot_datasets()
    query=IndustryQuery(code='23940',side='secondary') if mode=='industry' else None
    approved_queries={profile.dataset_id:[query] for profile in profiles} if query else None
    if query:
        approve_collection_rights(rights,actor,str(uuid4()),collection_terms(),profiles,verify_owner=verify)
        append_policy(rights,actor,str(uuid4()),verify_owner=verify)
        with pytest.raises(WorkerError,match='source_rights'):
            review(rights,actor,str(uuid4()),StandingScope(shards=['A'],queries={'A':[query]}),verify_owner=verify)
    approve_collection_rights(rights,actor,str(uuid4()),collection_terms(),profiles,verify_owner=verify,
                              standing_scope=query is not None,queries_by_dataset=approved_queries)
    append_policy(rights,actor,str(uuid4()),verify_owner=verify)
    seal=ObservedStoreSeal(rights.binding,describe(candidates.path,protocol.path,candidates.installed()))
    protocol.import_catalog([profile.model_dump() for profile in profiles],source='official_page')
    if mode=='attended':
        draft=draft_batch(rights,seal)
        approve_batch(rights,actor,draft,verify_owner=verify)
    else:
        scope_queries={profile.shard:[query] for profile in profiles} if query else {}
        review(rights,actor,str(uuid4()),StandingScope(shards=['A','Others'],queries=scope_queries),verify_owner=verify)
        schedule=str(uuid4())
        trigger='schedule' if mode=='disable_schedule' else 'manual' if query or mode=='cross_day' else mode
        configure(rights,actor,schedule,AcraAutomationSchedule(enabled=trigger=='schedule',shards=['A','Others']),verify_owner=verify)
        key=uuid4()
        if query:
            assert derive_batch(rights,seal,key,['A'],records=20,used=0,mode='manual',
                                query=IndustryQuery(code=query.code,side='primary'))==(None,{'A':'authorization_scope'})
            assert derive_batch(rights,seal,key,['A'],records=20,used=0,mode='manual')==(None,{'A':'authorization_scope'})
        draft,_=derive_batch(rights,seal,key,['A','Others','B'],records=20,used=30 if mode=='cross_day' else 0,mode=trigger,
                             schedule_revision=schedule,query=query)
        assert draft['excluded']=={'B':'authorization_scope'}
        assert derive_batch(rights,seal,key,['A','Others'],records=20,used=0,mode=trigger,
                            schedule_revision=schedule,query=query)==(None,{'batch':'duplicate_occurrence'})
        if mode=='disable_schedule':
            configure(rights,actor,str(uuid4()),AcraAutomationSchedule(enabled=False,shards=['A','Others']),verify_owner=verify)
            stopped=summary(rights,service,candidates)
            assert stopped['state']=='stopped' and stopped['actual_requests']==0
            manual,_=derive_batch(rights,seal,uuid4(),['Others'],records=20,used=0,mode='manual')
            assert manual['delegation']['trigger']=='manual'
            change_batch_state(rights,actor,str(uuid4()),manual['batch_id'],'stopped',verify_owner=verify)
            assert summary(rights,service,candidates)['state']=='stopped' and service.budget()['requests']==0
            review(rights,actor,str(uuid4()),None,verify_owner=verify,revoked=True)
            with pytest.raises(WorkerError,match='authorization_revoked'):
                derive_batch(rights,seal,uuid4(),['Others'],records=20,used=0,mode='manual')
            return
    original=service.provider_registry.adapter
    calls=[]

    for index,(profile,child) in enumerate(zip(profiles,draft['children'],strict=True)):
        meta=response_data()['data']
        meta.update(datasetId=profile.dataset_id,name=profile.name)
        for field in meta['columnMetadata']['metaMapping'].values():
            field['dataType']='Text'
        meta['columnMetadata']['metaMapping']['uen']['dataType']='Text (UEN)'
        if profile.shard=='A':
            meta['columnMetadata']['metaMapping']['registration_incorporation_date']['dataType']='Date (YYYY-MM-DD)'
        raw=json.dumps({'code':0,'data':meta}).encode()
        csv=payload(secondary='n.a.') if query is None else payload(secondary=query.code).replace(
            b',23940,\r\n',b',23940,MANUFACTURE OF CEMENT LIME AND PLASTER\r\n')
        replies=[(200,raw,'application/json'),
            (201,b'{"code":0,"data":{"message":"started"}}'),
            (201,b'{"code":0,"data":{"status":"SUCCESS","url":"https://data.gov.sg/test.csv"}}'),
            (200,csv,'text/csv'),(200,raw,'application/json')]
        if retry:
            replies.insert(0,(503,b'{"code":503}'))
        offline=OfflineAcraTransport([(429,b'{"code":429}')] if limited else replies)

        def fake_http(session,method,url,**options):
            assert not session.trust_env and options['verify'] and not options['allow_redirects']
            if not url.endswith('test.csv'):
                assert profile.dataset_id in url
            if query and url.endswith(('/initiate-download','/poll-download')):
                assert options['json']['filters'][0]=={'columnName':'secondary_ssic_code','type':'EQ','value':query.code}
            calls.append((index,url))
            return offline.request(method,url,**options)

        monkeypatch.setattr(requests.Session,'request',fake_http)
        approval=CollectionLiveApproval(rights,actor.employee_id,draft,child,lambda con,at:mode=='attended')
        service.provider_registry=ProviderRegistry.for_acra_c_pilot(protocol,original.engine,original.legacy,
            load_batch_config('config'),approval)
        service.provider_registry.adapter.observed_store_seal=seal
        if mode=='cross_day' and index==1:
            before=service.budget()['requests']
            clock[0]=clock[0].replace(hour=23,minute=58)
            parked=summary(rights,service,candidates)
            assert parked['state']=='waiting_budget' and parked['batch_id']==draft['batch_id']
            assert parked['children'][0]['committed'] and parked['children'][1]['execution_id']==child['execution']
            with pytest.raises(WorkerError,match='request_budget'):
                approval.stage(service,draft,child)
            assert service.budget()['requests']==before
            clock[0]=datetime.fromisoformat(parked['resume_not_before'])+timedelta(minutes=1)
            assert clock[0].utcoffset()==timezone.utc.utcoffset(clock[0])
            service=WorkerService(service.path,clock=service.clock,provider_registry=service.provider_registry)
            assert summary(rights,service,candidates)['state']=='running'
        if index==0:
            operation=str(uuid4())
            paused=change_batch_state(rights,actor,operation,draft['batch_id'],'paused',verify_owner=verify)
            assert change_batch_state(rights,actor,operation,draft['batch_id'],'paused',verify_owner=verify)==paused
            with pytest.raises(WorkerError,match='plan_paused'):
                approval.stage(service,draft,child)
            assert not calls and summary(rights,service,candidates)['state']=='paused'
            change_batch_state(rights,actor,str(uuid4()),draft['batch_id'],'running',verify_owner=verify)
        identity=approval.stage(service,draft,child)
        assert Worker(service,lease_seconds=250).run_once(execution_id=identity)
        if limited:
            assert not candidates.receipt(identity)
            break
        assert service.run(identity)['status']=='completed', service.run(identity)['error_code']
        assert service.run(identity)['trigger_kind']==('schedule' if mode=='schedule' else 'manual')
        assert candidates.receipt(identity)['candidate_count']==1
    result=summary(rights,service,candidates)
    if limited:
        assert result['state']=='source_blocked'
        assert result['children'][1]['status']=='queued'
        assert result['actual_requests']==len(calls)==1
        assert result['children'][0]['settled']==1
        return
    assert result['state']=='completed'
    assert result['actual_requests']==len(calls)==(12 if retry else 10)
    assert result['candidate_totals']['new']==result['candidate_totals']['duplicate']==1
    assert all(row['completeness']=='UNKNOWN' and row['settled']==(6 if retry else 5) for row in result['children'])
