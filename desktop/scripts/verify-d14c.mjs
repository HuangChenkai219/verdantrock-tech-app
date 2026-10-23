// One unified real Windows EXE -> closed Rust bridge -> isolated Python/Worker acceptance.
import {createRequire} from 'node:module';
import {readFile,writeFile,mkdir} from 'node:fs/promises';
import {resolve,dirname} from 'node:path';
import {fileURLToPath} from 'node:url';
import {createHash,randomUUID} from 'node:crypto';
import {createServer} from 'node:net';
import {spawn} from 'node:child_process';
import assert from 'node:assert/strict';
const root=resolve(dirname(fileURLToPath(import.meta.url)),'..'),out=resolve(root,'evidence/d1_4c');
const require=createRequire(resolve(process.env.CODEX_NODE_MODULES,'playwright/package.json'));const {chromium}=require('playwright');
const {directory}=JSON.parse((await readFile(resolve(out,'environment.json'),'utf8')).replace(/^\uFEFF/,''));
const fixture=JSON.parse(await readFile(resolve(directory,'control-fixture.json'),'utf8'));
let runs;for(let n=0;n<80;n++){try{runs=JSON.parse(await readFile(resolve(directory,'control-runs.json'),'utf8'));break;}catch{await new Promise(r=>setTimeout(r,250));}}assert.ok(runs,'owned worker checkpoint fixtures ready');
const exe=resolve(root,'src-tauri/target/debug/verdantrock-desktop.exe');
const result={date:'2026-10-18',exeSha256:createHash('sha256').update(await readFile(exe)).digest('hex'),checks:{},records:{},routes:[],pageErrors:[],completed:false};
const resumePublication=process.argv.includes('--resume-publication');
if(resumePublication){const earlier=JSON.parse(await readFile(resolve(out,'e2e-task-controls.json'),'utf8'));assert.equal(earlier.exeSha256,result.exeSha256);assert.equal(earlier.checks.unsafe_resume_denied,true);result.checks={...earlier.checks};result.records={...earlier.records};result.resumed_task_evidence='e2e-task-controls.json';}
await mkdir(resolve(out,'screenshots'),{recursive:true});const delay=ms=>new Promise(r=>setTimeout(r,ms));
async function checkpoint(stage){result.stage=stage;await writeFile(resolve(out,'e2e.json'),JSON.stringify(result,null,2));console.log(stage);}
async function launch(role='admin'){
 const server=createServer();await new Promise(r=>server.listen(0,'127.0.0.1',r));const port=server.address().port;await new Promise(r=>server.close(r));
 const child=spawn(exe,[],{cwd:root,stdio:'ignore',env:{...process.env,VERDANTROCK_D13_CONFIG:resolve(role==='researcher'?directory:directory+'_'+role,'desktop-connection.json'),WEBVIEW2_USER_DATA_FOLDER:resolve(directory,`c-${role}-${port}`),WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS:`--remote-debugging-port=${port}`}});
 let browser;for(let i=0;i<100;i++){try{browser=await chromium.connectOverCDP(`http://127.0.0.1:${port}`);break;}catch{await delay(250);}}
 assert.ok(browser,'actual native WebView2 required');const context=browser.contexts()[0],page=context.pages()[0]||await context.waitForEvent('page');page.setDefaultTimeout(15000);
 await page.waitForFunction(()=>location.origin==='http://tauri.localhost'&&document.querySelector('input'));
 const cdp=await context.newCDPSession(page);await cdp.send('Emulation.setDeviceMetricsOverride',{width:1440,height:900,deviceScaleFactor:1,mobile:false});page.on('pageerror',e=>result.pageErrors.push(e.message));
 if(await page.locator('input[type=password]').count()){await page.locator('input').first().fill('ISOLATED C');await page.locator('input[type=password]').fill('demo-only');await page.getByRole('button',{name:'进入隔离演示',exact:true}).click();}
 const invoke=(command,request)=>page.evaluate(async({command,request})=>{try{return {ok:true,value:await window.__TAURI_INTERNALS__.invoke(command,{request})};}catch(error){return {ok:false,error};}},{command,request});
 return {page,cdp,pid:child.pid,invoke,read:r=>invoke('api_read',r),control:r=>invoke('api_control',r),config:r=>invoke('api_config',r),close:async()=>{child.kill();await Promise.race([browser.close().catch(()=>{}),delay(2000)]);}};
}
let app,reviewer;const openedApps=[];const value=async promise=>{const r=await promise;assert.ok(r.ok,JSON.stringify(r.error));return r.value.data;};
const read=r=>value(app.read(r)),control=r=>value(app.control(r));
async function go(route){await app.page.goto('http://tauri.localhost/#'+route);if(route==='/leads/sources')await app.page.getByRole('button',{name:'来源授权与审批',exact:true}).waitFor();else await app.page.locator('[data-connection-state=connected]').first().waitFor();}
async function fill(fields){for(const [key,v] of Object.entries(fields)){const el=app.page.getByLabel(key,{exact:true});const tag=await el.evaluate(e=>e.tagName);if(tag==='SELECT')await el.selectOption(v);else await el.fill(typeof v==='object'?JSON.stringify(v):String(v));}}
async function row(id){const r=app.page.locator('table tbody tr').filter({has:app.page.getByRole('cell',{name:id,exact:true})});await r.waitFor();return r;}
async function modalDone(button){await app.page.getByRole('button',{name:button,exact:true}).click();await app.page.locator('.modal').waitFor({state:'hidden'});}
async function plan(id){await go('/leads/tasks');await (await row(id)).first().click();await app.page.getByRole('button',{name:'编辑计划',exact:true}).waitFor();await delay(100);}
async function taskAction(label){await app.page.getByRole('button',{name:label,exact:true}).click();await modalDone('提交任务操作');}
async function authPage(){await go('/leads/sources');await app.page.getByRole('button',{name:'来源授权与审批',exact:true}).click();await app.page.locator('[data-live-publication=authorization]').waitFor();}
async function pubPage(){await go('/leads/config');await app.page.getByRole('button',{name:'配置发布与交接',exact:true}).click();await app.page.locator('[data-live-publication=publication]').waitFor();}
async function action(label,reason){await app.page.getByRole('button',{name:label,exact:true}).click();if(reason)await app.page.getByLabel('审批理由',{exact:true}).fill(reason);await modalDone('提交审批发布操作');}
async function transport(){try{return (await readFile(resolve(directory,'control-transport.jsonl'),'utf8')).trim().split('\n').filter(Boolean).map(JSON.parse);}catch{return [];}}
try{
 app=await launch();openedApps.push(app);result.pids=[app.pid];await go('/leads/tasks');assert.equal((await read({operation:'leads',country_code:'SG'})).items.length,7);
 if(!resumePublication){const original=(await read({operation:'plans'})).items;
 await app.page.getByRole('button',{name:'新建采集任务',exact:true}).click();await fill({'schedule.local_time':'10:30:00','schedule.timezone':'Asia/Kuala_Lumpur','schedule.every_days':2,'limits.max_records':17});await modalDone('保存计划');
 let created;for(let n=0;n<50&&!created;n++){created=(await read({operation:'plans'})).items.find(p=>!original.some(old=>old.plan_id===p.plan_id));if(!created)await delay(100);}
 assert.ok(created);assert.equal(created.enabled,false);assert.equal(created.spec.schedule.every_days,2);result.records.created_plan=created.plan_id;
 await plan(created.plan_id);await app.page.getByRole('button',{name:'编辑计划',exact:true}).click();await fill({'schedule.local_time':'11:45:00','limits.max_records':19});await modalDone('保存计划');
 created=await read({operation:'plan',id:created.plan_id});assert.equal(created.spec.schedule.local_time,'11:45:00');assert.equal(created.spec.limits.max_records,19);result.checks.plan_create_edit_reread=true;
 await taskAction('启用计划');assert.equal((await read({operation:'plan',id:created.plan_id})).enabled,true);await taskAction('暂停计划');assert.equal((await read({operation:'plan',id:created.plan_id})).enabled,false);result.checks.plan_enable_pause=true;
 await app.page.getByRole('button',{name:'手动触发',exact:true}).click();await app.page.getByRole('button',{name:'提交任务操作',exact:true}).click();await app.page.locator('.modal [data-api-error=plan_paused]').waitFor();await app.page.locator('.modal').getByRole('button',{name:'取消',exact:true}).click();result.checks.paused_trigger_denied=true;
 // Capture stale UI version, mutate once through the same closed native bridge, then reject stale UI save.
 await app.page.getByRole('button',{name:'编辑计划',exact:true}).click();let fresh=await read({operation:'plan',id:created.plan_id});
 await control({operation:'update_plan',operation_id:randomUUID(),id:fresh.plan_id,expected_revision:fresh.revision,body:{...fresh.spec,timeout_seconds:55}});
 await app.page.getByRole('button',{name:'保存计划',exact:true}).click();await app.page.locator('.modal [data-api-error=revision_conflict]').waitFor();await app.page.locator('.modal').getByRole('button',{name:'取消',exact:true}).click();result.checks.version_conflict=true;
 await app.page.getByRole('button',{name:'关闭',exact:true}).click();await app.page.getByRole('button',{name:'刷新后台状态',exact:true}).click();
 for(const [name,id,label,expected] of [['safe_resume',runs.safe_resume,'安全恢复','completed'],['cancel',runs.cancel,'取消执行','cancelled']]){
  await (await row(id)).click();await taskAction(label);let actual;for(let n=0;n<80;n++){actual=await read({operation:'run',id});if(actual.status===expected)break;await delay(100);}assert.equal(actual.status,expected);result.checks[name]=true;await app.page.getByRole('button',{name:'关闭',exact:true}).click();
 }
 const unknown=(await read({operation:'history'})).items.find(r=>r.status==='needs_reconciliation');assert.ok(unknown);await (await row(unknown.execution_id)).click();await app.page.getByRole('button',{name:'安全恢复',exact:true}).click();await app.page.getByRole('button',{name:'提交任务操作',exact:true}).click();await app.page.locator('.modal [data-api-error=unsafe_resume]').waitFor();await app.page.locator('.modal').getByRole('button',{name:'取消',exact:true}).click();result.checks.unsafe_resume_denied=true;
 await checkpoint('task_controls_native');}
 await authPage();await app.page.getByRole('button',{name:'申请来源授权',exact:true}).click();await fill({'scope.country_code':'SG','scope.region':fixture.scope.region,'scope.industries':fixture.scope.industries,license_reference:'ISOLATED C3 fixture source review; not a production grant'});await modalDone('提交申请');
 let auth=(await control({operation:'authorizations'})).items[0];result.records.authorization=auth.id;assert.equal(auth.value.status,'pending');await (await row(auth.id)).click();
 await app.page.getByRole('button',{name:'批准',exact:true}).click();await app.page.getByLabel('审批理由').fill('Self approval must be denied by backend');await app.page.getByRole('button',{name:'提交审批发布操作',exact:true}).click();await app.page.locator('.modal [data-api-error=self_approval_denied]').waitFor();result.checks.self_approval_denied=true;
 await app.page.locator('.modal').getByRole('button',{name:'取消',exact:true}).click();
 reviewer=await launch('admin2');openedApps.push(reviewer);result.pids.push(reviewer.pid);const author=app;app=reviewer;await authPage();await (await row(auth.id)).click();await action('批准','Second isolated administrator source and budget review');auth=await control({operation:'authorization',id:auth.id});assert.equal(auth.value.status,'approved_non_executable');assert.equal(auth.value.executable,false);result.checks.authorization_two_person=true;
 app=author;await pubPage();await app.page.getByRole('button',{name:'新建发布草稿',exact:true}).click();for(const id of fixture.configuration_ids)await app.page.getByLabel('configuration:'+id,{exact:true}).check();await fill({authorization_request_id:auth.id,'selection.shard':'C','selection.dataset_id':fixture.selection.dataset_id,'selection.code':'23951'});await modalDone('提交草稿');
 let publication=(await control({operation:'publications'})).items[0];result.records.publication=publication.id;await (await row(publication.id)).click();await action('发布前校验');publication=await control({operation:'publication',id:publication.id});assert.equal(publication.value.status,'validated');
 app=reviewer;await pubPage();await (await row(publication.id)).click();await action('批准','Independent isolated publication snapshot and scope review');await action('发布暂停计划');publication=await control({operation:'publication',id:publication.id});assert.equal(publication.value.status,'published');let workerPlan=await read({operation:'plan',id:publication.value.worker_plan_id});assert.equal(workerPlan.enabled,false);result.checks.publication_validated_approved_published_paused=true;
 await action('隔离授权交接');publication=await control({operation:'publication',id:publication.id});assert.equal(publication.execution_gate.state,'bound');assert.equal(publication.execution_gate.real_network_enabled,false);assert.equal(publication.value.handoff.synthetic,true);workerPlan=await read({operation:'plan',id:workerPlan.plan_id});assert.equal(workerPlan.enabled,true);result.records.published_plan=workerPlan.plan_id;result.checks.offline_handoff=true;
 await app.page.screenshot({path:resolve(out,'screenshots/publication-handoff.png'),scale:'css'});
 await plan(workerPlan.plan_id);await taskAction('手动触发');let execution;for(let n=0;n<200;n++){execution=(await read({operation:'history'})).items.find(r=>r.plan_id===workerPlan.plan_id&&r.status==='completed');if(execution)break;await delay(100);}assert.ok(execution,JSON.stringify((await read({operation:'history'})).items));assert.equal(execution.receipt.synthetic,true);assert.equal(execution.receipt.actual_requests,5);result.records.execution=execution.execution_id;result.checks.offline_worker_protocol_completed=true;
 await authPage();await (await row(auth.id)).click();await action('撤销','Isolated authorization revoked after successful offline protocol');auth=await control({operation:'authorization',id:auth.id});assert.equal(auth.value.status,'revoked');publication=await control({operation:'publication',id:publication.id});assert.equal(publication.execution_gate.state,'revoked');result.checks.revocation_authority_and_audit=true;
 await checkpoint('publication_authorization_native');
 // Delay after commit: UI flow queries original receipt; no second write.
 await go('/leads/tasks');const before=(await transport()).length;await writeFile(resolve(directory,'d14c-faults.json'),JSON.stringify({next_success:'delay_after_commit'}));await app.page.getByRole('button',{name:'新建采集任务',exact:true}).click();await fill({'schedule.local_time':'13:00:00'});await modalDone('保存计划');assert.equal((await transport()).length,before+1);result.checks.timeout_receipt_no_resend=true;
 // Simultaneous IPC deliveries share the native delivery guard.
 const paused=await read({operation:'plan',id:result.records.created_plan}),key=randomUUID(),cmd={operation:'plan_action',operation_id:key,id:paused.plan_id,expected_revision:paused.revision,action:'pause'};
 const pair=await Promise.all([app.control(cmd),app.control(cmd)]);assert.equal(pair.filter(r=>r.ok).length,1);assert.equal(pair.find(r=>!r.ok).error.code,'control_result_query_required');assert.equal((await transport()).filter(r=>r.operation_id===key).length,1);result.checks.duplicate_native_once=true;
 for(const extra of [{url:'https://evil.invalid'},{actor:'admin'},{method:'DELETE'}])assert.equal((await app.control({...cmd,operation_id:randomUUID(),...extra})).ok,false);result.checks.closed_native_commands=true;
 // Review and Review export regressions on historical candidates, unaffected by the new synthetic provider record.
 await go('/leads/database');const leads=(await read({operation:'leads',country_code:'SG'})).items;const historical=leads.filter(r=>r.source_record_id!=='202699999A');assert.equal(historical.length,7);
 const chosen=historical[0];await app.page.locator('table tbody tr').filter({hasText:chosen.fields.company_name}).first().click();await app.page.locator('[data-review-action=reject]:not(:disabled)').waitFor();
 for(const actionName of ['reject','defer']){await app.page.locator(`[data-review-action=${actionName}]`).click();await app.page.getByLabel('操作理由',{exact:true}).fill('D14C regression '+actionName+' isolated historical candidate');await modalDone('提交后台复核');await app.page.locator('[data-review-receipt]').waitFor();}
 result.checks.reject_defer_native_regression=true;await app.page.getByRole('button',{name:'关闭',exact:true}).click();await app.page.locator('[data-export-open]').click();await app.page.locator('[data-export-create]:not(:disabled)').click();await app.page.locator('[data-export-job]').waitFor();result.checks.review_export_regression=true;
 await app.page.screenshot({path:resolve(out,'screenshots/review-export.png'),scale:'css'});
 for(const route of ['/workbench','/leads/overview','/leads/tasks','/leads/database','/leads/config','/leads/sources','/leads/logs','/customers/overview','/customers/database','/customers/follow','/customers/opps','/customers/analysis','/material/overview','/material/products','/material/experiments','/material/files','/material/plan','/material/results','/settings/account','/settings/notifications','/settings/module/leads','/settings/appearance']){await app.page.goto('http://tauri.localhost/#'+route);await delay(180);assert.ok((await app.page.locator('body').innerText()).length>50);result.routes.push(route);}
 await go('/leads/tasks');await app.cdp.send('Emulation.setDeviceMetricsOverride',{width:1280,height:800,deviceScaleFactor:1,mobile:false});await app.page.screenshot({path:resolve(out,'screenshots/tasks-1280.png'),scale:'css'});result.checks.layout_1280=true;
 const restricted=await launch('readonly');const denied=await restricted.control({operation:'create_plan',operation_id:randomUUID(),body:paused.spec});assert.equal(denied.error.status,403);result.checks.readonly_403=true;await restricted.close();
 const missing=await launch('missing');const unauth=await missing.control({operation:'publications'});assert.equal(unauth.error.status,401);result.checks.missing_identity_401=true;await missing.close();
 assert.deepEqual(result.pageErrors,[]);result.completed=true;await checkpoint('complete');
}catch(e){result.failure=String(e.stack||e);await checkpoint('failed');if(app)await app.page.screenshot({path:resolve(out,'screenshots/failure.png'),scale:'css'}).catch(()=>{});throw e;}
finally{for(const opened of openedApps)await opened.close();}
