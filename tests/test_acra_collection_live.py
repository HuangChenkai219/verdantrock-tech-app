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


@pytest.mark.parametrize('status,receipt,expected',[
    ('completed',True,'UNKNOWN'),('needs_reconciliation',True,'UNKNOWN'),
    ('blocked',False,'OVER_LIMIT'),('partial',True,'PARTIAL'),
])
def test_result_completeness_is_independent_of_transaction(status,receipt,expected):
    from verdantrock_leads.worker.collection_live import completeness

    error='row_limit' if status=='blocked' else None
    assert completeness(status,error,committed=receipt)==expected


@pytest.mark.parametrize('limited,mode,retry',[(False,'attended',False),(True,'attended',False),
    (False,'schedule',False),(False,'manual',False),(False,'manual',True),(False,'disable_schedule',False)])
def test_attended_collection_uses_directed_worker_and_shared_ledger(bridge,monkeypatch,limited,mode,retry):
    import json
    import requests

    from test_acra_c_metadata import response_data
    from test_task5_2_5_batch import payload
    from verdantrock_leads.api.auth import Principal
    from verdantrock_leads.b2b_sources.acra.batch import load_batch_config
    from verdantrock_leads.b2b_sources.acra.observed_stores import ObservedStoreSeal, describe
    from verdantrock_leads.worker.acra_provider import OfflineAcraTransport, ProviderRegistry
    from verdantrock_leads.worker.acra_automation_schedule import AcraAutomationSchedule
    from verdantrock_leads.worker.acra_standing import StandingScope, configure, derive_batch, review
    from verdantrock_leads.worker.collection_live import (
        CollectionLiveApproval, append_policy, approve_batch, approve_collection_rights, change_batch_state, collection_terms,
        draft_batch, pilot_datasets, summary,
    )
    from verdantrock_leads.worker.contracts import WorkerError
    from verdantrock_leads.worker.runtime import Worker

    service,protocol,candidates,rights,_,existing,_,_,_=bridge
    actor=Principal(employee_id=existing.employee,role='admin',countries=['SG'])
    verify=lambda con:rights.management.get(actor.employee_id,con=con)
    profiles=pilot_datasets()
    approve_collection_rights(rights,actor,str(uuid4()),collection_terms(),profiles,verify_owner=verify)
    append_policy(rights,actor,str(uuid4()),verify_owner=verify)
    seal=ObservedStoreSeal(rights.binding,describe(candidates.path,protocol.path,candidates.installed()))
    protocol.import_catalog([profile.model_dump() for profile in profiles],source='official_page')
    if mode=='attended':
        draft=draft_batch(rights,seal)
        approve_batch(rights,actor,draft,verify_owner=verify)
    else:
        review(rights,actor,str(uuid4()),StandingScope(shards=['A','Others']),verify_owner=verify)
        schedule=str(uuid4())
        trigger='schedule' if mode=='disable_schedule' else mode
        configure(rights,actor,schedule,AcraAutomationSchedule(enabled=trigger=='schedule',shards=['A','Others']),verify_owner=verify)
        key=uuid4()
        draft,_=derive_batch(rights,seal,key,['A','Others','B'],records=20,used=0,mode=trigger,schedule_revision=schedule)
        assert draft['excluded']=={'B':'authorization_scope'}
        assert derive_batch(rights,seal,key,['A','Others'],records=20,used=0,mode=trigger,
                            schedule_revision=schedule)==(None,{'batch':'duplicate_occurrence'})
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
        csv=payload(secondary='n.a.')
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
            calls.append((index,url))
            return offline.request(method,url,**options)

        monkeypatch.setattr(requests.Session,'request',fake_http)
        approval=CollectionLiveApproval(rights,actor.employee_id,draft,child,lambda con,at:mode=='attended')
        service.provider_registry=ProviderRegistry.for_acra_c_pilot(protocol,original.engine,original.legacy,
            load_batch_config('config'),approval)
        service.provider_registry.adapter.observed_store_seal=seal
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
