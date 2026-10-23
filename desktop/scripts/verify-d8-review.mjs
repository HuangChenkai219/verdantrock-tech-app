// Real Windows EXE/WebView2 -> closed Rust -> isolated Python -> owned Worker.
// No request routing mocks, external transport, source-grant issuance or dialog automation.
import {createRequire} from 'node:module';
import {readFile,writeFile,mkdir} from 'node:fs/promises';
import {resolve,dirname} from 'node:path';
import {fileURLToPath} from 'node:url';
import {createHash,randomUUID} from 'node:crypto';
import {createServer} from 'node:net';
import {spawn,spawnSync} from 'node:child_process';
import assert from 'node:assert/strict';
const desktop=resolve(dirname(fileURLToPath(import.meta.url)),'..'),repo=resolve(desktop,'..'),out=resolve(desktop,'evidence/d8');
const fixture=JSON.parse(await readFile(resolve(out,process.env.D8_WORKSPACE||'workspace.json'),'utf8')),id=fixture.workspace_id,directory=fixture.directory;
const prepared=JSON.parse(await readFile(resolve(directory,'d8-control-fixtures.json'),'utf8'));
const exe=resolve(desktop,'artifacts/windows/'+(process.env.D8_EXE||'verdantrock-desktop-d8.exe'));
const {chromium}=createRequire(resolve(process.env.CODEX_NODE_MODULES,'playwright/package.json'))('playwright');
const stamp=new Date().toISOString().replace(/[:.]/g,'-'),attempt=resolve(out,'review-attempt-'+stamp+'.json');
const result={date:new Date().toISOString(),workspace:id,exeSha256:createHash('sha256').update(await readFile(exe)).digest('hex'),checks:{},records:{},routes:[],pageErrors:[],completed:false};
if(false&&process.env.D8_RESUME){const old=JSON.parse(await readFile(process.env.D8_RESUME,'utf8'));assert.equal(old.exeSha256,result.exeSha256);assert.equal(old.workspace,id);Object.assign(result,{checks:old.checks,records:old.records,continued_from:process.env.D8_RESUME});}
const delay=ms=>new Promise(r=>setTimeout(r,ms));let apps=[];
await mkdir(resolve(out,'screenshots'),{recursive:true});
async function checkpoint(stage){result.stage=stage;await writeFile(attempt,JSON.stringify(result,null,2));console.log(stage);}
async function until(fn,check,n=100){let value;for(let i=0;i<n;i++){value=await fn();if(check(value))return value;await delay(200);}assert.fail(JSON.stringify(value));}
function manager(command){const r=spawnSync(resolve(repo,'.venv/Scripts/python.exe'),['-I','-X','utf8',resolve(repo,'scripts/d4_workspaces.py'),command,'--id',id,'--role','admin','--operation-id',randomUUID()],{cwd:repo,encoding:'utf8',timeout:50000,windowsHide:true});assert.equal(r.status,0,r.stdout+r.stderr);return JSON.parse(r.stdout).data;}
async function launch(role){
 const socket=createServer();await new Promise(r=>socket.listen(0,'127.0.0.1',r));const port=socket.address().port;await new Promise(r=>socket.close(r));
 const config=resolve(directory,'../'+directory.split(/[\\/]/).pop()+'_d8_'+role,'desktop-connection.json');
 const child=spawn(exe,[],{cwd:desktop,stdio:'ignore',env:{...process.env,VERDANTROCK_DEV_ROOT:repo,VERDANTROCK_DEV_ROLE:role==='admin2'?'admin':role,VERDANTROCK_D13_CONFIG:config,WEBVIEW2_USER_DATA_FOLDER:resolve(directory,'d8-webview-'+role),WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS:`--remote-debugging-port=${port}`}});
 let browser;for(let i=0;i<100;i++){try{browser=await chromium.connectOverCDP(`http://127.0.0.1:${port}`);break;}catch{await delay(250);}}assert.ok(browser,'native WebView2 required');
 const page=browser.contexts()[0].pages()[0];page.setDefaultTimeout(18000);page.on('pageerror',e=>result.pageErrors.push(e.message));await page.waitForFunction(()=>location.origin==='http://tauri.localhost'&&document.body.innerText.length>20);
 if(await page.locator('input[type=password]').count()){await page.locator('input').first().fill('D8 ISOLATED');await page.locator('input[type=password]').fill('demo-only');await page.getByRole('button',{name:'进入隔离演示',exact:true}).click();await page.locator('main').first().waitFor();await delay(500);}
 const app={page,child,browser,role};apps.push(app);return app;
}
async function raw(app,command,request){return app.page.evaluate(async({command,request})=>{try{return {ok:true,value:await window.__TAURI_INTERNALS__.invoke(command,{request})};}catch(error){return {ok:false,error};}},{command,request});}
async function data(app,command,request){const r=await raw(app,command,request);assert.ok(r.ok,JSON.stringify(r.error));return r.value.data;}
async function go(app,route){for(let n=0;n<4&&await app.page.locator('.modal').count();n++)await app.page.locator('.modal').last().getByRole('button',{name:'取消',exact:true}).click();for(let n=0;n<5&&await app.page.locator('.drawer__header button[aria-label=关闭]').count();n++)await app.page.locator('.drawer__header button[aria-label=关闭]').last().click();await app.page.goto('http://tauri.localhost/#'+route);await app.page.locator('main').first().waitFor();await delay(300);}
const shot=(app,name)=>app.page.screenshot({path:resolve(out,'screenshots',name+'.png'),scale:'css'});
async function panel(app,authorization){await go(app,authorization?'/leads/sources':'/leads/config');await app.page.getByRole('button',{name:authorization?'来源授权与审批':'配置发布与交接',exact:true}).click();await app.page.locator(`[data-live-publication=${authorization?'authorization':'publication'}]`).waitFor();const query=app.page.getByRole('button',{name:'仅查询原操作回执',exact:true});if(await query.count()){await query.click();await until(()=>query.count(),n=>n===0);result.checks.original_control_receipt_recovered=true;}}
async function openRecord(app,authorization,identity){await panel(app,authorization);await app.page.locator(`[data-live-publication=${authorization?'authorization':'publication'}] tr`).filter({hasText:identity}).click();await app.page.locator('[data-publication-detail]').waitFor();}
async function action(app,authorization,identity,label,expected){
 const operation=authorization?'authorization':'publication';let row=await data(app,'api_control',{operation,id:identity});
 if(row.value.status===expected)return row;
 await openRecord(app,authorization,identity);await app.page.getByRole('button',{name:label,exact:true}).last().click();const dialog=app.page.locator('.modal').filter({hasText:'确认受控业务操作'});
 if(await dialog.getByLabel('审批理由',{exact:true}).count())await dialog.getByLabel('审批理由',{exact:true}).fill('D8 retained real offline verification, independently reviewed');
 await dialog.getByRole('button',{name:'提交审批发布操作',exact:true}).click();row=await until(()=>data(app,'api_control',{operation,id:identity}),r=>r.value.status===expected);if(await dialog.count()){
  const pending=app.page.getByRole('button',{name:'仅查询原操作回执',exact:true});
  if(await pending.count()){
    await dialog.getByRole('button',{name:'取消',exact:true}).click();
    if(await app.page.locator('.drawer__header button[aria-label=关闭]').count())await app.page.locator('.drawer__header button[aria-label=关闭]').last().click();
    if(await pending.count()){await pending.click();await until(()=>pending.count(),n=>n===0);result.checks.original_control_receipt_recovered=true;}
  }
 }
 await until(()=>dialog.count(),n=>n===0);return row;
}

try{
 const main=JSON.parse(await readFile(resolve(out,'e2e.json'),'utf8'));assert.equal(main.exeSha256,result.exeSha256);assert.equal(main.workspace,id);result.main_evidence='e2e.json';
 manager('start');let admin=await launch('admin');
 const candidate=main.records.sg_acra.query_rows[0];await go(admin,'/leads/database?lead='+candidate.id);
 await admin.page.locator('[data-review-panel]').waitFor();const priorHistory=await data(admin,'api_read',{operation:'registration_history',id:candidate.candidate_id});if(!priorHistory.items.some(e=>e.reason.startsWith('D8 retained registry alone'))){await admin.page.locator('[data-review-action=defer]').click();
 const dialog=admin.page.getByRole('dialog').filter({hasText:'保留待核实 · 行业相关'}).last();await dialog.getByLabel('操作理由',{exact:true}).fill('D8 retained registry alone does not prove manufacturer or factory; defer pending independent evidence');await dialog.getByRole('button',{name:'提交后台复核',exact:true}).click();
 await admin.page.locator('[data-review-receipt]').waitFor();}else{result.reused_original_review=true;await admin.page.locator('[data-review-panel]').getByText('D8 retained registry alone does not prove manufacturer or factory; defer pending independent evidence',{exact:true}).waitFor();}
 const reviewed=await data(admin,'api_read',{operation:'lead',id:candidate.id});assert.equal(reviewed.confirmations.industry,'unknown');assert.equal(reviewed.confirmations.production,'unknown');assert.equal(reviewed.confirmations.sales,'pending');
 const history=await data(admin,'api_read',{operation:'registration_history',id:candidate.candidate_id});assert.ok(history.items.some(e=>e.action==='review_industry'&&e.reason.startsWith('D8 retained registry alone')));result.records.review_history=history;result.records.reviewed=reviewed;result.checks.native_real_defer=true;await shot(admin,'real-defer');
 for(const app of apps){await app.page.close().catch(()=>{});app.child.kill();await Promise.race([app.browser.close().catch(()=>{}),delay(1200)]);}apps=[];manager('stop');manager('start');admin=await launch('admin');
 const reread=await data(admin,'api_read',{operation:'lead',id:candidate.id});assert.equal(reread.confirmations.industry,'unknown');result.checks.native_defer_restart=true;
 const original=await data(admin,'api_control',{operation:'compile_run',id:main.records.sg_acra.execution_id});assert.deepEqual(original.persistence,main.records.sg_acra.batch.persistence);result.checks.original_ingress_receipt_unchanged=true;
 assert.deepEqual(result.pageErrors,[]);result.completed=true;await checkpoint('review-complete');await writeFile(resolve(out,'review-e2e.json'),JSON.stringify(result,null,2));
}catch(error){result.failure=String(error.stack||error);await checkpoint('review-failed');for(const app of apps)await shot(app,'review-failure-'+stamp+'-'+app.role).catch(()=>{});throw error;}
finally{for(const app of apps){await app.page.close().catch(()=>{});app.child.kill();await Promise.race([app.browser.close().catch(()=>{}),delay(1200)]);}try{manager('stop');}catch{}}
