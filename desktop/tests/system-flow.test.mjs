import test from 'node:test';
import assert from 'node:assert/strict';
import {SystemFlow,validateSystemResponse,profileBody} from '../src/system/flow.ts';
const actor='12345678-1234-4234-8234-123456789abc',operation_id='23456789-1234-4234-8234-123456789abc';
const row={id:actor,kind:'employee',owner:actor,revision:'2',value:{display_name:'Operator',role:'admin',countries:['SG'],enabled:true,preferences:{locale:'en',theme:'dark',timezone:'Asia/Singapore'}}};
const envelope=data=>({api_version:'lead-http.v1',request_id:'test',data});
const receipt={status:'committed',operation_id,actor,action:'profile_update',target:actor,result:row};
const store=()=>{let p=null;return {read:()=>p,save:v=>{p=v;}};};
const request={operation:'update_profile',operation_id,expected_revision:'1',body:profileBody(row)};
test('settings lost response queries original actor receipt without resending payload',async()=>{const calls=[],storage=store();const flow=new SystemFlow(actor,{execute:async r=>{calls.push(r);if(r.operation==='receipt')return envelope(receipt);throw {status:0,code:'api_timeout'};}},storage);await flow.submit(request);assert.deepEqual(calls.map(r=>r.operation),['update_profile','receipt']);assert.equal('body'in calls[1],false);assert.equal(flow.state.pending,null);assert.equal(flow.state.receipt.operation_id,operation_id);assert.equal(storage.read(),null);});
test('uncertain writes persist only IDs, survive reload and block new writes',async()=>{let writes=0;const storage=store(),client={execute:async r=>{if(r.operation==='receipt')throw {status:404,code:'not_found'};writes++;throw {status:0,code:'api_timeout'};}};await new SystemFlow(actor,client,storage).submit(request);assert.deepEqual(Object.keys(storage.read()).sort(),['operation','operation_id','target']);const again=new SystemFlow(actor,client,storage);await again.reconcile();await again.submit({...request,operation_id:crypto.randomUUID()});assert.equal(writes,1);assert.ok(again.state.pending);});
test('wrong actor operation action target or record never settles write',async()=>{for(const bad of [{...receipt,actor:crypto.randomUUID()},{...receipt,operation_id:crypto.randomUUID()},{...receipt,action:'logout'},{...receipt,target:crypto.randomUUID()},{...receipt,result:{...row,id:crypto.randomUUID()}}]){const flow=new SystemFlow(actor,{execute:async()=>envelope(bad)},store());await flow.submit(request);assert.ok(flow.state.pending);assert.equal(flow.state.receipt,null);}});
test('denied stale and invalid writes have no success, broken durable storage blocks delivery',async()=>{for(const status of [403,409,422,428]){let calls=0;const flow=new SystemFlow(actor,{execute:async()=>{calls++;throw {status,code:'rejected'};}},store());await flow.submit(request);assert.equal(calls,1);assert.equal(flow.state.pending,null);assert.equal(flow.state.receipt,null);}let calls=0;const flow=new SystemFlow(actor,{execute:async()=>{calls++;}}, {read:()=>null,save:()=>{throw Error();}});await flow.submit(request);assert.equal(calls,0);assert.equal(flow.state.error.code,'system_storage_unavailable');});
test('profile full write preserves supported server preferences and contains no identity fields',()=>{assert.deepEqual(profileBody(row),{display_name:'Operator',locale:'en',theme:'dark',timezone:'Asia/Singapore'});assert.deepEqual(profileBody({...row,value:{...row.value,preferences:{}}}),{display_name:'Operator',locale:'zh-CN',theme:'system',timezone:'Asia/Singapore'});});
test('paged lists reject stalled offsets wrong ownership and unknown notification status',()=>{const page={items:[],total:null,partial:false,offset:0,limit:50,next_offset:50};assert.equal(validateSystemResponse({operation:'notifications'},envelope(page),actor).data.next_offset,50);for(const data of [{...page,next_offset:0},{...page,items:[{...row,kind:'notification',owner:crypto.randomUUID(),value:{read:false,event:'task_completed',resource_id:actor}}]},{...page,items:[{...row,kind:'notification',value:{read:'false',event:'task_completed',resource_id:actor}}]}])assert.throws(()=>validateSystemResponse({operation:'notifications'},envelope(data),actor));});

test('one forbidden workbench module preserves other actual metrics and unknown never becomes zero',async()=>{const {loadIndependent}=await import('../src/system/workbench.ts');const modules=await loadIndependent({leads:async()=>({candidate_count:3}),crm:async()=>({customers:7}),material:async()=>{throw {status:403,code:'forbidden'};}});assert.equal(modules.leads.data.candidate_count,3);assert.equal(modules.crm.data.customers,7);assert.equal(modules.material.data,null);assert.equal(modules.material.error.status,403);});

test('the workbench publishes a settled module while another module is still waiting',async()=>{
    const {loadIndependent}=await import('../src/system/workbench.ts');
    const slow=Promise.withResolvers();
    const snapshots=[];
    const completion=loadIndependent({leads:async()=>({candidate_count:3}),material:()=>slow.promise},snapshot=>snapshots.push(snapshot));
    try {
        await new Promise(resolve=>setImmediate(resolve));
        assert.equal(snapshots.length,1);
        assert.equal(snapshots[0].leads.data.candidate_count,3);
        assert.equal(snapshots[0].material,undefined);
    } finally {
        slow.reject({status:503,code:'unavailable'});
        await completion;
    }
    assert.equal(snapshots[0].material,undefined);
    assert.equal(snapshots[1].material.error.status,503);
});

test('only the current native DEV_LOCAL Owner profile enters automatically', async () => {
    const { isDevLocalOwnerProfile } = await import('../src/system/flow.ts');
    const local = { ...row, value: { ...row.value, issuer: 'https://dev-local.verdantrock.invalid/windows-owner/v1' } };
    assert.equal(isDevLocalOwnerProfile(local, actor), true);
    assert.equal(isDevLocalOwnerProfile(local, undefined), false);
    assert.equal(isDevLocalOwnerProfile(local, crypto.randomUUID()), false);
    assert.equal(isDevLocalOwnerProfile(row, actor), false);
    assert.equal(isDevLocalOwnerProfile({ ...local, value: { ...local.value, enabled: false } }, actor), false);
    assert.equal(isDevLocalOwnerProfile({ ...local, value: { ...local.value, role: 'researcher' } }, actor), false);
    assert.equal(isDevLocalOwnerProfile({ ...local, value: { ...local.value, issuer: 'https://local-owner.verdantrock/windows' } }, actor), false);
});
