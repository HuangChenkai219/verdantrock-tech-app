"""Scoped Datastore response through the real isolated receipt and review stores."""
from datetime import timedelta
import json
from uuid import uuid4

import pytest

from test_acra_c_metadata import response_data
from test_acra_c_observed_live_bridge import bridge
from test_acra_identity_query import p_query, response
from verdantrock_leads.api.auth import Principal
from verdantrock_leads.b2b_sources.acra.config import load_acra
from verdantrock_leads.b2b_sources.acra.isolated_candidates import CandidateStore
from verdantrock_leads.b2b_sources.acra.observed_stores import ObservedStoreSeal, describe
from verdantrock_leads.lead_collection.contracts import fingerprint
from verdantrock_leads.worker import acra_identity_lookup as worker
from verdantrock_leads.worker.collection_live import (CollectionRightsAccess, append_policy,
    approve_collection_rights, collection_terms)
from verdantrock_leads.worker.runtime import Worker


@pytest.mark.parametrize('matched',[True,False])
def test_p_lookup_commits_real_isolated_candidate_transaction(bridge, monkeypatch, matched):
    service, protocol, target, registry, _, existing, _, _, _ = bridge
    query=p_query()
    scope=query.scope
    actor=Principal(employee_id=existing.employee,role='admin',countries=['SG'])
    verify_actor=lambda con:registry.management.get(actor.employee_id,con=con)
    decision=approve_collection_rights(registry,actor,str(uuid4()),collection_terms(),[scope.dataset],
        verify_owner=verify_actor,standing_scope=True,queries_by_dataset={scope.dataset.dataset_id:[scope.industry]})
    append_policy(registry,actor,str(uuid4()),verify_owner=verify_actor)
    approval=dict(operation_id=str(uuid4()),owner_id=actor.employee_id,binding=registry.binding,
        scope_sha256=fingerprint(scope.model_dump(mode='json')),rights_revision=decision['revisions'][0]['revision_id'],
        issued_at=service.clock().isoformat(),valid_until=(service.clock()+timedelta(minutes=10)).isoformat())
    rights=CollectionRightsAccess(registry)
    sealed=CandidateStore(target.path,clock=service.clock,require_revision=rights.require,admitted_revisions=rights.current,
                          observed_seal=ObservedStoreSeal(registry.binding,describe(target.path,protocol.path,target.installed())))

    metadata=response_data()
    metadata['data'].update(datasetId=scope.dataset.dataset_id,name=scope.dataset.name)
    for item in metadata['data']['columnMetadata']['metaMapping'].values():
        item['dataType']='Text (UEN)' if item['name']=='uen' else 'Text'
    data=json.loads(response(query))
    if matched:
        data['result']['fields'] = [{} for _ in data['result']['fields']]
    else:
        data['result'].update(records=[],total=0)
    bodies=iter([json.dumps(metadata).encode(),json.dumps(data).encode()])
    monkeypatch.setattr(worker,'_get',lambda *_args,**_kwargs:(200,{'Content-Type':'application/json'},next(bodies),'complete'))

    def verify_owner(value):
        assert value==approval

    execution=worker.stage_identity(service,scope,registry,load_acra('config'),approval,verify_owner,sealed.accept_identity)
    assert Worker(service).run_once(execution_id=execution)
    assert service.run(execution)['status']=='completed'
    receipt=sealed.receipt(execution)
    assert receipt['committed'] and receipt['candidate_count']==int(matched)
    assert receipt['version_confidence']=='datastore_identity_observed' and 'csv_sha256' not in receipt
    candidates=sealed.list(shard='P')['items']
    assert len(candidates)==int(matched)
    if matched:
        detail=sealed.detail(candidates[0]['id'],can_review=True)
        assert detail['candidate_receipt']['raw_file_status']=='not_retained'
        assert detail['evidence']['response_sha256']==receipt['response_sha256']
    assert not Worker(service).run_once(execution_id=execution)
    if matched:
        approval.update(operation_id=str(uuid4()), issued_at=service.clock().isoformat(),
            valid_until=(service.clock()+timedelta(minutes=10)).isoformat())
        bodies=iter([json.dumps(metadata).encode(),json.dumps(data).encode()])
        additional=worker.stage_identity(service,scope,registry,load_acra('config'),approval,verify_owner,sealed.accept_identity)
        assert Worker(service,lease_seconds=90).run_once(execution_id=additional)
        state=service.run(additional)
        assert state['status']=='completed',state['error_code']
        assert sealed.receipt(additional)['quality']['duplicate']==1
        assert [item['id'] for item in sealed.list(shard='P')['items']]==[candidates[0]['id']]
