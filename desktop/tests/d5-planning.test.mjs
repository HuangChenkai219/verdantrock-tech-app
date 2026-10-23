import test from 'node:test';
import assert from 'node:assert/strict';
import {planningContextKey,scopedValue,providerPurposes,offlinePlan,configurationTarget,controlFieldSchema} from '../src/api/d5-planning.ts';
import {build} from 'esbuild';
import {fileURLToPath} from 'node:url';

const compiled=await build({entryPoints:[fileURLToPath(new URL('../src/api/ControlForm.tsx',import.meta.url))],bundle:true,platform:'node',format:'esm',write:false,jsx:'automatic'});
const {ControlForm}=await import('data:text/javascript;base64,'+Buffer.from(compiled.outputFiles[0].text).toString('base64'));
function elements(node){if(!node||typeof node!=='object')return [];if(Array.isArray(node))return node.flatMap(elements);return [node,...elements(node.props?.children)];}

test('planning context rejects results after actor, role, countries or generation change',()=>{
 const session={employee_id:'actor',role:'admin',countries:['SG']};
 const key=planningContextKey(session,1,'SG');const value={key,value:['existing']};
 assert.deepEqual(scopedValue(value,key),['existing']);
 for(const changed of [{...session,employee_id:'other'},{...session,role:'researcher'},{...session,countries:['MY']}])assert.equal(scopedValue(value,planningContextKey(changed,1,'SG')),null);
 assert.equal(scopedValue(value,planningContextKey(session,2,'SG')),null);
 assert.equal(scopedValue(value,planningContextKey(session,1,'MY')),null);
});
test('purposes come only from returned capabilities and never invent a provider mapping',()=>{
 assert.deepEqual(providerPurposes({capabilities:['facility_discovery','place_discovery']}),['facility_discovery','place_discovery']);
 assert.deepEqual(providerPurposes({capabilities:[]}),[]);
 assert.deepEqual(providerPurposes({capabilities:['contact_evidence','unreviewed','contact_evidence']}),['contact_evidence']);
});
test('offline plan needs a real authorized country and a configured region with industry',()=>{
 const regions=[{key:'real_region',industries:['real_industry']}];
 assert.equal(offlinePlan('',regions,'2026-10-20'),null);
 assert.equal(offlinePlan('MY',[],'2026-10-20'),null);
 assert.equal(offlinePlan('MY',[{key:'empty',industries:[]}],'2026-10-20'),null);
 const plan=offlinePlan('MY',regions,'2026-10-20');
 assert.deepEqual(plan.scope,{country_code:'MY',region:'real_region',industries:['real_industry'],purposes:['registry_identity'],providers:['fixture']});
 assert.equal(plan.handler,'offline_fixture');assert.equal(plan.provider,'fixture');assert.equal(plan.limits.max_requests,0);assert.equal(plan.limits.max_cost_usd,'0');
 assert.equal(plan.schedule.anchor_date,'2026-10-20');
});
test('configuration deep links accept only typed tabs and provider selection stays exact',()=>{
 assert.deepEqual(configurationTarget(new URLSearchParams('tab=provider&provider=osm')),{tab:'provider',provider:'osm'});
 assert.deepEqual(configurationTarget(new URLSearchParams('tab=unknown&provider=osm')),{tab:'country',provider:''});
 assert.deepEqual(configurationTarget(new URLSearchParams('tab=keyword&provider=osm')),{tab:'keyword',provider:''});
});
test('control fields reuse schema resolution through nullable references',()=>{
 const root={$defs:{Limits:{type:'object',required:['max_requests'],properties:{max_requests:{type:'integer',minimum:0,maximum:10}}}}};
 const field=controlFieldSchema({anyOf:[{$ref:'#/$defs/Limits'},{type:'null'}]},root);
 assert.equal(field.nullable,true);assert.equal(field.schema.type,'object');assert.equal(field.schema.properties.max_requests.maximum,10);
 assert.equal(controlFieldSchema({type:'boolean'},root).schema.type,'boolean');
});
test('control form renders schema bounds and booleans and preserves boolean input type',()=>{
 let changed;const schema={required:['enabled','count'],properties:{enabled:{type:'boolean'},count:{type:'integer',minimum:1,maximum:10},optional:{anyOf:[{type:'string',maxLength:40},{type:'null'}]}}};
 const nodes=elements(ControlForm({schema,value:{enabled:true,count:3,optional:null},onChange:value=>changed=value}));
 const enabled=nodes.find(n=>n.type==='input'&&n.props['aria-label']==='enabled');assert.equal(enabled.props.type,'checkbox');assert.equal(enabled.props.required,false);
 enabled.props.onChange({target:{checked:false}});assert.equal(changed.enabled,false);
 const count=nodes.find(n=>n.type==='input'&&n.props['aria-label']==='count');assert.equal(count.props.min,1);assert.equal(count.props.max,10);assert.equal(count.props.required,true);assert.equal(count.props.step,1);
 const optional=nodes.find(n=>n.type==='input'&&n.props['aria-label']==='optional');assert.equal(optional.props.required,false);optional.props.onChange({target:{value:''}});assert.equal(changed.optional,null);
});
test('offline handler lock and trusted region choices apply to actual control fields',()=>{
 const schema={properties:{handler:{type:'string',enum:['offline_fixture','provider']},scope:{type:'object',properties:{region:{type:'string'},industries:{type:'array',items:{type:'string'}}}}}};
 const nodes=elements(ControlForm({schema,value:{handler:'offline_fixture',scope:{region:'configured',industries:['real']}},onChange(){},lockedFields:['handler'],choices:{'scope.region':[{value:'configured',label:'Configured'}],'scope.industries':[{value:'real',label:'Real industry'}]}}));
 const handler=nodes.find(n=>n.type==='select'&&n.props['aria-label']==='handler');assert.equal(handler.props.disabled,true);assert.equal(handler.props.value,'offline_fixture');
 const regions=nodes.find(n=>n.type==='select'&&n.props['aria-label']==='scope.region');assert.deepEqual(elements(regions).filter(n=>n.type==='option'&&n.props.value).map(n=>n.props.value),['configured']);
 const industries=nodes.find(n=>n.type==='select'&&n.props['aria-label']==='scope.industries');assert.equal(industries.props.multiple,true);assert.deepEqual(industries.props.value,['real']);
});
