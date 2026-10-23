import test from 'node:test';
import assert from 'node:assert/strict';
import {ControlFlow} from '../src/api/control-flow.ts';
const request={operation:'plan_action',operation_id:'12345678-1234-4234-8234-123456789abc',id:'12345678-1234-4234-8234-123456789abd',expected_revision:'a'.repeat(64),action:'pause'};
const row={plan_id:request.id,revision:'b'.repeat(64),spec:{},enabled:false};
const envelope=data=>({api_version:'lead-http.v1',request_id:'r',data});
const storage=()=>{let value=null;return {read:()=>value,save:v=>value=v};};
test('unknown control commit recovers by actor-scoped receipt without resend',async()=>{
 let writes=0;const f=new ControlFlow({execute:async r=>{if(r.operation==='worker_receipt')return envelope({operation_id:request.operation_id,state:'persisted',receipt:row});writes++;throw {status:0,code:'api_timeout'};}},storage());
 await f.submit(request);assert.equal(writes,1);assert.equal(f.state.pending,null);assert.equal(f.state.receipt.plan_id,request.id);
});
test('renderer reload and unknown receipt keep all control writes locked',async()=>{
 let writes=0;const s=storage();const c={execute:async r=>{if(r.operation==='worker_receipt')return envelope({state:'not_found',operation_id:request.operation_id,receipt:null});writes++;throw {status:0,code:'api_disconnected'};}};
 const f=new ControlFlow(c,s);await f.submit(request);const reopened=new ControlFlow(c,s);await reopened.submit({...request,operation_id:crypto.randomUUID()});assert.equal(writes,1);assert.ok(reopened.state.pending);
});
test('conflict is a rejection; mismatching resource does not unlock an unknown write',async()=>{
 const f=new ControlFlow({execute:async()=>{throw {status:409,code:'revision_conflict'};}},storage());await f.submit(request);assert.equal(f.state.pending,null);assert.equal(f.state.receipt,null);
 const bad=new ControlFlow({execute:async r=>envelope(r.operation==='worker_receipt'?{state:'persisted',operation_id:request.operation_id,receipt:{...row,plan_id:'other'}}:{...row,plan_id:'other'})},storage());await bad.submit(request);assert.ok(bad.state.pending);assert.equal(bad.state.receipt,null);
});
test('publication may commit intent before a 403; resolve intent instead of blindly retrying',async()=>{
 let writes=0;const result={id:request.id,revision:'2',kind:'publication',value:{status:'publishing'}};
 const f=new ControlFlow({execute:async r=>{if(r.operation==='receipt')return envelope({state:'persisted',operation_id:request.operation_id,receipt:result});writes++;throw {status:403,code:'source_rights'};}},storage());
 await f.submit({operation:'publication_action',operation_id:request.operation_id,id:request.id,expected_revision:'1',action:'publish',body:{}});
 assert.equal(writes,1);assert.equal(f.state.receipt.value.status,'publishing');
});
test('definitive pre-intent rejection with confirmed absent command unlocks safely',async()=>{
 const f=new ControlFlow({execute:async r=>{if(r.operation==='receipt')return envelope({state:'not_found',operation_id:request.operation_id,receipt:null});throw {status:409,code:'invalid_transition'};}},storage());
 await f.submit({operation:'publication_action',operation_id:request.operation_id,id:request.id,expected_revision:'0',action:'publish',body:{}});assert.equal(f.state.pending,null);assert.equal(f.state.error.code,'invalid_transition');
});
test('root revocation receipt reveals partial state without claiming metadata success',async()=>{
 const f=new ControlFlow({execute:async r=>{if(r.operation==='receipt'){assert.equal(r.revocation_request_id,request.id);return envelope({state:'authority_persisted',operation_id:request.operation_id,receipt:{id:request.id,revision:'1',kind:'authorization_request',value:{status:'approved_non_executable'},execution_gate:{state:'revoked_needs_metadata_confirmation'}}});}throw {status:500,code:'internal_error'};}},storage());
 await f.submit({operation:'authorization_decision',operation_id:request.operation_id,id:request.id,expected_revision:'1',body:{action:'revoke',reason:'Controlled fixture reason'}});assert.equal(f.state.pending,null);assert.equal(f.state.receipt.execution_gate.state,'revoked_needs_metadata_confirmation');assert.equal(f.state.receipt.value.status,'approved_non_executable');
});
test('RBAC forbidden before service never locks a researcher behind admin-only root lookup',async()=>{
 const f=new ControlFlow({execute:async()=>{throw {status:403,code:'forbidden'};}},storage());await f.submit({operation:'authorization_decision',operation_id:request.operation_id,id:request.id,expected_revision:'0',body:{action:'revoke',reason:'Researcher not permitted'}});assert.equal(f.state.pending,null);assert.equal(f.state.error.code,'forbidden');
});
test('relationship timeout queries its own audit receipt and validates resource identity',async()=>{
 let writes=0;const f=new ControlFlow({execute:async r=>{if(r.operation==='relationship_receipt')return envelope({state:'persisted',operation_id:request.operation_id,receipt:{relationship_id:request.id,revision:request.operation_id,status:'deferred'}});writes++;throw {status:0,code:'api_timeout'};}},storage());
 await f.submit({operation:'relationship_review',operation_id:request.operation_id,id:request.id,expected_revision:'0',body:{action:'defer',reason:'Needs evidence'}});assert.equal(writes,1);assert.equal(f.state.pending,null);assert.equal(f.state.receipt.status,'deferred');
});
