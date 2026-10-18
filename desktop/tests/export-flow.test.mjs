import test from 'node:test';
import assert from 'node:assert/strict';
import {ExportFlow} from '../src/api/export-flow.ts';
const store=()=>{let value=null;return {read:()=>value,save:v=>{value=v;}};};
const request={operation:'create',operation_id:'op',mode:'review',query:{country_code:'SG',provider:'sg_acra',limit:100},expires_in_seconds:900};
const job={id:'job',kind:'export',value:{operation_id:'op',status:'completed',sha256:'a'.repeat(64),receipt:{exported_records:7}}};
test('lost export reply queries existing operation and never repeats creation',async()=>{
 let posts=0;const flow=new ExportFlow({execute:async()=>{posts++;throw {status:0,code:'api_timeout'};},read:async()=>({data:{state:'persisted',operation_id:'op',receipt:job},request_id:'lookup'})},store());
 await flow.submit(request);assert.equal(posts,1);assert.equal(flow.state.job.id,'job');assert.equal(flow.state.pending,null);
});
test('unknown result remains locked after renderer reload',async()=>{
 let posts=0;const persistence=store();const client={execute:async()=>{posts++;throw {status:0,code:'api_disconnected'};},read:async()=>({data:{state:'not_found',operation_id:'op',receipt:null},request_id:'lookup'})};
 const a=new ExportFlow(client,persistence);await a.submit(request);const b=new ExportFlow(client,persistence);await b.submit(request);await b.reconcile();assert.equal(posts,1);assert.ok(b.state.pending);
});
test('a failed sales job is a real blocked receipt, never successful file output',async()=>{
 const failed={...job,value:{operation_id:'op',status:'failed',error_code:'sales_not_eligible'}};
 const flow=new ExportFlow({execute:async()=>({data:failed,request_id:'r'})},store());await flow.submit(request);
 assert.equal(flow.state.job.value.status,'failed');assert.equal(flow.state.saved,null);
});
test('save recovery uses native status, not a second download',async()=>{
 let writes=0;const saved={state:'saved',operation_id:'op',export_id:'job',sha256:'a'.repeat(64),bytes:10,file_name:'result.csv'};
 const flow=new ExportFlow({execute:async r=>{if(r.operation==='status')return {data:saved,request_id:''};writes++;throw {status:0,code:'api_timeout'};}},store());
 await flow.submit({operation:'save',operation_id:'op',export_id:'job'});assert.equal(writes,1);assert.equal(flow.state.saved.sha256,saved.sha256);assert.equal(flow.state.pending,null);
});
test('a receipt for a different export cannot clear pending save',async()=>{
 const flow=new ExportFlow({execute:async r=>{if(r.operation==='status')return {data:{state:'saved',operation_id:'op',export_id:'other'},request_id:''};throw {status:0,code:'api_timeout'};}},store());
 await flow.submit({operation:'save',operation_id:'op',export_id:'job'});assert.ok(flow.state.pending);assert.equal(flow.state.saved,null);
});
