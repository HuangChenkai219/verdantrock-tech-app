import test from 'node:test';
import assert from 'node:assert/strict';
import { createClient } from '../src/api/client.ts';

test('review transport has a separate fixed write command and validates real receipts',async()=>{
 const receipt={candidate_id:'candidate',operation_id:'key',revision:'action',action_id:'action',replayed:false};
 const client=createClient(async()=>({api_version:'lead-http.v1',data:receipt,request_id:'r'}),async request=>({api_version:'lead-http.v1',data:receipt,request_id:'write-r'}));
 assert.equal(typeof client.write,'function');
 assert.equal((await client.write({operation:'registration_review'})).data.action_id,'action');
 const invalid=createClient(async()=>null,async()=>({api_version:'lead-http.v1',data:{ok:true},request_id:'bad'}));
 await assert.rejects(()=>invalid.write({operation:'registration_review'}),e=>e.code==='invalid_api_response');
});
