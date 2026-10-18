// Real Windows Tauri -> restricted Rust bridge -> actual loopback Python M3.
import {createRequire} from 'node:module';
import {readFile,writeFile,mkdir,unlink} from 'node:fs/promises';
import {resolve,dirname} from 'node:path';
import {fileURLToPath} from 'node:url';
import {createHash} from 'node:crypto';
import {createServer} from 'node:net';
import {spawn} from 'node:child_process';
import assert from 'node:assert/strict';
const root=resolve(dirname(fileURLToPath(import.meta.url)),'..');
const repo=dirname(root);
const require=createRequire(resolve(process.env.CODEX_NODE_MODULES,'playwright/package.json'));
const {chromium}=require('playwright');
const runtime=JSON.parse(await readFile(resolve(root,'evidence/d1_3/environment.json'),'utf8'));
const directory=runtime.directory;
const manifest=JSON.parse(await readFile(resolve(directory,'d13-manifest.json'),'utf8'));
const fixtures=JSON.parse(await readFile(resolve(directory,'faults.json'),'utf8'));
const out=resolve(root,'evidence/d1_3');await mkdir(resolve(out,'screenshots'),{recursive:true});
const exe=resolve(root,'src-tauri/target/debug/verdantrock-desktop.exe');
const result={date:'2026-10-18',exeSha256:createHash('sha256').update(await readFile(exe)).digest('hex'),checks:{},operations:[],routes:[],pageErrors:[],provider_http_requests:0};
const delay=ms=>new Promise(r=>setTimeout(r,ms));
async function checkpoint(stage){result.stage=stage;await writeFile(resolve(out,'e2e.json'),JSON.stringify(result,null,2));console.log(stage);}
let ownedRestart;
async function launch(config,label){
 const server=createServer();await new Promise(r=>server.listen(0,'127.0.0.1',r));const port=server.address().port;await new Promise(r=>server.close(r));
 const processHandle=spawn(exe,[],{cwd:root,stdio:'ignore',env:{...process.env,VERDANTROCK_D13_CONFIG:config,
  WEBVIEW2_USER_DATA_FOLDER:resolve(directory,`webview-${label}-${port}`),WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS:`--remote-debugging-port=${port}`}});
 let browser;
 for(let n=0;n<80;n++){try{browser=await chromium.connectOverCDP(`http://127.0.0.1:${port}`);break;}catch{await delay(250);}}
 assert.ok(browser,'native WebView2 must start');
 const context=browser.contexts()[0];const page=context.pages()[0]||await context.waitForEvent('page');
 await page.waitForFunction(()=>location.origin==='http://tauri.localhost'&&document.querySelector('input'));
 assert.ok(await page.evaluate(()=>!!window.__TAURI_INTERNALS__));
 const cdp=await context.newCDPSession(page);await cdp.send('Emulation.setDeviceMetricsOverride',{width:1440,height:900,deviceScaleFactor:1,mobile:false});
 page.on('pageerror',e=>result.pageErrors.push(e.message));
 const read=async(request)=>page.evaluate(async request=>{
   try{return {ok:true,value:await window.__TAURI_INTERNALS__.invoke('api_read',{request})};}
   catch(error){return {ok:false,error};}
 },request);
 const enter=async()=>{await page.locator('input').nth(0).fill('D1.3 isolated');await page.locator('input[type=password]').fill('demo-only');await page.getByRole('button',{name:'进入隔离演示',exact:true}).click();await delay(700);};
 return {browser,page,read,enter,pid:processHandle.pid,close:async()=>{processHandle.kill();await Promise.race([browser.close().catch(()=>{}),delay(3000)]);}};
}
let app;
try{
 await checkpoint('starting_native');
 app=await launch(resolve(directory,'desktop-connection.json'),'researcher');
 result.pid=app.pid;
 const call=async(request,status=200)=>{
  const response=await app.read(request);
  result.operations.push({operation:request.operation,status:response.ok?200:response.error?.status,code:response.error?.code,request_id:response.ok?response.value.request_id:response.error?.request_id});
  if(status===200){assert.ok(response.ok,JSON.stringify(response.error));assert.equal(response.value.api_version,'lead-http.v1');return response.value.data;}
  assert.equal(response.error.status,status);return response.error;
 };
 const health=await call({operation:'health'});assert.equal(health.real_network_enabled,false);assert.equal(health.mode,'development');
 const session=await call({operation:'session'});assert.equal(session.role,'researcher');
 const list=await call({operation:'leads',country_code:'SG'});assert.equal(list.items.length,7);assert.ok(list.items.every(r=>r.synthetic===false));
 const first=list.items[0];result.checks.historical_acra_candidates=list.items.length;
 for(const op of ['lead','evidence','suggestions','places']) await call({operation:op,id:first.id});
 await call({operation:'registration_history',id:first.candidate_id});await call({operation:'reviews'});await call({operation:'relationships'});
 const plans=await call({operation:'plans'});const history=await call({operation:'history'});
 assert.equal(plans.items.length,3);assert.ok(history.items.some(r=>r.status==='needs_reconciliation'));assert.ok(history.items.some(r=>r.status==='blocked'&&r.error_code==='authorization_missing'));
 assert.ok(history.items.some(r=>r.status==='completed'&&r.checkpoint.step===3));
 await call({operation:'plan',id:plans.items[0].plan_id});
 await call({operation:'run',id:history.items[0].execution_id});
 const logs=await call({operation:'logs',execution_id:history.items[0].execution_id});assert.equal(logs.total,null);
 await call({operation:'budget'},403);await call({operation:'leads',country_code:'MY'},403);await call({operation:'logs'},403);
 for(const request of [{operation:'leads',url:'https://example.com'},{operation:'session',token:'renderer-token'},{operation:'plans',method:'POST'},{operation:'write'}]) assert.equal((await app.read(request)).ok,false);
 assert.equal((await app.read({operation:'lead',id:'../worker/budget'})).ok,false);
 result.checks.native_closed_request_surface=true;
 await checkpoint('real_api_reads_verified');
 await app.enter();
 const page=app.page;
 await page.goto('http://tauri.localhost/#/leads/database');
 await page.locator('[data-connection-state=connected]').waitFor();
 await page.waitForFunction(()=>document.querySelectorAll('[data-live-page=leads] table tbody tr').length===7);
 await page.locator('table tbody tr').first().click();
 await page.waitForFunction(()=>document.querySelector('.drawer')?.innerText.includes('受限'));
 assert.ok((await page.locator('.drawer').innerText()).includes(first.fields.company_name));
 await page.screenshot({path:resolve(out,'screenshots/lead-detail.png'),scale:'css'});
 await page.getByRole('tab',{name:'来源验证',exact:true}).click();
 await page.waitForFunction(()=>document.querySelector('.drawer')?.innerText.includes('company_name'));
 await page.screenshot({path:resolve(out,'screenshots/lead-evidence.png'),scale:'css'});
 for(const tab of ['去重记录','审核记录','地图位置']){await page.getByRole('tab',{name:tab,exact:true}).click();await delay(350);}
 await page.keyboard.press('Escape');result.checks.ui_lead_detail_evidence_tabs=true;
 const baseline=JSON.parse(await readFile(resolve(root,'evidence/baseline/manifest.json'),'utf8'));
 for(const route of baseline.routes){await page.goto('http://tauri.localhost/#'+route.route);await delay(650);assert.ok(await page.locator('main').isVisible());
  assert.equal(await page.locator('.sidebar a').count(),5);await page.screenshot({path:resolve(out,'screenshots',route.filename),scale:'css',animations:'disabled'});result.routes.push(route.route);}
 await checkpoint('twenty_two_routes_verified');
 await page.goto('http://tauri.localhost/#/leads/tasks');await page.locator('[data-budget-state=denied]').waitFor();
 await page.getByText('需要人工对账',{exact:true}).first().waitFor();
 result.checks.worker_api={plans:plans.items.length,runs:history.items.map(r=>({status:r.status,checkpoint:r.checkpoint,error_code:r.error_code})),budget_researcher:'403',logs_total:'unknown'};
 await page.goto('http://tauri.localhost/#/leads/logs');
 await page.waitForFunction(()=>document.querySelectorAll('[data-live-page=history] table tbody tr').length===3);
 await page.locator('table tbody tr').first().click();await page.getByRole('tab',{name:'运行历史',exact:true}).click();
 await page.waitForFunction(()=>document.querySelector('.drawer')?.innerText.includes('后续游标'));
 const beforeRefresh=await page.locator('[data-detail-request-id]').evaluate(el=>[el.dataset.detailRequestId,el.dataset.logRequestId]);
 await page.getByRole('button',{name:'刷新当前详情',exact:true}).click();
 await page.waitForFunction(([detail,logs])=>{const el=document.querySelector('[data-detail-request-id]');return el?.dataset.detailRequestId&&el.dataset.logRequestId&&el.dataset.detailRequestId!==detail&&el.dataset.logRequestId!==logs;},beforeRefresh);
 result.checks.drawer_refreshes_run_and_logs=true;
 await page.keyboard.press('Escape');
 // Actual owned M3 server shutdown, a disconnected read, no Mock fallback, then same-port restart.
 await writeFile(resolve(directory,'stop'),'');
 for(let i=0;i<15;i++){const r=await app.read({operation:'health'});if(!r.ok&&r.error.code==='api_disconnected')break;await delay(200);}
 const disconnected=await app.read({operation:'leads'});assert.equal(disconnected.error.code,'api_disconnected');
 await page.goto('http://tauri.localhost/#/leads/database');await page.getByRole('button',{name:'重新连接',exact:true}).click();
 await page.locator('[data-api-error=api_disconnected]').first().waitFor();
 assert.equal(await page.locator('table tbody .link').count(),0);result.checks.disconnect_clears_real_rows_no_mock=true;
 await checkpoint('actual_api_disconnect_verified');
 await delay(1500);
 for(const name of ['stop','api.stop','worker.stop'])await unlink(resolve(directory,name)).catch(e=>{if(e.code!=='ENOENT')throw e;});
 ownedRestart=spawn(resolve(repo,'.venv/Scripts/python.exe'),['-B',resolve(repo,'scripts/d1_3_desktop.py'),'serve','--directory',directory],{cwd:repo,stdio:'ignore'});
 for(let i=0;i<100;i++){const r=await app.read({operation:'session'});if(r.ok)break;await delay(200);}
 await page.getByRole('button',{name:'重新连接',exact:true}).click();
 await page.waitForFunction(()=>document.querySelectorAll('[data-live-page=leads] table tbody tr').length===7);
 result.checks.real_api_reconnect=true;
 await checkpoint('actual_api_reconnect_verified');
 const sessions=JSON.parse(await readFile(resolve(directory,'dev-sessions.json'),'utf8'));
 const browserStorage=await page.evaluate(()=>JSON.stringify({...localStorage,...sessionStorage}));
 assert.ok(!Object.values(sessions.tokens).some(token=>browserStorage.includes(token)));
 assert.ok(!browserStorage.includes('demo-only'));result.checks.no_tokens_or_password_in_web_storage=true;
 await app.close();app=null;
 for(const [role,status,code] of [['missing',401,'unauthenticated'],['invalid',401,'unauthenticated'],['readonly',403,'forbidden'],['locked',503,'isolation_required'],['timeout',0,'api_timeout'],['mismatch',502,'contract_mismatch']]){
  await checkpoint('negative_'+role);
  const config=['locked','timeout','mismatch'].includes(role)?fixtures.configurations[role]:resolve(directory+'_'+role,'desktop-connection.json');
  app=await launch(config,role);const request={operation:role==='readonly'?'plans':'leads'};
  const response=await app.read(request);assert.equal(response.ok,false);assert.equal(response.error.status,status);assert.equal(response.error.code,code);
  result.checks[role]={status,code};await app.enter();await app.page.goto('http://tauri.localhost/#/'+(role==='readonly'?'leads/tasks':'leads/database'));
  await app.page.locator(`[data-api-error=${code}]`).first().waitFor();
  await app.page.screenshot({path:resolve(out,`screenshots/error-${role}.png`),scale:'css'});await app.close();app=null;
 }
 app=await launch(resolve(directory+'_admin','desktop-connection.json'),'admin');
 const budget=await app.read({operation:'budget'});assert.ok(budget.ok);result.checks.budget_admin=budget.value.data;
 assert.equal(budget.value.data.requests,1);await app.close();app=null;
 assert.equal(result.pageErrors.length,0);result.completed=true;
 await checkpoint('complete');
}catch(error){result.failure={message:String(error.message),stack:String(error.stack)};throw error;}finally{
 await writeFile(resolve(out,'e2e.json'),JSON.stringify(result,null,2));
 if(app)await app.close();
 // Stop only the exact isolated environment this verification owns; no shared processes.
 if(ownedRestart){await writeFile(resolve(directory,'stop'),'');}
}
console.log(JSON.stringify({completed:result.completed,routes:result.routes.length,checks:result.checks}));
