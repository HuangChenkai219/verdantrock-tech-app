// Actual Windows Tauri EXE -> closed Rust enum -> isolated M3.1, without provider traffic.
import {createRequire} from 'node:module';
import {readFile,writeFile,mkdir} from 'node:fs/promises';
import {resolve,dirname} from 'node:path';
import {fileURLToPath} from 'node:url';
import {createHash,randomUUID} from 'node:crypto';
import {createServer} from 'node:net';
import {spawn} from 'node:child_process';
import assert from 'node:assert/strict';
const root=resolve(dirname(fileURLToPath(import.meta.url)),'..'),out=resolve(root,'evidence/d1_4c1');
const require=createRequire(resolve(process.env.CODEX_NODE_MODULES,'playwright/package.json'));const {chromium}=require('playwright');
const env=JSON.parse((await readFile(resolve(out,'environment.json'),'utf8')).replace(/^\uFEFF/,'')),directory=env.directory;
const exe=resolve(root,'src-tauri/target/debug/verdantrock-desktop.exe');
const result={date:'2026-10-18',exeSha256:createHash('sha256').update(await readFile(exe)).digest('hex'),checks:{},configurations:{},routes:[],pageErrors:[],completed:false};
const readbackOnly=process.argv.includes('--readback-only');
const resumeCreated=process.env.D14C1_RESUME_CREATED==='1';
if(resumeCreated){const earlier=JSON.parse(await readFile(resolve(out,'e2e-creation-before-row-fix.json'),'utf8'));assert.equal(earlier.exeSha256,result.exeSha256);assert.equal(earlier.checks.seven_kinds_native_created,true);result.resumed_creation_evidence='e2e-creation-before-row-fix.json';}
const delay=ms=>new Promise(r=>setTimeout(r,ms));await mkdir(resolve(out,'screenshots'),{recursive:true});
async function checkpoint(stage){result.stage=stage;await writeFile(resolve(out,readbackOnly?'e2e-readback.json':'e2e.json'),JSON.stringify(result,null,2));console.log(stage);}
async function launch(role='admin'){
 const server=createServer();await new Promise(r=>server.listen(0,'127.0.0.1',r));const port=server.address().port;await new Promise(r=>server.close(r));
 const config=resolve(role==='researcher'?directory:directory+'_'+role,'desktop-connection.json');
 const child=spawn(exe,[],{cwd:root,stdio:'ignore',env:{...process.env,VERDANTROCK_D13_CONFIG:config,WEBVIEW2_USER_DATA_FOLDER:resolve(directory,`c1-${role}-${port}`),WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS:`--remote-debugging-port=${port}`}});
 let browser;for(let n=0;n<100;n++){try{browser=await chromium.connectOverCDP(`http://127.0.0.1:${port}`);break;}catch{await delay(250);}}
 assert.ok(browser,'native WebView2 required');const context=browser.contexts()[0],page=context.pages()[0]||await context.waitForEvent('page');page.setDefaultTimeout(15000);
 await page.waitForFunction(()=>location.origin==='http://tauri.localhost'&&document.querySelector('input'));
 const cdp=await context.newCDPSession(page);await cdp.send('Emulation.setDeviceMetricsOverride',{width:1440,height:900,deviceScaleFactor:1,mobile:false});page.on('pageerror',e=>result.pageErrors.push(e.message));
 const invoke=(command,request)=>page.evaluate(async({command,request})=>{try{return {ok:true,value:await window.__TAURI_INTERNALS__.invoke(command,{request})};}catch(error){return {ok:false,error};}},{command,request});
 return {page,cdp,invoke,config:r=>invoke('api_config',r),read:r=>invoke('api_read',r),pid:child.pid,
  enter:async()=>{if(await page.locator('input[type=password]').count()){await page.locator('input').first().fill('ISOLATED C1');await page.locator('input[type=password]').fill('demo-only');await page.getByRole('button',{name:'进入隔离演示',exact:true}).click();}await delay(200);},
  close:async()=>{child.kill();await Promise.race([browser.close().catch(()=>{}),delay(2500)]);}};
}
let app;
async function config(r){const x=await app.config(r);assert.ok(x.ok,JSON.stringify(x.error));return x.value.data;}
async function read(r){const x=await app.read(r);assert.ok(x.ok,JSON.stringify(x.error));return x.value.data;}
async function tab(label){await app.page.getByRole('tab',{name:label,exact:true}).click();await delay(150);}
async function fill(fields,prefix='0'){
 for(const [name,value] of Object.entries(fields)){
  const el=app.page.getByLabel(prefix+':'+name,{exact:true});const type=await el.evaluate(e=>({tag:e.tagName,type:e.type}));
  if(type.tag==='SELECT')await el.selectOption(value===null?'':value);
  else if(type.type==='checkbox')await el.setChecked(value);
  else await el.fill(Array.isArray(value)?(name==='bbox'?JSON.stringify(value):value.join('\n')):String(value));
 }
}
async function saved(){await app.page.getByRole('button',{name:'保存草稿',exact:true}).click();await app.page.locator('.modal').waitFor({state:'hidden'});return app.page.locator('[data-config-verified]').evaluateAll(nodes=>nodes.map(n=>n.getAttribute('data-config-verified')));}
async function create(label,fields){await tab(label);
 if(resumeCreated){const kinds={'国家配置':'country','地区配置':'region','行业优先级':'industry','关键词配置':'keyword','搜索规则':'search_rule','Provider配置':'provider','运行计划':'execution_policy'};const list=await config({operation:'list',kind:kinds[label]});const existing=list.items.find(r=>Object.entries(fields).every(([key,value])=>key.includes('.')||JSON.stringify(r.value[key])===JSON.stringify(value)));if(existing)return existing;}
 await app.page.locator('[data-config-add]').click();await fill(fields);const ids=await saved();assert.equal(ids.length,1);const r=await config({operation:'detail',id:ids[0]});assert.equal(r.effective,false);return r;}
async function row(id){const r=app.page.locator('table tbody tr').filter({has:app.page.getByRole('cell',{name:id,exact:true})});await r.waitFor();return r;}
async function edit(label,previous,fields){await tab(label);await (await row(previous.id)).getByRole('button',{name:'编辑',exact:true}).click();await app.page.locator('[data-config-form]').waitFor();await fill(fields);const ids=await saved();assert.deepEqual(ids,[previous.id]);const fresh=await config({operation:'detail',id:previous.id});assert.equal(Number(fresh.revision),Number(previous.revision)+1);return fresh;}
async function transport(){try{return (await readFile(resolve(directory,'configuration-transport.jsonl'),'utf8')).trim().split('\n').filter(Boolean).map(JSON.parse);}catch{return [];}}
try{
 app=await launch();result.pid=app.pid;await app.enter();await app.page.goto('http://tauri.localhost/#/leads/config');await app.page.locator('[data-connection-state=connected]').waitFor();await app.page.locator('[data-config-add]:not(:disabled)').waitFor();
 if(readbackOnly){
  const before=(await transport()).length;result.records={};
  const cases=[
   ['国家配置','country','code','SG',{name:'Re-read and saved draft'}],
   ['地区配置','region','key','c1_west',{name:'West · edited draft'}],
   ['行业优先级','industry','key','c1_concrete',{priority:2,enabled:true}],
   ['关键词配置','keyword','language','en',{terms:['ready mix concrete','真实配置关键词'],exclusions:['contractor','贸易商']}],
   ['搜索规则','search_rule','industry','c1_concrete',{providers:['sg_acra']}],
   ['Provider配置','provider','provider','sg_acra',{priority:8}],
   ['运行计划','execution_policy','industry','c1_concrete',{'schedule.timezone':'Asia/Kuala_Lumpur',daily_runs:2,requests_per_run:4,requests_per_day:8,budget_microusd:250000}],
  ];
  for(const [label,kind,key,value,expected] of cases){
   const rows=(await config({operation:'list',kind})).items;result.records[kind]=rows;const persisted=rows.find(r=>r.value[key]===value);assert.ok(persisted);
   await tab(label);await (await row(persisted.id)).getByRole('button',{name:'编辑',exact:true}).click();await app.page.locator('[data-config-form]').waitFor();
   for(const [field,expectedValue] of Object.entries(expected)){
    assert.deepEqual(field.split('.').reduce((v,k)=>v[k],persisted.value),expectedValue);
    const el=app.page.getByLabel('0:'+field,{exact:true}),type=await el.evaluate(e=>({tag:e.tagName,type:e.type,multiple:e.multiple}));
    const displayed=type.type==='checkbox'?await el.isChecked():type.multiple?await el.evaluate(e=>Array.from(e.selectedOptions,o=>o.value)):type.tag==='TEXTAREA'?(await el.inputValue()).split('\n'):type.type==='number'?Number(await el.inputValue()):await el.inputValue();
    assert.deepEqual(displayed,expectedValue);
   }
   await app.page.screenshot({path:resolve(out,`screenshots/readback-${kind}.png`),scale:'css'});await app.page.getByRole('button',{name:'取消',exact:true}).click();result.checks[kind]=true;
  }
  const regions=result.records.region;const city=regions.find(r=>r.value.key==='c1_city'),district=regions.find(r=>r.value.key==='c1_district'),parent=regions.find(r=>r.value.key==='c1_west');assert.equal(city.value.parent_id,parent.id);assert.equal(district.value.parent_id,city.id);
  assert.equal((await transport()).length,before);result.checks.readback_has_no_writes=true;result.completed=true;await checkpoint('complete');
 }else{
 if(!resumeCreated)assert.deepEqual((await config({operation:'list',kind:'country'})).items,[]);result.checks.empty_real_no_mock=true;
 assert.equal((await read({operation:'leads',country_code:'SG'})).items.length,7);
 await delay(1500);result.worker_before=await read({operation:'plans'});result.worker_history_before=await read({operation:'history'});
 await checkpoint('connected_empty_real_config');
 let country=await create('国家配置',{code:'SG',name:'Singapore · ISOLATED C1'});const malaysia=await create('国家配置',{code:'MY',name:'Malaysia · ISOLATED C1'});
 let region=await create('地区配置',{country_code:'SG',key:'c1_west',name:'West',level:'state',bbox:[103.5,1.1,104,1.6]});
 const city=await create('地区配置',{country_code:'SG',key:'c1_city',name:'City',level:'city',parent_id:region.id});
 const district=await create('地区配置',{country_code:'SG',key:'c1_district',name:'District',level:'district',parent_id:city.id});
 const johor=await create('地区配置',{country_code:'MY',key:'c1_johor',name:'Johor',level:'state'});
 await app.page.locator('[data-config-add]').click();await fill({country_code:'SG',parent_id:city.id,bbox:[103.5,1.1,104,1.6]});await fill({country_code:'MY'});
 assert.equal(await app.page.getByLabel('0:parent_id',{exact:true}).inputValue(),'');assert.equal(await app.page.getByLabel('0:bbox',{exact:true}).inputValue(),'');
 const parents=await app.page.getByLabel('0:parent_id',{exact:true}).locator('option').allTextContents();assert.ok(parents.includes('Johor'));assert.ok(!parents.some(p=>p.includes('City')));await app.page.getByRole('button',{name:'取消',exact:true}).click();
 result.checks.country_switch_and_parent_hierarchy=true;
 let industry=await create('行业优先级',{key:'c1_concrete',name:'混凝土生产商',priority:1});
 let keyword=await create('关键词配置',{country_code:'SG',industry:'c1_concrete',language:'en',terms:['ready mix concrete','precast "concrete", company'],exclusions:['contractor','trader']});
 const chinese=await create('关键词配置',{country_code:'SG',industry:'c1_concrete',language:'zh-CN',terms:['预拌混凝土','预制构件'],exclusions:['贸易商']});
 let rule=await create('搜索规则',{country_code:'SG',region:'c1_city',industry:'c1_concrete',providers:['sg_acra','osm']});
 let provider=await create('Provider配置',{provider:'sg_acra',country_code:'SG',region:'c1_city',industry:'c1_concrete',priority:1,purposes:['registry_identity']});
 let policy=await create('运行计划',{country_code:'SG',region:'c1_city',industry:'c1_concrete','schedule.timezone':'Asia/Singapore','schedule.local_time':'09:00:00','schedule.anchor_date':'2026-10-19',daily_runs:1,requests_per_run:6,requests_per_day:6,budget_microusd:0});
 result.checks.seven_kinds_native_created=true;await checkpoint('seven_types_created');
 country=await edit('国家配置',country,{name:'Singapore · edited draft'});
 region=await edit('地区配置',region,{name:'West · edited draft'});
 industry=await edit('行业优先级',industry,{priority:2});
 keyword=await edit('关键词配置',keyword,{terms:['ready mix concrete','真实配置关键词'],exclusions:['contractor','贸易商']});
 rule=await edit('搜索规则',rule,{providers:['sg_acra']});provider=await edit('Provider配置',provider,{priority:8});
 policy=await edit('运行计划',policy,{'schedule.timezone':'Asia/Kuala_Lumpur',daily_runs:2,requests_per_run:4,requests_per_day:8,budget_microusd:250000});
 result.checks.seven_kinds_native_edited_and_reread=true;
 result.configurations={country,malaysia,region,city,district,johor,industry,keyword,chinese,rule,provider,policy};
 await app.page.screenshot({path:resolve(out,'screenshots/policy-draft.png'),scale:'css'});
 await tab('行业优先级');await (await row(industry.id)).getByRole('button',{name:'停用草稿',exact:true}).click();await saved();assert.equal((await config({operation:'detail',id:industry.id})).value.enabled,false);
 await (await row(industry.id)).getByRole('button',{name:'启用草稿',exact:true}).click();await saved();result.checks.draft_enable_only=true;
 await tab('国家配置');await (await row(country.id)).getByRole('button',{name:'编辑',exact:true}).click();await app.page.locator('[data-config-form]').waitFor();
 const concurrent=await config({operation:'update',operation_id:randomUUID(),id:country.id,expected_revision:country.revision,body:{kind:'country',value:{...country.value,name:'Concurrent saved draft'}}});
 await fill({name:'Stale form must not overwrite'});await app.page.getByRole('button',{name:'保存草稿',exact:true}).click();await app.page.locator('.modal [data-api-error=revision_conflict]').waitFor();assert.equal((await config({operation:'detail',id:country.id})).value.name,'Concurrent saved draft');
 result.checks.version_conflict={status:409,code:'revision_conflict'};await app.page.screenshot({path:resolve(out,'screenshots/version-conflict.png'),scale:'css'});
 await app.page.getByRole('button',{name:'丢弃本表单修改并重新读取当前版本',exact:true}).click();await app.page.getByLabel('0:name',{exact:true}).waitFor();await app.page.waitForFunction(()=>document.querySelector('[aria-label="0:name"]')?.value==='Concurrent saved draft');await fill({name:'Re-read and saved draft'});await saved();
 assert.equal((await config({operation:'detail',id:country.id})).revision,String(Number(concurrent.revision)+1));result.checks.conflict_reload_then_save=true;
 // Two identical native deliveries still result in exactly one POST.
 const key=randomUUID(),command={operation:'create',operation_id:key,body:{kind:'industry',value:{key:'c1_duplicate',name:'Duplicate test'}}};
 const replies=await Promise.all([app.config(command),app.config(command)]);assert.equal(replies.filter(r=>r.ok).length,1);assert.equal(replies.find(r=>!r.ok).error.code,'configuration_result_query_required');assert.equal((await transport()).filter(r=>r.operation_id===key).length,1);result.checks.concurrent_native_once=true;
 for(const extra of [{id:randomUUID()},{url:'https://evil.invalid'},{actor:'admin'},{method:'DELETE'}])assert.equal((await app.config({...command,operation_id:randomUUID(),...extra})).ok,false);
 assert.equal((await app.config({operation:'delete',id:country.id})).ok,false);assert.equal((await app.config({operation:'publish',id:country.id})).ok,false);result.checks.closed_native_surface=true;
 const invalid=await app.config({operation:'create',operation_id:randomUUID(),body:{kind:'keyword',value:{country_code:'SG',industry:'c1_concrete',language:'invalid',terms:['test']}}});assert.equal(invalid.error.status,422);result.checks.validation_rejected=true;
 // Atomic batch UI, including the server's existing one-item result shape.
 await tab('行业优先级');await app.page.getByRole('button',{name:'批量新增',exact:true}).click();await fill({key:'c1_batch1',name:'Batch one'});await app.page.getByRole('button',{name:'再加一项（最多20项）',exact:true}).click();await fill({key:'c1_batch2',name:'Batch two'},'1');assert.equal((await saved()).length,2);
 await app.page.getByRole('button',{name:'批量新增',exact:true}).click();await fill({key:'c1_single_batch',name:'One item batch'});assert.equal((await saved()).length,1);result.checks.batch_create=true;
 const atomic=await app.config({operation:'batch',operation_id:randomUUID(),items:[{kind:'industry',value:{key:'c1_atomic',name:'atomic'}},{kind:'industry',value:{key:'c1_atomic',name:'atomic'}}]});assert.equal(atomic.error.status,409);assert.ok(!(await config({operation:'list',kind:'industry'})).items.some(r=>r.value.key==='c1_atomic'));result.checks.batch_rollback=true;
 const before=(await transport()).length;await writeFile(resolve(directory,'d14c1-faults.json'),JSON.stringify({next_success:'delay_after_commit'}));
 const timeout=await create('行业优先级',{key:'c1_timeout',name:'Committed before timeout'});assert.equal((await transport()).length,before+1);result.checks.timeout_receipt_without_repost=true;
 await app.page.locator('[data-config-add]').click();await fill({key:'c1_interrupted',name:'Renderer interruption'});await writeFile(resolve(directory,'d14c1-faults.json'),JSON.stringify({next_success:'delay_after_commit'}));const previous=(await transport()).length;
 await app.page.getByRole('button',{name:'保存草稿',exact:true}).click();for(let n=0;n<80&&(await transport()).length===previous;n++)await delay(25);
 await app.page.reload();await app.enter();await app.page.goto('http://tauri.localhost/#/leads/config');await app.page.locator('[data-config-pending]').waitFor();await app.page.getByRole('button',{name:'查询配置操作结果',exact:true}).click();await app.page.locator('[data-config-verified]').waitFor();assert.equal((await transport()).length,previous+1);result.checks.renderer_reload_without_repost=true;
 await tab('地区配置');await (await row(district.id)).click();await app.page.getByRole('tab',{name:'版本审计',exact:true}).click();await app.page.getByText('configuration_write',{exact:false}).waitFor();await app.page.getByRole('tab',{name:'激活状态',exact:true}).click();await app.page.getByText('source_authorization_required',{exact:false}).waitFor();const active=await config({operation:'activation',id:district.id});assert.equal(active.effective,false);assert.deepEqual(active.published_snapshots,[]);assert.equal(active.real_network_enabled,false);result.checks.history_and_inactive=true;await app.page.screenshot({path:resolve(out,'screenshots/history-activation.png'),scale:'css'});await app.page.getByRole('button',{name:'关闭',exact:true}).click();
 assert.deepEqual(await read({operation:'plans'}),result.worker_before);assert.deepEqual(await read({operation:'history'}),result.worker_history_before);result.checks.worker_plans_and_history_unchanged=true;
 for(const route of ['/workbench','/leads/overview','/leads/tasks','/leads/database','/leads/config','/leads/sources','/leads/logs','/customers/overview','/customers/database','/customers/follow','/customers/opps','/customers/analysis','/material/overview','/material/products','/material/experiments','/material/files','/material/plan','/material/results','/settings/account','/settings/notifications','/settings/module/leads','/settings/appearance']){await app.page.goto('http://tauri.localhost/#'+route);await delay(180);assert.ok((await app.page.locator('body').innerText()).length>50);result.routes.push(route);}
 await app.page.goto('http://tauri.localhost/#/leads/config');await tab('地区配置');await app.cdp.send('Emulation.setDeviceMetricsOverride',{width:1280,height:800,deviceScaleFactor:1,mobile:false});await app.page.screenshot({path:resolve(out,'screenshots/config-1280.png'),scale:'css'});result.checks.layout_1280=true;
 // B native export request regression under a separate scoped researcher, no save dialog.
 await app.close();app=await launch('researcher');await app.enter();await app.page.goto('http://tauri.localhost/#/leads/config');await app.page.locator('[data-api-error=forbidden]').first().waitFor();assert.equal(await app.page.locator('[data-config-add]').isDisabled(),true);const denied=await app.config({...command,operation_id:randomUUID()});assert.equal(denied.error.status,403);result.checks.permission_refusal={status:403,code:denied.error.code};await app.page.screenshot({path:resolve(out,'screenshots/permission-refusal.png'),scale:'css'});
 const exported=await app.invoke('api_export',{operation:'create',operation_id:randomUUID(),mode:'review',query:{country_code:'SG',provider:'sg_acra',limit:100},expires_in_seconds:900});assert.equal(exported.value.data.value.receipt.exported_records,7);result.checks.d13_and_export_read_regression=true;
 await app.close();app=await launch('missing');await app.enter();const missing=await app.config({operation:'schema'});assert.equal(missing.error.status,401);result.checks.missing_identity={status:401,code:missing.error.code};
 assert.equal(result.pageErrors.length,0);result.completed=true;await checkpoint('complete');
 }
}catch(e){result.error=String(e.stack||e);if(app)await app.page.screenshot({path:resolve(out,'screenshots/failure.png'),scale:'css'}).catch(()=>{});await checkpoint('failed');throw e;}finally{if(app)await app.close();}
