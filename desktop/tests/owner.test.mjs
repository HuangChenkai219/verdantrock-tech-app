import test from 'node:test';
import assert from 'node:assert/strict';
import {OwnerFlow, createOwnerApi, prepareOwnerAction, ownerStatus, ownerMaterials, ownerPolicyCurrent} from '../src/api/owner.ts';

const id='12345678-1234-4234-8234-123456789abc';
const second='12345678-1234-4234-8234-123456789abd';
const envelope=data=>({api_version:'lead-http.v1',request_id:'owner-test',data});
const storage=()=>{let value=null;return {read:()=>value,save:v=>{value=v;}};};
const receipt=(extra={})=>({state:'completed',operation_id:id,action:'source_review',result:{decision_id:'decision-1'},...extra});

test('native Owner transport rejects a malformed envelope rather than trusting HTTP success',async()=>{
 const api=createOwnerApi(async()=>({data:{state:'ready'}}));
 await assert.rejects(api.execute({operation:'status'}),e=>e.code==='invalid_api_response');
});

test('Owner transport forbids renderer supplied authority and unexpected operations',async()=>{
 let sent=0;const api=createOwnerApi(async()=>{sent++;return envelope({});});
 for(const request of [{operation:'apply',action:'enroll',operation_id:id,payload:{proof:{credential_verified:true}}},{operation:'apply',action:'enroll',operation_id:id,payload:{bearer:'secret'}},{operation:'challenge',action:'enroll',operation_id:id,payload:{}}])await assert.rejects(api.execute(request),e=>e.code==='owner_request_invalid');
 assert.equal(sent,0);
});

test('unknown Owner mutation survives reopen and queries only its original receipt',async()=>{
 const calls=[],saved=storage();const api={execute:async r=>{calls.push(r);if(r.operation==='apply')throw {code:'api_timeout'};return envelope({state:'not_found',operation_id:id});}};
 const flow=new OwnerFlow(api,saved);await flow.submit('source_review',id,{reason:'review'});
 assert.deepEqual(flow.pending,{operation_id:id,action:'source_review'});
 await flow.submit('seal',second,{});
 const reopened=new OwnerFlow(api,saved);await reopened.reconcile();
 assert.equal(reopened.pending.operation_id,id);assert.deepEqual(calls.map(r=>r.operation),['apply','receipt']);
 assert.deepEqual(calls[1],{operation:'receipt',operation_id:id});
});

test('Owner receipt verifies action and operation before unlocking or displaying a result',async()=>{
 const saved=storage(),flow=new OwnerFlow({execute:async()=>envelope(receipt({action:'seal'}))},saved);
 await flow.submit('source_review',id,{});assert.equal(flow.result,null);assert.equal(flow.pending.operation_id,id);
 await flow.reconcile();assert.equal(flow.pending.operation_id,id);
});

test('an explicit completed Owner receipt unlocks the exact mutation without inferring business success',async()=>{
 const saved=storage(),flow=new OwnerFlow({execute:async()=>envelope(receipt())},saved);
 await flow.submit('source_review',id,{});assert.equal(flow.pending,null);assert.equal(saved.read(),null);assert.equal(flow.result.result.decision_id,'decision-1');
});

test('durable Owner storage failure blocks native dispatch',async()=>{
 let sent=0;const flow=new OwnerFlow({execute:async()=>{sent++;return envelope(receipt());}},{read:()=>null,save:()=>{throw Error('disk');}});
 await flow.submit('source_review',id,{});assert.equal(sent,0);assert.equal(flow.error.code,'owner_storage_unavailable');
});

test('only an explicit native cancellation can clear a mutation without a business receipt',async()=>{
 const flow=new OwnerFlow({execute:async()=>envelope({state:'cancelled',operation_id:id,action:'source_review'})},storage());
 await flow.submit('source_review',id,{});assert.equal(flow.pending,null);assert.equal(flow.result,null);
});

test('source decision payload binds current authenticated materials and requires manual declarations',()=>{
 const status={authenticated:true,locked:false,policy:{value:{valid_until:'2099-02-01T00:00:00Z'}}},materials={action_payloads:{source_review:{subject_id:'subject-1',subject_sha256:'a'.repeat(64),expected_revision:'2'}}};
 const input={reason:'reviewed licence',valid_until:'2099-01-01T00:00:00Z',manual_source_review:true,lawful_use_confirmed:true,external_requirement:'no_external_dual_identified'};
 assert.throws(()=>prepareOwnerAction('source_review',status,materials,{...input,manual_source_review:false}),e=>e.code==='owner_manual_review_required');
 assert.throws(()=>prepareOwnerAction('source_review',{...status,authenticated:false},materials,input),e=>e.code==='owner_session_required');
 assert.deepEqual(prepareOwnerAction('source_review',status,materials,input),{subject_id:'subject-1',subject_sha256:'a'.repeat(64),expected_revision:'2',reason:'reviewed licence',valid_until:'2099-01-01T00:00:00.000Z',manual_source_review:true,lawful_use_confirmed:true,external_requirement:'no_external_dual_identified'});
});

test('activation binds server document hash and refuses absent current material action',()=>{
 const status={authenticated:true,locked:false,policy_document:{sha256:'b'.repeat(64)}};
 const input={reason:'activate',valid_until:new Date(Date.now()+3600000).toISOString(),external_requirement:'no_external_dual_identified'};
 assert.equal(prepareOwnerAction('activate_policy',status,{},input).document_sha256,'b'.repeat(64));
 assert.equal(prepareOwnerAction('activate_policy',{...status,policy:{revision:'7',value:{}}},{},input).revision,'7');
 assert.throws(()=>prepareOwnerAction('seal',status,{},input),e=>e.code==='owner_action_unavailable');
});

test('Owner decisions cannot outlive policy and activation is bounded to thirty days',()=>{
 const input={reason:'review',valid_until:new Date(Date.now()+31*86400000).toISOString(),external_requirement:'no_external_dual_identified'};
 const status={authenticated:true,locked:false,policy_document:{sha256:'b'.repeat(64)},policy:{value:{valid_until:new Date(Date.now()+3600000).toISOString()}}};
 assert.throws(()=>prepareOwnerAction('activate_policy',status,{},input),e=>e.code==='owner_expiry_required');
 assert.throws(()=>prepareOwnerAction('seal',status,{action_payloads:{seal:{subject_sha256:'a'.repeat(64)}}},input),e=>e.code==='owner_expiry_required');
});

test('defensive Owner parsing closes malformed nested rows and unknown material actions',()=>{
 const status={locked:false,authenticated:true,enrolled:true,owner:null,policy:{id:'p',revision:'1'},decisions:[],actions:['enroll']};
 assert.throws(()=>ownerStatus(status),e=>e.code==='invalid_api_response');
 assert.throws(()=>ownerMaterials({action_payloads:{execute_arbitrary_command:{command:'x'}}}),e=>e.code==='invalid_api_response');
});

test('Owner native response with a nested bearer is rejected before private rendering',async()=>{
 const api=createOwnerApi(async()=>envelope({result:{token:'must-never-render'}}));
 await assert.rejects(api.execute({operation:'status'}),e=>e.code==='invalid_api_response');
});

test('native verification cancellation clears safely but unknown verification failure remains recoverable',async()=>{
 for(const [code,pending] of [['owner_cancelled',false],['owner_not_dispatched',false],['owner_credential_prompt_failed',false],['owner_credential_unpack_failed',false],['owner_windows_password_invalid',false],['owner_credential_validation_failed',false],['owner_window_unavailable',false],['owner_diagnostics_unavailable',false],['owner_result_unknown',true],['owner_protection_failed',true]]){
  const f=new OwnerFlow({execute:async()=>{throw {code};}},storage());await f.submit('enroll',id,{});assert.equal(!!f.pending,pending);
 }
});

test('separate auth recovery renews credentials without replacing or reissuing the original business mutation',async()=>{
 const calls=[];
 const api={execute:async request=>{calls.push(request);if(request.operation==='receipt')return envelope(receipt());if(request.action==='reauth')return envelope(receipt({operation_id:second,action:'reauth',result:{id:'owner'}}));throw {code:'owner_result_unknown'};}};
 const business=new OwnerFlow(api,storage()),auth=new OwnerFlow(api,storage());
 await business.submit('source_review',id,{});await auth.submit('reauth',second,{});
 assert.equal(auth.pending,null);assert.deepEqual(business.pending,{operation_id:id,action:'source_review'});
 await business.reconcile();assert.equal(business.pending,null);assert.deepEqual(calls.map(request=>[request.operation,request.operation_id]),[['apply',id],['apply',second],['receipt',id]]);
});

test('business UI availability closes on revoked expired or changed policy code binding',()=>{
 const status={policy_document:{sha256:'a'.repeat(64),code_sha256:'b'.repeat(64)},policy:{value:{revoked:false,emergency_stopped:false,valid_until:'2099-01-01T00:00:00Z',document_sha256:'a'.repeat(64),code_sha256:'b'.repeat(64)}}};
 assert.equal(ownerPolicyCurrent(status),true);
 for(const patch of [{revoked:true},{emergency_stopped:true},{valid_until:'2000-01-01T00:00:00Z'},{code_sha256:'c'.repeat(64)}])assert.equal(ownerPolicyCurrent({...status,policy:{value:{...status.policy.value,...patch}}}),false);
});

test('exact terminal rejected receipt clears uncertainty and displays its error without success',async()=>{
 const saved=storage();let reject=false;
 const api={execute:async request=>{if(request.operation==='apply')throw {code:'owner_result_unknown'};return envelope(reject?{state:'rejected',operation_id:id,action:'source_review',error:{code:'owner_source_declaration_required'},result:{outcome:'rejected',code:'owner_source_declaration_required'}}:{state:'unknown',operation_id:id,action:'source_review',result:{outcome:'unknown',code:'owner_operation_unknown'}});}};
 const flow=new OwnerFlow(api,saved);await flow.submit('source_review',id,{});await flow.reconcile();assert.equal(flow.pending.operation_id,id);
 reject=true;await flow.reconcile();assert.equal(flow.pending,null);assert.equal(saved.read(),null);assert.equal(flow.result,null);assert.equal(flow.error.code,'owner_source_declaration_required');
});

test('mismatched or malformed rejected receipt cannot unlock an unknown operation',async()=>{
 for(const patch of [{operation_id:second},{action:'seal'},{error:{}},{result:{outcome:'rejected',code:'different_error'}},{result:{outcome:'unknown',code:'owner_source_declaration_required'}}]){
  const rejected={state:'rejected',operation_id:id,action:'source_review',error:{code:'owner_source_declaration_required'},result:{outcome:'rejected',code:'owner_source_declaration_required'},...patch};
  const flow=new OwnerFlow({execute:async()=>envelope(rejected)},storage());await flow.submit('source_review',id,{});assert.equal(flow.pending.operation_id,id);assert.equal(flow.result,null);
 }
});
