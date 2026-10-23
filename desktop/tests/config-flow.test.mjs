import test from 'node:test';
import assert from 'node:assert/strict';
import {ConfigFlow,LatestRead} from '../src/api/config-flow.ts';
const row={id:'12345678-1234-4234-8234-123456789abc',kind:'configuration:country',revision:'0',value:{code:'SG',name:'Singapore',enabled:true},effective:false};
const request={operation:'create',operation_id:'12345678-1234-4234-8234-123456789abd',body:{kind:'country',value:row.value}};
const envelope=data=>({api_version:'lead-http.v1',request_id:'r',data});
const storage=()=>{let pending=null;return {read:()=>pending,save:v=>pending=v};};
test('a later edit or tab/identity transition invalidates an earlier async detail read',()=>{
 const guard=new LatestRead();const a=guard.start();const b=guard.start();assert.equal(guard.current(a),false);assert.equal(guard.current(b),true);guard.invalidate();assert.equal(guard.current(b),false);
});
test('lost write reply queries original receipt without posting again',async()=>{
 let posts=0;const flow=new ConfigFlow({execute:async r=>{if(r.operation==='receipt')return envelope({state:'persisted',operation_id:request.operation_id,receipt:row});posts++;throw {code:'api_timeout',status:0};}},storage());
 await flow.submit(request);assert.equal(posts,1);assert.equal(flow.state.receipt.id,row.id);assert.equal(flow.state.pending,null);
});
test('not_found remains locked across renderer reload and blocks a new key',async()=>{
 const saved=storage();let posts=0;const client={execute:async r=>{if(r.operation==='receipt')return envelope({state:'not_found',operation_id:request.operation_id,receipt:null});posts++;throw {code:'api_disconnected',status:0};}};
 const flow=new ConfigFlow(client,saved);await flow.submit(request);assert.ok(flow.state.pending);
 const reopened=new ConfigFlow(client,saved);await reopened.reconcile();await reopened.submit({...request,operation_id:crypto.randomUUID()});assert.equal(posts,1);assert.ok(reopened.state.pending);
});
test('409 is a terminal conflict, never reports a successful save',async()=>{
 const flow=new ConfigFlow({execute:async()=>{throw {code:'revision_conflict',status:409};}},storage());await flow.submit(request);assert.equal(flow.state.receipt,null);assert.equal(flow.state.error.code,'revision_conflict');assert.equal(flow.state.pending,null);
});
test('receipt for a different operation cannot unlock uncertain write',async()=>{
 const flow=new ConfigFlow({execute:async r=>{if(r.operation==='receipt')return envelope({state:'persisted',operation_id:'other',receipt:row});throw {code:'api_timeout',status:0};}},storage());await flow.submit(request);assert.ok(flow.state.pending);assert.equal(flow.state.receipt,null);
});
test('batch with one row accepts the existing server single-row receipt',async()=>{
 const flow=new ConfigFlow({execute:async()=>envelope(row)},storage());await flow.submit({operation:'batch',operation_id:request.operation_id,items:[request.body]});assert.equal(flow.state.receipt.id,row.id);
});
