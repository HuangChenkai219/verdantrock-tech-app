import test from 'node:test';
import assert from 'node:assert/strict';
import { ReviewFlow,sharedReviewFlow,receiptForCandidate } from '../src/api/review-flow.ts';
const request={candidate_id:'candidate',operation_id:'key',expected_revision:'0',action:'defer',dimension:'industry',reason:'Isolated test',evidence_url:null,rights_status:'unknown',rights_basis:'',operation:'registration_review'};
const store=()=>{let pending=null;return {read:()=>pending,save:v=>{pending=v;}};};
test('a lost write response queries persisted receipt without a second write',async()=>{
 let writes=0;const receipt={candidate_id:'candidate',operation_id:'key',revision:'a',action_id:'a',replayed:false};
 const client={write:async()=>{writes++;throw {status:0,code:'api_timeout'};},read:async()=>({data:{state:'persisted',operation_id:'key',receipt},request_id:'query'})};
 const flow=new ReviewFlow(client,store());await flow.submit(request);
 assert.equal(writes,1);assert.equal(flow.state.receipt.action_id,'a');assert.equal(flow.state.pending,null);
});
test('not_found after an uncertain write stays locked across reload and cannot be blindly resubmitted',async()=>{
 let writes=0;const persistence=store();
 const client={write:async()=>{writes++;throw {code:'api_disconnected',status:0};},read:async()=>({data:{state:'not_found',receipt:null},request_id:'lookup'})};
 const flow=new ReviewFlow(client,persistence);await flow.submit(request);
 const reloaded=new ReviewFlow(client,persistence);await reloaded.submit(request);await reloaded.reconcile();
 assert.equal(writes,1);assert.ok(reloaded.state.pending);assert.equal(reloaded.state.receipt,null);
});
test('explicit server conflicts clear only rejected operation and never claim success',async()=>{
 for(const status of [401,403,409,422]){
  const flow=new ReviewFlow({write:async()=>{throw {status,code:'denied'};}},store());await flow.submit(request);
  assert.equal(flow.state.error.status,status);assert.equal(flow.state.receipt,null);assert.equal(flow.state.pending,null);
 }
});
test('a receipt for another operation on the same candidate cannot clear pending',async()=>{
 const flow=new ReviewFlow({write:async()=>{throw {status:0,code:'api_timeout'};},read:async()=>({data:{state:'persisted',operation_id:'another',receipt:{candidate_id:'candidate',operation_id:'another',revision:'a',action_id:'a',replayed:false}},request_id:'q'})},store());
 await flow.submit(request);assert.ok(flow.state.pending);assert.equal(flow.state.receipt,null);assert.equal(flow.state.error.code,'receipt_mismatch');
});
test('Drawer unmount and reopen share in-flight delivery and observe its final rejection',async()=>{
 let reject;const persistence=store();const client={write:()=>new Promise((_,r)=>{reject=r;})};
 const old=sharedReviewFlow('unmount-case',client,persistence);const inFlight=old.submit(request);
 const reopened=sharedReviewFlow('unmount-case',client,persistence);assert.equal(old,reopened);assert.ok(reopened.state.busy);
 reject({status:422,code:'invalid_input'});await inFlight;
 assert.equal(reopened.state.pending,null);assert.equal(reopened.state.error.status,422);
});
test('switching candidate cannot display the previous candidates successful receipt',async()=>{
 const receipt={candidate_id:'candidate',operation_id:'key',revision:'a',action_id:'a',replayed:false};
 const flow=new ReviewFlow({write:async()=>({data:receipt,request_id:'r'})},store());await flow.submit(request);
 assert.equal(receiptForCandidate(flow.state,'other-candidate'),null);
 assert.equal(receiptForCandidate(flow.state,'candidate'),receipt);
});
