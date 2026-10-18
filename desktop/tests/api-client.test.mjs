import test from 'node:test';
import assert from 'node:assert/strict';
import { createClient } from '../src/api/client.ts';
import { leadView, pageSummary } from '../src/api/view-model.ts';

const row={id:'a',fields:{company_name:'ACRA candidate',phone:'must not leak'},allowed_fields:['company_name'],blocked_fields:['phone','address'],country_code:'SG',provider:'sg_acra',region:null,industries:[],review_status:'pending',confirmations:{production:'unknown',sales:'pending'},synthetic:false};
test('projection never fills missing or blocked fields from mock or other DTO fields',()=>{
 const vm=leadView(row);assert.equal(vm.name,'ACRA candidate');assert.equal(vm.phone,'受限');assert.equal(vm.address,'受限');assert.equal(vm.region,'—');assert.equal(vm.sales,'pending');assert.equal(vm.production,'unknown');
});
test('unknown total remains unknown and pagination is driven by server next_offset',()=>{
 assert.equal(pageSummary({items:[row],total:null,partial:true,next_offset:12}),'总量未知 · 本页 1 条 · 部分结果');
});
test('a known total cannot hide remaining server pages',()=>{
 assert.equal(pageSummary({items:[row],total:2,partial:false,next_offset:1}),'共 2 条 · 本页 1 条 · 还有更多');
});
test('wrong contract and unsafe health fail closed before business reads',async()=>{
 const client=createClient(async()=>({api_version:'old.v0',data:{items:[]},request_id:'r'}));
 await assert.rejects(()=>client.read({operation:'leads'}),e=>e.code==='contract_mismatch');
});
test('server errors preserve status/code/request ID and never return mock data',async()=>{
 for(const status of [401,403,503]){
  const client=createClient(async()=>{throw {status,code:'server_denied',request_id:'r1',fields:[]};});
  await assert.rejects(()=>client.read({operation:'leads'}),e=>e.status===status&&e.request_id==='r1');
 }
});
test('malformed same-version lead data is rejected before reaching the page',async()=>{
 const client=createClient(async()=>({api_version:'lead-http.v1',data:{items:[{id:'a',fields:{}}],total:1,next_offset:null,partial:false},request_id:'r'}));
 await assert.rejects(()=>client.read({operation:'leads'}),e=>e.code==='invalid_api_response');
});
