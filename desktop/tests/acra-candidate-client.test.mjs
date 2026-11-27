import assert from 'node:assert/strict';
import test from 'node:test';
import { createClient } from '../src/api/client.ts';

const id='11111111-1111-4111-8111-111111111111';
const key='22222222-2222-4222-8222-222222222222';
const receipt={candidate_id:id,operation_id:key,action_id:id,revision:id,replayed:false,status:'evidence_usable'};
const envelope=data=>({api_version:'lead-http.v1',request_id:'isolated',data});

test('ACRA review uses the existing native transport and checks the receipt envelope',async()=>{
  const request={operation:'acra_candidate_review',candidate_id:id,operation_id:key,expected_revision:'0',
    decision:'evidence_usable',reason:'source observation only'};
  const client=createClient(async input=>{
    assert.deepEqual(input,{operation:'acra_candidate_review_receipt',id,operation_id:key});
    return envelope({state:'persisted',receipt});
  },async input=>{assert.deepEqual(input,request);return envelope(receipt);});
  assert.equal((await client.write(request)).data.status,'evidence_usable');
  assert.equal((await client.read({operation:'acra_candidate_review_receipt',id,operation_id:key})).data.state,'persisted');
});

test('expired ACRA detail propagates denial without using cached candidate content',async()=>{
  const client=createClient(async()=>{throw {status:410,code:'candidate_expired',fields:[]};});
  await assert.rejects(client.read({operation:'acra_candidate',id}),{status:410,code:'candidate_expired'});
});
