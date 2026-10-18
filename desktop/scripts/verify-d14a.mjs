// Test tooling only. Actual Windows EXE/IPC -> actual isolated M3 -> existing M1.
import {createRequire} from 'node:module';
import {readFile,writeFile,mkdir} from 'node:fs/promises';
import {resolve,dirname} from 'node:path';
import {fileURLToPath} from 'node:url';
import {createHash,randomUUID} from 'node:crypto';
import {createServer} from 'node:net';
import {spawn,spawnSync} from 'node:child_process';
import assert from 'node:assert/strict';
const root=resolve(dirname(fileURLToPath(import.meta.url)),'..'),repo=dirname(root);
const require=createRequire(resolve(process.env.CODEX_NODE_MODULES,'playwright/package.json'));
const {chromium}=require('playwright');
const errorsOnly=process.argv.includes('--errors-only');
const resultName=errorsOnly?'e2e-errors.json':'e2e.json';
const out=resolve(root,'evidence/d1_4a');await mkdir(resolve(out,'screenshots'),{recursive:true});
const directory=JSON.parse((await readFile(resolve(out,'environment.json'),'utf8')).replace(/^\uFEFF/,'' )).directory;
const exe=resolve(root,'src-tauri/target/debug/verdantrock-desktop.exe');
const result={date:'2026-10-18',exeSha256:createHash('sha256').update(await readFile(exe)).digest('hex'),checks:{},operations:[],routes:[],pageErrors:[]};
const delay=ms=>new Promise(r=>setTimeout(r,ms));
async function checkpoint(stage){result.stage=stage;await writeFile(resolve(out,resultName),JSON.stringify(result,null,2));console.log(stage);}
async function launch(config,label){
 const server=createServer();await new Promise(r=>server.listen(0,'127.0.0.1',r));const port=server.address().port;await new Promise(r=>server.close(r));
 const processHandle=spawn(exe,[],{cwd:root,stdio:'ignore',env:{...process.env,VERDANTROCK_D13_CONFIG:config,WEBVIEW2_USER_DATA_FOLDER:resolve(directory,`d14a-${label}-${port}`),WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS:`--remote-debugging-port=${port}`}});
 let browser;for(let n=0;n<100;n++){try{browser=await chromium.connectOverCDP(`http://127.0.0.1:${port}`);break;}catch{await delay(250);}}
 assert.ok(browser,'actual WebView2 required');const context=browser.contexts()[0],page=context.pages()[0]||await context.waitForEvent('page');
 page.setDefaultTimeout(20000);page.setDefaultNavigationTimeout(20000);
 await page.waitForFunction(()=>location.origin==='http://tauri.localhost'&&document.querySelector('input'));
 const cdp=await context.newCDPSession(page);await cdp.send('Emulation.setDeviceMetricsOverride',{width:1440,height:900,deviceScaleFactor:1,mobile:false});
 page.on('pageerror',error=>result.pageErrors.push(error.message));
 const invoke=async(command,request)=>page.evaluate(async({command,request})=>{try{return {ok:true,value:await window.__TAURI_INTERNALS__.invoke(command,{request})};}catch(error){return {ok:false,error};}},{command,request});
 const enter=async()=>{if(await page.locator('input[type=password]').count()){await page.locator('input').nth(0).fill('D1.4-A isolated');await page.locator('input[type=password]').fill('demo-only');await page.getByRole('button',{name:'进入隔离演示',exact:true}).click();}await delay(400);};
 return {page,pid:processHandle.pid,invoke,read:request=>invoke('api_read',request),write:request=>invoke('api_review',request),enter,close:async()=>{processHandle.kill();await Promise.race([browser.close().catch(()=>{}),delay(3000)]);}};
}
let app;
async function read(request){const r=await app.read(request);assert.ok(r.ok,JSON.stringify(r.error));return r.value.data;}
async function write(request,status=200){const r=await app.write(request);result.operations.push({operation_id:request.operation_id,status:r.ok?200:r.error.status,code:r.error?.code,request_id:r.ok?r.value.request_id:r.error.request_id});if(status===200){assert.ok(r.ok,JSON.stringify(r.error));return r.value.data;}assert.equal(r.error.status,status,JSON.stringify(r));return r.error;}
async function openFirst(){
 const page=app.page;await page.goto('http://tauri.localhost/#/leads/database');await page.locator('[data-connection-state=connected]').waitFor();
 await page.waitForFunction(()=>document.querySelectorAll('[data-live-page=leads] > .table-wrap tbody .link').length===7||document.querySelectorAll('[data-live-page=leads] table tbody .link').length===7);
 await page.locator('table tbody tr').first().click();await page.locator('[data-review-action=confirm]').waitFor();
 await page.waitForFunction(()=>document.querySelector('[data-review-revision]')?.textContent!=='未知');
}
async function uiReview(action,reason){
 const page=app.page;await page.locator(`[data-review-action=${action}]`).click();
 await page.getByLabel('操作理由',{exact:true}).fill(reason);
 if(action==='confirm'){
  await page.getByLabel('独立证据网址',{exact:true}).fill('https://d14a-review.invalid/independent-evidence');
  await page.getByLabel('证据使用权',{exact:true}).selectOption('permitted');
  await page.getByLabel('许可依据',{exact:true}).fill('Isolated synthetic evidence exercise; no formal business confirmation.');
 }
 await page.getByRole('button',{name:'提交后台复核',exact:true}).click();
 await page.locator('.modal').waitFor({state:'hidden'});
 await page.locator('[data-review-receipt]').waitFor();
 return page.locator('[data-review-receipt]').getAttribute('data-review-receipt');
}
async function transportRows(){return (await readFile(resolve(directory,'review-transport.jsonl'),'utf8')).trim().split('\n').filter(Boolean).map(JSON.parse);}
async function backendPost(request){
 const config=JSON.parse(await readFile(resolve(directory,'desktop-connection.json'),'utf8'));
 const {operation,candidate_id,operation_id,expected_revision,...body}=request;
 const response=await fetch(`http://127.0.0.1:${config.port}/v1/reviews/registrations/${candidate_id}`,{method:'POST',redirect:'error',headers:{Authorization:`Bearer ${config.token}`,'Content-Type':'application/json','Idempotency-Key':operation_id,'If-Match':`"${expected_revision}"`},body:JSON.stringify(body)});
 return {status:response.status,value:await response.json()};
}
try{
 await checkpoint('starting_native');app=await launch(resolve(directory,'desktop-connection.json'),'researcher');result.pid=app.pid;
 if(errorsOnly){
  await app.enter();await openFirst();const page=app.page;
  const first=(await read({operation:'leads',country_code:'SG'})).items[0];
  const cap=await read({operation:'review_capabilities',id:first.candidate_id});
  const before=(await read({operation:'registration_history',id:first.candidate_id})).items.length;
  await page.locator('[data-review-action=confirm]').click();
  await page.getByLabel('操作理由',{exact:true}).fill('ISOLATED evidence permission refusal exercise');
  await page.getByLabel('独立证据网址',{exact:true}).fill('https://d14a-review.invalid/independent-evidence');
  await page.getByLabel('许可依据',{exact:true}).fill('ISOLATED unknown rights; expected refusal without persistence');
  await page.getByRole('button',{name:'提交后台复核',exact:true}).click();
  await page.locator('[data-api-error=independent_evidence_required]').waitFor();
  assert.equal((await read({operation:'registration_history',id:first.candidate_id})).items.length,before);
  await page.screenshot({path:resolve(out,'screenshots/ui-422.png'),scale:'css'});
  result.checks.ui_422_without_success=true;
  await page.waitForFunction(()=>document.querySelector('[data-review-revision]')?.textContent!=='未知');
  const outside={operation:'registration_review',candidate_id:first.candidate_id,operation_id:randomUUID(),expected_revision:cap.revision,action:'defer',dimension:'industry',reason:'ISOLATED second reviewer version-conflict fixture',evidence_url:null,rights_status:'unknown',rights_basis:''};
  assert.equal((await backendPost(outside)).status,200);
  await page.locator('[data-review-action=defer]').click();
  await page.getByLabel('操作理由',{exact:true}).fill('ISOLATED stale UI revision must be refused');
  await page.getByRole('button',{name:'提交后台复核',exact:true}).click();
  await page.locator('[data-api-error=revision_conflict]').waitFor();
  assert.equal((await read({operation:'registration_history',id:first.candidate_id})).items.length,before+1);
  assert.equal(await page.locator('[data-review-receipt]').count(),0);
  await page.screenshot({path:resolve(out,'screenshots/ui-409.png'),scale:'css'});
  result.checks.ui_409_refresh_without_repost=true;
  result.completed=true;await checkpoint('complete');
 }else{
 const health=await read({operation:'health'});assert.equal(health.mode,'development');assert.equal(health.real_network_enabled,false);
 const list=await read({operation:'leads',country_code:'SG'});assert.equal(list.items.length,7);const first=list.items[0];result.checks.historical_candidates=7;
 for(const operation of ['lead','evidence','suggestions','places'])await read({operation,id:first.id});
 await read({operation:'reviews'});await read({operation:'relationships'});
 const plans=await read({operation:'plans'}),runs=await read({operation:'history'});assert.equal(plans.items.length,3);assert.equal(runs.items.length,3);
 await read({operation:'plan',id:plans.items[0].plan_id});await read({operation:'run',id:runs.items[0].execution_id});await read({operation:'logs',execution_id:runs.items[0].execution_id});
 const budget=await app.read({operation:'budget'});assert.equal(budget.error.status,403);result.checks.d13_read_regression=true;
 const initialCap=await read({operation:'review_capabilities',id:first.candidate_id});
 const initialHistory=await read({operation:'registration_history',id:first.candidate_id});assert.equal(initialHistory.items.length,0,'use a fresh isolated acceptance environment');
 await app.enter();await openFirst();const page=app.page;
 await page.getByRole('tab',{name:'来源验证',exact:true}).click();await page.getByText('Singapore Open Data Licence 1.0',{exact:true}).first().waitFor();
 await page.screenshot({path:resolve(out,'screenshots/evidence.png'),scale:'css'});await page.getByRole('tab',{name:'基本资料',exact:true}).click();
 const confirmReason='ISOLATED D1.4-A confirmation rehearsal; not a formal enterprise decision';
 const confirmed=await uiReview('confirm',confirmReason);result.confirm_action=confirmed;
 await page.waitForFunction(()=>document.querySelector('.drawer')?.innerText.includes('review_industry'));
 await page.screenshot({path:resolve(out,'screenshots/confirmed.png'),scale:'css'});
 const firstPost=(await transportRows()).at(-1);
 const original={operation:'registration_review',candidate_id:first.candidate_id,operation_id:firstPost.operation_id,expected_revision:initialCap.revision,action:'confirm',dimension:'industry',reason:confirmReason,evidence_url:'https://d14a-review.invalid/independent-evidence',rights_status:'permitted',rights_basis:'Isolated synthetic evidence exercise; no formal business confirmation.'};
 const repeatNative=await write(original,0);assert.equal(repeatNative.code,'review_result_query_required');
 assert.equal((await read({operation:'review_operation',id:first.candidate_id,operation_id:original.operation_id})).receipt.action_id,confirmed);
 const replay=await backendPost(original);assert.equal(replay.status,200);assert.equal(replay.value.data.replayed,true);assert.equal(replay.value.data.action_id,confirmed);
 assert.equal((await backendPost({...original,reason:'Changed duplicate command'})).status,409);
 await write({...original,operation_id:randomUUID()},409);
 const latest=await read({operation:'lead',id:first.id});assert.equal(latest.confirmations.industry,'confirmed');
 await checkpoint('real_confirmation_duplicate_and_conflict_verified');
 const undoReason='ISOLATED D1.4-A undo rehearsal; preserve original evidence chain';
 const undone=await uiReview('undo',undoReason);assert.notEqual(undone,confirmed);
 const history=await read({operation:'registration_history',id:first.candidate_id});assert.equal(history.items.length,2);assert.equal(history.items[1].reverses_action_id,confirmed);assert.equal(history.items[1].actor,(await read({operation:'session'})).employee_id);
 assert.equal((await read({operation:'lead',id:first.id})).confirmations.industry,'unknown');
 await page.screenshot({path:resolve(out,'screenshots/undone-audit.png'),scale:'css'});
 await page.locator('.drawer table tbody tr').first().click();
 await page.locator('.modal').getByText(confirmReason,{exact:true}).waitFor();
 await page.locator('.modal').getByRole('button',{name:'取消',exact:true}).click();
 result.checks.full_audit_record_visible=true;
 await page.keyboard.press('Escape');await page.locator('table tbody tr').nth(1).click();await page.locator('[data-review-panel]').waitFor();
 assert.equal(await page.locator('[data-review-receipt]').count(),0);result.checks.cross_candidate_receipt_isolation=true;
 await page.keyboard.press('Escape');await openFirst();
 const current=await read({operation:'review_capabilities',id:first.candidate_id});assert.equal(current.undo_dimension,null);
 const invalid={...original,operation_id:randomUUID(),expected_revision:current.revision,evidence_url:null};
 const denied=await write(invalid,422);assert.equal(denied.code,'independent_evidence_required');
 assert.equal((await read({operation:'registration_history',id:first.candidate_id})).items.length,2);
 result.checks.confirm_undo_audit={confirmed,undone,actor:history.items[1].actor,history_count:2};
 // Production confirmation changes in the disposable copy are deliberately synthetic.
 const postsBefore=(await transportRows()).length;
 await writeFile(resolve(directory,'d14a-faults.json'),JSON.stringify({next_success:'delay_after_commit'}));
 await page.getByLabel('复核维度',{exact:true}).selectOption('production');
 const savedAfterTimeout=await uiReview('defer','ISOLATED timeout after committed write; never resend');
 assert.equal((await transportRows()).length,postsBefore+1);result.checks.timeout_reconciled_without_repost=true;
 await checkpoint('committed_write_timeout_reconciled');
 // Destroy the renderer after commit but before its delayed response; recover only via GET receipt.
 await writeFile(resolve(directory,'d14a-faults.json'),JSON.stringify({next_success:'delay_after_commit'}));
 const countBeforeReload=(await transportRows()).length;
 await page.locator('[data-review-action=defer]').click();await page.getByLabel('操作理由',{exact:true}).fill('ISOLATED renderer interruption after commit');await page.getByRole('button',{name:'提交后台复核',exact:true}).click();
 for(let n=0;n<30;n++){if((await transportRows()).length>countBeforeReload)break;await delay(100);}
 await page.reload();await app.enter();await openFirst();await page.locator('[data-review-pending]').waitFor();
 await page.getByRole('button',{name:'查询提交结果',exact:true}).click();await page.locator('[data-review-receipt]').waitFor();
 assert.equal((await transportRows()).length,countBeforeReload+1);assert.notEqual(await page.locator('[data-review-receipt]').getAttribute('data-review-receipt'),savedAfterTimeout);
 result.checks.renderer_interruption_recovery=true;await page.screenshot({path:resolve(out,'screenshots/interruption-recovered.png'),scale:'css'});await checkpoint('renderer_interruption_recovery_verified');
 for(const extra of [{dimension:'sales'},{actor:'admin'},{url:'https://example.com'},{method:'DELETE'}])assert.equal((await app.write({...original,...extra})).ok,false);
 result.checks.closed_write_surface=true;
 await page.keyboard.press('Escape');
 const baseline=JSON.parse(await readFile(resolve(root,'evidence/baseline/manifest.json'),'utf8'));
 for(const route of baseline.routes){await page.goto('http://tauri.localhost/#'+route.route);await delay(400);assert.ok(await page.locator('main').isVisible());assert.equal(await page.locator('.sidebar a').count(),5);result.routes.push(route.route);}
 const storage=await page.evaluate(()=>JSON.stringify({...localStorage,...sessionStorage}));
 const secrets=JSON.parse(await readFile(resolve(directory,'dev-sessions.json'),'utf8'));assert.ok(!Object.values(secrets.tokens).some(token=>storage.includes(token)));assert.ok(!storage.includes('demo-only'));
 await app.close();app=null;
 for(const [role,status] of [['readonly',403],['missing',401]]){
  app=await launch(resolve(directory+'_'+role,'desktop-connection.json'),role);const error=await write({...original,operation_id:randomUUID()},status);
  result.checks[role]={status,code:error.code};await app.enter();
  if(role==='readonly'){await app.page.goto('http://tauri.localhost/#/leads/database');await app.page.locator('table tbody .link').first().waitFor();await app.page.locator('table tbody tr').first().click();await app.page.locator('[data-review-blocked=forbidden]').waitFor();assert.equal(await app.page.locator('[data-review-action=confirm]').count(),0);}
  else {await app.page.goto('http://tauri.localhost/#/leads/database');await app.page.locator('[data-api-error=unauthenticated]').first().waitFor();}
  await app.page.screenshot({path:resolve(out,`screenshots/${role}.png`),scale:'css'});await app.close();app=null;
 }
 // SQLite reads belong only to this verification process, never renderer/native product code.
 const verification=spawnSync(resolve(repo,'.venv/Scripts/python.exe'),['-X','utf8','-B',resolve(repo,'scripts/d14a_verify_store.py'),'--directory',directory],{cwd:repo,encoding:'utf8'});
 assert.equal(verification.status,0,verification.stderr);result.database=JSON.parse(verification.stdout);
 await checkpoint('persisted_isolated_store_verified');
 app=await launch(resolve(directory,'desktop-connection.json'),'disconnect');await writeFile(resolve(directory,'stop'),'');
 let disconnected;for(let n=0;n<20;n++){disconnected=await app.read({operation:'leads'});if(!disconnected.ok)break;await delay(300);}
 assert.equal(disconnected.error.code,'api_disconnected');await app.enter();await app.page.goto('http://tauri.localhost/#/leads/database');await app.page.locator('[data-api-error=api_disconnected]').first().waitFor();assert.equal(await app.page.locator('table tbody .link').count(),0);
 result.checks.disconnect_no_mock=true;
 assert.equal(result.pageErrors.length,0);result.completed=true;await checkpoint('complete');
 }
}catch(error){result.failure={message:error.message,stack:error.stack};throw error;}finally{await writeFile(resolve(out,resultName),JSON.stringify(result,null,2));if(app)await app.close();}
console.log(JSON.stringify({completed:result.completed,routes:result.routes.length,checks:result.checks,database:result.database}));
