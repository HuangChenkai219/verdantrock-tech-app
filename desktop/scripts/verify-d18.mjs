// Real Windows EXE -> fixed Rust bridge -> isolated API -> original owned Worker.
// Browser plugin is not available; existing Playwright CDP workflow targets the
// actual WebView2 window, with no request mocking or real external Provider.
import {createRequire} from 'node:module';
import {readFile,writeFile,mkdir} from 'node:fs/promises';
import {resolve,dirname} from 'node:path';
import {fileURLToPath} from 'node:url';
import {createHash,randomUUID} from 'node:crypto';
import {createServer} from 'node:net';
import {spawn,spawnSync} from 'node:child_process';
import assert from 'node:assert/strict';
const desktop=resolve(dirname(fileURLToPath(import.meta.url)),'..'),root=resolve(desktop,'..'),out=resolve(desktop,'evidence/d18');
const prepared=JSON.parse(await readFile(resolve(out,'workspace.json'),'utf8')),directory=prepared.directory;
const exe=resolve(desktop,'artifacts/windows/verdantrock-desktop-d18.exe');
const {chromium}=createRequire(resolve(process.env.CODEX_NODE_MODULES,'playwright/package.json'))('playwright');
const delay=ms=>new Promise(r=>setTimeout(r,ms));
const stamp=new Date().toISOString().replace(/[:.]/g,'-'),attempt=resolve(out,'native-'+stamp+'.json');
const result={date:new Date().toISOString(),workspace:prepared.workspace_id,exeSha256:createHash('sha256').update(await readFile(exe)).digest('hex'),
 checks:{},records:{},pageErrors:[],completed:false,browser:'Playwright CDP actual Windows WebView2; Browser plugin unavailable',real_external_requests:0,real_new_leads:0,production_authorized:false};
if(process.env.D18_RESUME){const previous=JSON.parse(await readFile(process.env.D18_RESUME,'utf8'));assert.equal(previous.workspace,result.workspace);assert.equal(previous.exeSha256,result.exeSha256);result.checks=previous.checks;result.records=previous.records;result.continued_from=process.env.D18_RESUME;}
let apps=[];await mkdir(resolve(out,'screenshots'),{recursive:true});
async function checkpoint(stage){result.stage=stage;await writeFile(attempt,JSON.stringify(result,null,2));console.log(stage);}
async function until(fn,check,n=100){let value;for(let k=0;k<n;k++){value=await fn();if(check(value))return value;await delay(200);}assert.fail(JSON.stringify(value));}
async function launch(role){const server=createServer();await new Promise(r=>server.listen(0,'127.0.0.1',r));const port=server.address().port;await new Promise(r=>server.close(r));
 const config=resolve(directory,'../'+directory.split(/[\\/]/).pop()+'_d18_'+role,'desktop-connection.json');
 const child=spawn(exe,[],{cwd:desktop,windowsHide:false,stdio:'ignore',env:{...process.env,VERDANTROCK_DEV_ROOT:root,VERDANTROCK_DEV_ROLE:role,VERDANTROCK_D13_CONFIG:config,
  WEBVIEW2_USER_DATA_FOLDER:resolve(directory,'d18-native-'+role),WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS:`--remote-debugging-port=${port}`}});
 const app={child,role};apps.push(app);let browser;
 for(let k=0;k<100;k++){try{browser=await chromium.connectOverCDP(`http://127.0.0.1:${port}`);break;}catch{await delay(250);}}
 assert.ok(browser,'Actual Windows WebView2 required');app.browser=browser;app.page=browser.contexts()[0].pages()[0];app.page.setDefaultTimeout(18000);
 app.page.on('pageerror',e=>result.pageErrors.push({role,message:e.message}));
 await app.page.waitForFunction(()=>location.origin==='http://tauri.localhost'&&document.body.innerText.length>20);
 if(await app.page.locator('input[type=password]').count()){await app.page.locator('input').first().fill('D18 ISOLATED UI');await app.page.locator('input[type=password]').fill('demo-only');await app.page.getByRole('button',{name:'进入隔离演示',exact:true}).click();await app.page.locator('main').first().waitFor();}
 return app;
}
async function raw(app,request){return app.page.evaluate(async request=>{try{return {ok:true,value:await window.__TAURI_INTERNALS__.invoke('api_control',{request})};}catch(error){return {ok:false,error};}},request);}
async function data(app,request){const r=await raw(app,request);assert.ok(r.ok,JSON.stringify(r.error));return r.value.data;}
async function go(app,path){await app.page.goto('http://tauri.localhost/#'+path);await app.page.locator('main').first().waitFor();if(path==='/leads/sources')await app.page.getByRole('tab',{name:'真实多来源准备',exact:true}).click();await app.page.locator('.collection-control').first().waitFor();await delay(350);}
async function shot(app,name){await app.page.screenshot({path:resolve(out,'screenshots',name+'.png'),scale:'css'});}
const panel=app=>app.page.locator('.collection-control').first();
async function task(app,id){return data(app,{operation:'collection_task',id});}
async function selectTask(app,id){const t=await task(app,id);await panel(app).getByRole('button',{name:'刷新控制状态',exact:true}).click();await panel(app).getByRole('button',{name:t.definition.name,exact:true}).click();return t;}
async function action(app,id,label){await selectTask(app,id);await panel(app).getByRole('button',{name:label,exact:true}).click();const d=app.page.getByRole('dialog').filter({hasText:'确认采集控制操作'}).last();
 await d.getByLabel('操作理由',{exact:true}).fill('D18 native isolated '+label);await d.getByRole('button',{name:'确认提交',exact:true}).click();await until(()=>d.count(),n=>n===0);return task(app,id);}
async function grantUI(admin,researcher){const cat=await data(admin,{operation:'collection_catalog'});const employee=await researcher.page.evaluate(async()=> (await window.__TAURI_INTERNALS__.invoke('api_read',{request:{operation:'session'}})).data.employee_id);
 await panel(admin).getByRole('tab',{name:'离线委托与门禁',exact:true}).click();await panel(admin).getByRole('button',{name:'签发离线委托',exact:true}).click();
 const d=admin.page.getByRole('dialog').filter({hasText:'签发范围化离线委托'}).last();await shot(admin,'00-grant-modal');await d.getByRole('combobox',{name:/已有有效员工/}).selectOption(employee);
 for(const code of ['SG','MY']){const country=cat.countries.find(r=>r.value.code===code);await d.getByRole('checkbox',{name:String(country.value.name),exact:true}).check();}
 const end=new Date(Date.now()+45*60000);const local=new Date(end.getTime()-end.getTimezoneOffset()*60000).toISOString().slice(0,16);
 await d.getByLabel('有效截止（本地时间）',{exact:true}).fill(local);await d.getByLabel('最大运行次数',{exact:true}).fill('100');await d.getByLabel('授权理由',{exact:true}).fill('D18 native SYNTHETIC offline authorization only');
 await d.getByRole('button',{name:'确认签发离线委托',exact:true}).click();await until(()=>d.count(),n=>n===0);
 const current=await data(admin,{operation:'collection_catalog'});const granted=current.grants.find(g=>g.employee_id===employee&&!g.revoked);
 assert.ok(granted);result.records.grant_id=granted.grant_id;result.records.employee_id=employee;result.checks.native_scoped_grant=true;await shot(admin,'01-scoped-grant');await checkpoint('grant');
}
async function createTaskUI(app,name){const cat=await data(app,{operation:'collection_catalog'});await panel(app).getByRole('button',{name:'刷新控制状态',exact:true}).click();await until(()=>panel(app).getByRole('button',{name:'一键采集',exact:true}).isEnabled(),Boolean);
 await panel(app).getByRole('button',{name:'一键采集',exact:true}).click();const d=app.page.getByRole('dialog').filter({hasText:'一键采集 · 多国家任务参数'}).last();await d.getByLabel('任务名称',{exact:true}).fill(name);
 for(const code of ['SG','MY']){const country=cat.countries.find(r=>r.value.code===code);await d.getByRole('checkbox',{name:String(country.value.name)+' · '+code,exact:true}).check();const city=cat.regions.find(r=>r.value.country_code===code&&r.value.key==='d18_'+code.toLowerCase()+'_city');assert.ok(city);await d.getByRole('checkbox',{name:new RegExp(String(city.value.name).replace(/[.*+?^${}()|[\]\\]/g,'\\$&'))}).check();}
 const industry=cat.industries.find(r=>r.value.key==='ready_mix_concrete_manufacturer');await d.getByRole('combobox',{name:/行业及优先级/}).selectOption(industry.id);
 const keyword=d.getByRole('checkbox',{name:/SG · en · ready mix concrete/});await keyword.check();
 await d.getByRole('checkbox',{name:/Synthetic offline fixture/}).check();assert.ok(await d.getByRole('checkbox',{name:/sg_acra/}).isDisabled());
 await d.getByLabel('目标真实净新增',{exact:true}).fill('5');await d.getByLabel('每日时刻（逗号分隔）',{exact:true}).fill('09:00,14:30');
 await shot(app,'02-multicountry-parameters');await d.getByRole('button',{name:'保存采集任务',exact:true}).click();await until(()=>d.count(),n=>n===0);
 const rows=await data(app,{operation:'collection_tasks'});const created=rows.items.find(t=>t.definition.name===name);assert.ok(created);assert.equal(created.definition.targets.length,2);assert.equal(created.definition.schedule.local_times.length,2);assert.equal(created.counts.real_net_new,0);
 result.records.task_id=created.task_id;result.checks.native_multicountry_create=true;await checkpoint('created');return created;
}
function manager(command){const r=spawnSync(resolve(root,'.venv/Scripts/python.exe'),['-I','-X','utf8',resolve(root,'scripts/d4_workspaces.py'),command,'--id',prepared.workspace_id,'--role','admin','--operation-id',randomUUID()],{cwd:root,windowsHide:true,encoding:'utf8',timeout:50000});assert.equal(r.status,0,r.stdout+r.stderr);return JSON.parse(r.stdout).data;}
try{
 if(process.env.D18_EXTRA){manager('stop');manager('start');}
 const admin=await launch('admin');let researcher=await launch('researcher');await go(admin,'/leads/tasks');await go(researcher,'/leads/tasks');
 result.checks.native_identity_and_connection=true;
 if(process.env.D18_EXTRA){
  result.records.primary_task_id=result.records.task_id;
  const created=await createTaskUI(researcher,'D18 自动时隙补验 '+stamp),id=created.task_id;
  await until(()=>task(researcher,id),t=>t.status==='target_shortfall');await selectTask(researcher,id);
  await until(()=>panel(researcher).innerText(),s=>s.includes('target_shortfall'));await shot(researcher,'08-visible-shortfall');
  await panel(researcher).getByRole('button',{name:'开启自动',exact:true}).click();const d=researcher.page.getByRole('dialog').filter({hasText:'确认采集控制操作'}).last();
  await d.getByLabel('时区',{exact:true}).fill('UTC');const when=new Date(Date.now()+8000).toISOString().slice(11,19);await d.getByLabel('每日时刻（逗号分隔）',{exact:true}).fill(when);
  await d.getByLabel('操作理由',{exact:true}).fill('D18 actual owned Worker daily slot, offline only');await d.getByRole('button',{name:'确认提交',exact:true}).click();await until(()=>d.count(),n=>n===0);
  await until(()=>task(researcher,id),t=>t.children.length>=4);result.checks.native_actual_scheduled_dispatch=true;
  const transport=resolve(directory,'control-transport.jsonl');const before=(await readFile(transport,'utf8')).trim().split('\n').length;
  await writeFile(resolve(directory,'d14c-faults.json'),JSON.stringify({next_success:'delay_after_commit'}));await action(researcher,id,'关闭自动');
  await delay(600);const calls=(await readFile(transport,'utf8')).trim().split('\n').slice(before).map(s=>JSON.parse(s));assert.equal(calls.length,1);assert.equal(calls[0].status,200);
  result.checks.native_unknown_write_original_receipt_no_resend=true;result.records.fault_operation_id=calls[0].operation_id;
  await until(()=>task(researcher,id),t=>t.status==='target_shortfall');const finished=await task(researcher,id);assert.equal(finished.counts.real_net_new,0);assert.equal(finished.counts.offline_processed,6);assert.equal(finished.counts.processed_records,12);
  await action(researcher,id,'停止');result.checks.native_schedule_edit_hash_binding=true;await shot(researcher,'09-auto-slot-results');
  result.records.supplement_task_id=id;assert.equal(result.pageErrors.length,0);result.completed=true;await checkpoint('complete');
 }else{
 if(!result.checks.native_grant_permission_denied){await grantUI(admin,researcher);
 const created=await createTaskUI(researcher,'D18 原生双国家 '+stamp);const id=created.task_id;
 await action(researcher,id,'暂停');await until(()=>task(researcher,id),t=>t.status==='paused');let paused=await task(researcher,id);assert.ok(paused.children.some(c=>c.status==='paused'));const checkpointCounts=paused.children.map(c=>[c.run_id,c.processed_records]);
 result.checks.native_run_pause_checkpoint=true;await shot(researcher,'03-paused-checkpoint');await checkpoint('paused');
 await action(researcher,id,'继续');await until(()=>task(researcher,id),t=>t.status==='target_shortfall');const completed=await task(researcher,id);assert.equal(completed.counts.real_net_new,0);assert.equal(completed.counts.offline_processed,6);
 for(const [run,count] of checkpointCounts){assert.equal(completed.children.find(c=>c.run_id===run).processed_records,3);assert.ok(count<=3);}
 result.checks.native_continue_same_runs_no_double_count=true;result.checks.synthetic_not_net_new=true;await shot(researcher,'04-completed-shortfall');await checkpoint('continued');
 await action(researcher,id,'开启自动');assert.equal((await task(researcher,id)).automatic_enabled,true);assert.ok((await task(researcher,id)).next_run_at);await action(researcher,id,'关闭自动');assert.equal((await task(researcher,id)).automatic_enabled,false);
 const before=(await task(researcher,id)).children.length;await action(researcher,id,'立即开始');assert.ok((await task(researcher,id)).children.length>before);result.checks.native_auto_off_manual_still_allowed=true;
 await action(researcher,id,'停止');await until(()=>task(researcher,id),t=>['stopped','cancelled'].includes(t.status));result.checks.native_stop_safe=true;await shot(researcher,'05-stopped');await checkpoint('stopped');
 await panel(admin).getByRole('tab',{name:'离线委托与门禁',exact:true}).click();const all=panel(admin).locator('tr').filter({hasText:'全部来源'});await all.getByRole('button',{name:'紧急停止',exact:true}).click();let d=admin.page.getByRole('dialog').filter({hasText:'确认采集控制操作'}).last();await d.getByLabel('操作理由',{exact:true}).fill('D18 native emergency isolation check');await d.getByRole('button',{name:'确认提交',exact:true}).click();await until(()=>d.count(),n=>n===0);
 let gate=(await data(admin,{operation:'collection_catalog'})).emergency.find(e=>e.provider==='*');assert.equal(gate.stopped,true);result.checks.native_emergency_stop=true;await shot(admin,'06-emergency-stop');
 await panel(admin).getByRole('button',{name:'刷新控制状态',exact:true}).click();await all.getByRole('button',{name:'重开范围门禁',exact:true}).click();d=admin.page.getByRole('dialog').filter({hasText:'确认采集控制操作'}).last();await d.getByLabel('操作理由',{exact:true}).fill('D18 native reviewed scope reopen');await d.getByRole('button',{name:'确认提交',exact:true}).click();await until(()=>d.count(),n=>n===0);assert.equal((await data(admin,{operation:'collection_catalog'})).emergency.find(e=>e.provider==='*').stopped,false);result.checks.native_emergency_reopen=true;await checkpoint('emergency');
 // The regular employee cannot issue a delegation, even through the closed
 // native request enum. This is a real backend RBAC rejection, not UI-only.
 const denied=await raw(researcher,{operation:'collection_grant',operation_id:randomUUID(),body:{employee_id:result.records.employee_id,countries:['SG'],provider_ids:['fixture'],valid_from:new Date().toISOString(),valid_until:new Date(Date.now()+600000).toISOString(),max_requests:0,daily_max_requests:0,max_cost_microusd:0,daily_max_cost_microusd:0,maximum_runs:1,reason:'D18 permission deny test'}});
 assert.equal(denied.ok,false);assert.equal(denied.error.status,403);result.checks.native_grant_permission_denied=true;
 }
 for(const path of ['/leads/logs','/leads/config','/leads/sources','/settings/module/leads']){await go(admin,path);await panel(admin).getByRole('button',{name:'打开采集控制',exact:true}).click();await admin.page.getByRole('heading',{name:'自主采集控制',exact:true}).waitFor();result.checks['entry:'+path]=true;}
 const id=result.records.task_id;assert.ok(id);await go(researcher,'/leads/tasks');const saved=await task(researcher,id);await researcher.browser.close();researcher.child.kill();await delay(500);researcher=await launch('researcher');await go(researcher,'/leads/tasks');const reread=await task(researcher,id);assert.equal(reread.task_id,saved.task_id);assert.equal(reread.status,saved.status);assert.equal(reread.counts.offline_processed,saved.counts.offline_processed);result.checks.native_window_restart_readback=true;
 manager('stop');manager('start');const afterWorkerRestart=await until(()=>task(researcher,id),t=>t.task_id===id);assert.equal(afterWorkerRestart.counts.offline_processed,saved.counts.offline_processed);assert.equal(afterWorkerRestart.status,saved.status);result.checks.native_backend_restart_readback=true;
 await selectTask(researcher,id);await shot(researcher,'07-restart-readback');assert.equal(result.pageErrors.length,0,JSON.stringify(result.pageErrors));result.checks.no_page_runtime_errors=true;result.completed=true;await checkpoint('complete');
 }
}catch(error){result.error=String(error.stack||error);for(const app of apps){try{await shot(app,'failure-'+app.role);result['visible-'+app.role]=(await app.page.locator('body').innerText()).slice(-5000);}catch{}}await checkpoint('failed');throw error;}
finally{for(const app of apps){try{await app.browser?.close();}catch{}try{app.child.kill();}catch{}}}
