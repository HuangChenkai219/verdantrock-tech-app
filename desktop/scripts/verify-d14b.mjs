// Actual native EXE -> closed Rust IPC -> isolated managed M3. Never a browser mock.
import {createRequire} from 'node:module';
import {readFile,writeFile,mkdir} from 'node:fs/promises';
import {resolve,dirname} from 'node:path';
import {fileURLToPath} from 'node:url';
import {createHash,randomUUID} from 'node:crypto';
import {createServer} from 'node:net';
import {spawn} from 'node:child_process';
import assert from 'node:assert/strict';
const root=resolve(dirname(fileURLToPath(import.meta.url)),'..'),out=resolve(root,'evidence/d1_4b');
const require=createRequire(resolve(process.env.CODEX_NODE_MODULES,'playwright/package.json'));
const {chromium}=require('playwright');
const directory=JSON.parse((await readFile(resolve(out,'environment.json'),'utf8')).replace(/^\uFEFF/,'')).directory;
const deliveryOnly=process.argv.includes('--delivery-only');const resultName=deliveryOnly?'e2e-delivery.json':'e2e.json';
const exe=resolve(root,'src-tauri/target/debug/verdantrock-desktop.exe');
await mkdir(resolve(out,'screenshots'),{recursive:true});
const result={date:'2026-10-18',exeSha256:createHash('sha256').update(await readFile(exe)).digest('hex'),checks:{},routes:[],pageErrors:[],completed:false};
const delay=ms=>new Promise(r=>setTimeout(r,ms));
async function checkpoint(stage){result.stage=stage;await writeFile(resolve(out,resultName),JSON.stringify(result,null,2));console.log(stage);}
async function launch(role='researcher'){
 const server=createServer();await new Promise(r=>server.listen(0,'127.0.0.1',r));const port=server.address().port;await new Promise(r=>server.close(r));
 const config=resolve(role==='researcher'?directory:directory+'_'+role,'desktop-connection.json');
 const child=spawn(exe,[],{cwd:root,stdio:'ignore',env:{...process.env,VERDANTROCK_D13_CONFIG:config,WEBVIEW2_USER_DATA_FOLDER:resolve(directory,`d14b-${role}-${port}`),WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS:`--remote-debugging-port=${port}`}});
 let browser;for(let n=0;n<100;n++){try{browser=await chromium.connectOverCDP(`http://127.0.0.1:${port}`);break;}catch{await delay(250);}}
 assert.ok(browser,'native WebView2 required');const context=browser.contexts()[0],page=context.pages()[0]||await context.waitForEvent('page');
 page.setDefaultTimeout(20000);await page.waitForFunction(()=>location.origin==='http://tauri.localhost'&&document.querySelector('input'));
 const cdp=await context.newCDPSession(page);await cdp.send('Emulation.setDeviceMetricsOverride',{width:1440,height:900,deviceScaleFactor:1,mobile:false});
 page.on('pageerror',e=>result.pageErrors.push(e.message));
 const invoke=(command,request)=>page.evaluate(async({command,request})=>{try{return {ok:true,value:await window.__TAURI_INTERNALS__.invoke(command,{request})};}catch(error){return {ok:false,error};}},{command,request});
 return {page,invoke,read:r=>invoke('api_read',r),export:r=>invoke('api_export',r),pid:child.pid,enter:async()=>{if(await page.locator('input[type=password]').count()){await page.locator('input').first().fill('ISOLATED D1.4-B');await page.locator('input[type=password]').fill('demo-only');await page.getByRole('button',{name:'进入隔离演示',exact:true}).click();}await delay(400);},close:async()=>{child.kill();await Promise.race([browser.close().catch(()=>{}),delay(2500)]);}};
}
let app;
async function read(r){const x=await app.read(r);assert.ok(x.ok,JSON.stringify(x.error));return x.value.data;}
async function openExports(){await app.page.goto('http://tauri.localhost/#/leads/database');await app.page.locator('[data-connection-state=connected]').waitFor();await app.page.locator('[data-export-open]').click();await app.page.getByText('服务端可申请列',{exact:false}).waitFor();}
async function uiCreate(){const previous=await app.page.locator('[data-export-job]').count()?await app.page.locator('[data-export-job]').getAttribute('data-export-job'):null;await app.page.locator('[data-export-create]').click();await app.page.waitForFunction(previous=>{const id=document.querySelector('[data-export-job]')?.getAttribute('data-export-job');return id&&id!==previous;},previous);return app.page.locator('[data-export-job]').getAttribute('data-export-job');}
async function transport(){try{return (await readFile(resolve(directory,'export-transport.jsonl'),'utf8')).trim().split('\n').filter(Boolean).map(JSON.parse);}catch{return [];}}
try{
 if(deliveryOnly){
  app=await launch();await app.enter();await openExports();
  const list=await read({operation:'leads',country_code:'SG'});const key=randomUUID();
  const command={operation:'create',operation_id:key,mode:'review',query:{country_code:'SG',provider:'sg_acra',limit:100},expires_in_seconds:900};
  const concurrent=await Promise.all([app.export(command),app.export(command)]);
  assert.equal(concurrent.filter(r=>r.ok).length,1);assert.equal(concurrent.find(r=>!r.ok).error.code,'export_result_query_required');assert.equal((await transport()).filter(r=>r.operation_id===key).length,1);result.checks.concurrent_native_once=true;
  const before=(await transport()).length;await writeFile(resolve(directory,'d14b-faults.json'),JSON.stringify({next_success:'delay_after_commit'}));
  await app.page.locator('[data-export-create]').click();
  for(let n=0;n<40;n++){if((await transport()).length>before)break;await delay(100);}
  assert.equal((await transport()).length,before+1);const operation=(await transport()).at(-1).operation_id;
  await app.page.reload();await app.enter();await openExports();await app.page.locator('[data-export-pending]').waitFor();
  await app.page.getByRole('button',{name:'查询导出操作结果',exact:true}).click();
  const receipt=await read({operation:'export_operation',operation_id:operation});assert.equal(receipt.state,'persisted');
  await app.page.locator(`[data-export-job="${receipt.receipt.id}"]`).waitFor();assert.equal((await transport()).length,before+1);result.checks.renderer_interruption_without_repost=true;
  await app.page.screenshot({path:resolve(out,'screenshots/export-interruption.png'),scale:'css'});
  await app.page.getByLabel('导出名称筛选',{exact:true}).fill(list.items[0].fields.company_name);let id=await uiCreate();assert.equal((await read({operation:'export_detail',id})).value.receipt.exported_records,1);result.checks.real_name_filter=true;
  await app.page.getByLabel('导出地区筛选',{exact:true}).fill('D14B_NO_MATCH_REGION');id=await uiCreate();assert.equal((await read({operation:'export_detail',id})).value.receipt.exported_records,0);result.checks.real_region_filter_empty_not_mock=true;
  await app.page.getByLabel('导出地区筛选',{exact:true}).fill('');await app.page.getByLabel('导出名称筛选',{exact:true}).fill('');await app.page.getByLabel('导出复核状态',{exact:true}).fill(list.items[0].review_status);id=await uiCreate();assert.equal((await read({operation:'export_detail',id})).value.receipt.exported_records,list.items.filter(r=>r.review_status===list.items[0].review_status).length);result.checks.real_review_status_filter=true;
  await app.page.getByRole('button',{name:'取消',exact:true}).click();await writeFile(resolve(directory,'stop'),'');
  let disconnected;for(let n=0;n<30;n++){disconnected=await app.read({operation:'exports'});if(!disconnected.ok)break;await delay(300);}
  assert.equal(disconnected.error.code,'api_disconnected');await app.page.getByRole('button',{name:'重新连接',exact:true}).click();await app.page.locator('[data-api-error=api_disconnected]').first().waitFor();assert.equal(await app.page.locator('table tbody .link').count(),0);result.checks.disconnect_no_mock=true;
  await app.page.screenshot({path:resolve(out,'screenshots/export-disconnect.png'),scale:'css'});assert.equal(result.pageErrors.length,0);result.completed=true;await checkpoint('complete');
 }else{
 await checkpoint('starting_native');app=await launch();result.pid=app.pid;
 const rows=await read({operation:'leads',country_code:'SG'});assert.equal(rows.items.length,7);result.checks.historical_candidates=7;
 for(const operation of ['lead','evidence','suggestions','places'])await read({operation,id:rows.items[0].id});
 const plans=await read({operation:'plans'}),runs=await read({operation:'history'});assert.equal(plans.items.length,3);assert.equal(runs.items.length,3);
 await read({operation:'plan',id:plans.items[0].plan_id});await read({operation:'run',id:runs.items[0].execution_id});await read({operation:'logs',execution_id:runs.items[0].execution_id});result.checks.d13_read_regression=true;
 await app.enter();await openExports();
 const id=await uiCreate();const job=await read({operation:'export_detail',id});assert.equal(job.value.status,'completed',JSON.stringify(job.value));assert.equal(job.value.receipt.exported_records,7);
 result.checks.review_export={id,records:7,owner:job.owner,sha256:job.value.sha256};
 assert.equal(job.owner,(await read({operation:'session'})).employee_id);
 await app.page.screenshot({path:resolve(out,'screenshots/review-ready.png'),scale:'css'});
 result.save_path=resolve(process.env.D14B_SAVE_DIRECTORY||directory,process.env.D14B_SAVE_DIRECTORY?`lead-export-${id}.csv`:'review-隔离.csv');await writeFile(resolve(out,'save-request.json'),JSON.stringify({path:result.save_path}));
 await app.page.locator('[data-export-save]').click();await checkpoint('awaiting_native_save_dialog');
 await app.page.locator('[data-export-saved=saved]').waitFor({timeout:240000});
 const bytes=await readFile(result.save_path);assert.ok(bytes.subarray(0,3).equals(Buffer.from([239,187,191])));
 assert.equal(createHash('sha256').update(bytes).digest('hex'),job.value.sha256);
 const text=bytes.toString('utf8');for(const field of ['phone','email','registration','geometry','website','address'])assert.ok(!text.split('\r\n')[0].split(',').includes(field));
 for(const row of rows.items)assert.ok(text.includes(row.fields.company_name));
 result.checks.native_saved={sha256:job.value.sha256,bytes:bytes.length,bom:true,restricted_fields_absent:true};
 await app.page.screenshot({path:resolve(out,'screenshots/native-saved.png'),scale:'css'});
 // Cancel must not generate another download audit or local file.
 const beforeAudit=(await read({operation:'export_audit',id})).items.filter(r=>r.action==='export_download').length;
 await app.page.locator('[data-export-save]').click();await checkpoint('awaiting_native_cancel_dialog');
 await app.page.locator('[data-export-saved=cancelled]').waitFor({timeout:240000});
 assert.equal((await read({operation:'export_audit',id})).items.filter(r=>r.action==='export_download').length,beforeAudit);result.checks.cancel_has_no_download=true;
 await app.page.getByRole('button',{name:'取消',exact:true}).click();
 const key=randomUUID(),request={operation:'create',operation_id:key,mode:'review',query:{country_code:'SG',provider:'sg_acra',limit:100},expires_in_seconds:900};
 assert.ok((await app.export(request)).ok);const repeat=await app.export(request);assert.equal(repeat.error.code,'export_result_query_required');assert.equal((await transport()).filter(r=>r.operation_id===key).length,1);result.checks.native_duplicate_sends_once=true;
 const lookup=await read({operation:'export_operation',operation_id:key});assert.equal(lookup.state,'persisted');
 for(const extra of [{url:'https://evil'},{path:'C:/secret.csv'},{actor:'admin'},{method:'PUT'}])assert.equal((await app.export({...request,operation_id:randomUUID(),...extra})).ok,false);
 result.checks.closed_export_surface=true;
 await writeFile(resolve(directory,'d14b-faults.json'),JSON.stringify({next_success:'delay_after_commit'}));
 const posts=(await transport()).length;await openExports();await uiCreate();await app.page.waitForFunction(()=>document.querySelector('[data-export-state]')?.getAttribute('data-export-state')==='completed');
 assert.equal((await transport()).length,posts+1);result.checks.timeout_reconciled_without_repost=true;
 await app.page.getByRole('button',{name:'取消',exact:true}).click();
 // New isolated decisions use native UI. Undo each to preserve the original copy state.
 const first=rows.items[0];await app.page.locator('table tbody tr').first().click();await app.page.locator('[data-review-action=reject]').waitFor();
 for(const action of ['reject','defer']){
  await app.page.locator(`[data-review-action=${action}]`).click();await app.page.getByLabel('操作理由',{exact:true}).fill('ISOLATED D1.4-B native '+action+' regression');await app.page.getByRole('button',{name:'提交后台复核',exact:true}).click();await app.page.locator('[data-review-receipt]').waitFor();
  let history=await read({operation:'registration_history',id:first.candidate_id});assert.equal(history.items.at(-1).action,'review_industry');assert.ok(history.items.at(-1).reason.includes(action));
  result.checks['native_'+action]={action_id:history.items.at(-1).action_id,actor:history.items.at(-1).actor};
  await app.page.screenshot({path:resolve(out,`screenshots/review-${action}.png`),scale:'css'});
  await app.page.waitForFunction(()=>!document.querySelector('[data-review-action=undo]')?.disabled);await app.page.locator('[data-review-action=undo]').click();await app.page.getByLabel('操作理由',{exact:true}).fill('ISOLATED undo '+action+' regression');await app.page.getByRole('button',{name:'提交后台复核',exact:true}).click();await delay(400);
  history=await read({operation:'registration_history',id:first.candidate_id});assert.ok(history.items.at(-1).reverses_action_id);
 }
 await app.page.keyboard.press('Escape');
 const baseline=JSON.parse(await readFile(resolve(root,'evidence/baseline/manifest.json'),'utf8'));
 for(const entry of baseline.routes){await app.page.goto('http://tauri.localhost/#'+entry.route);await delay(250);assert.equal(await app.page.locator('.sidebar a').count(),5);assert.ok(await app.page.locator('main').isVisible());result.routes.push(entry.route);}
 await app.close();app=null;
 for(const [role,status] of [['readonly',403],['missing',401]]){
  app=await launch(role);const denied=await app.export({...request,operation_id:randomUUID()});assert.equal(denied.error.status,status);result.checks[role]={status,code:denied.error.code};
  if(role==='readonly'){await app.enter();await openExports();assert.ok(await app.page.locator('[data-export-create]').isDisabled());await app.page.locator('[data-export-role-denied]').waitFor();}
  await app.close();app=null;
 }
 app=await launch('sales');await app.enter();await openExports();const salesId=await uiCreate();const sales=await read({operation:'export_detail',id:salesId});assert.equal(sales.value.status,'failed');assert.equal(sales.value.error_code,'sales_not_eligible');assert.ok(await app.page.locator('[data-export-save]').isDisabled());
 result.checks.sales_blocked={status:sales.value.status,code:sales.value.error_code};await app.page.screenshot({path:resolve(out,'screenshots/sales-blocked.png'),scale:'css'});
 assert.equal(result.pageErrors.length,0);result.completed=true;await checkpoint('complete');
 }
}catch(e){result.error=String(e.stack||e);await checkpoint('failed');throw e;}finally{if(app)await app.close();}
