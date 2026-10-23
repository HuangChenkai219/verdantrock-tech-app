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
const desktop=resolve(dirname(fileURLToPath(import.meta.url)),'..'),repo=resolve(desktop,'..'),out=resolve(desktop,'evidence/d10');
const fixture=JSON.parse(await readFile(resolve(out,process.env.D10_WORKSPACE||'workspace.json'),'utf8')),id=fixture.workspace_id,directory=fixture.directory;

const exe=resolve(desktop,'artifacts/windows/'+(process.env.D10_EXE||'verdantrock-desktop-d10.exe'));
const {chromium}=createRequire(resolve(process.env.CODEX_NODE_MODULES,'playwright/package.json'))('playwright');
const stamp=new Date().toISOString().replace(/[:.]/g,'-'),attempt=resolve(out,'attempt-'+stamp+'.json');
const result={date:new Date().toISOString(),workspace:id,exeSha256:createHash('sha256').update(await readFile(exe)).digest('hex'),checks:{},records:{},routes:[],pageErrors:[],completed:false};
if(process.env.D10_RESUME){const old=JSON.parse(await readFile(process.env.D10_RESUME,'utf8'));assert.equal(old.exeSha256,result.exeSha256);assert.equal(old.workspace,id);Object.assign(result,{checks:old.checks,records:old.records,continued_from:process.env.D10_RESUME});}
const delay=ms=>new Promise(r=>setTimeout(r,ms));let apps=[];
await mkdir(resolve(out,'screenshots'),{recursive:true});
async function checkpoint(stage){result.stage=stage;await writeFile(attempt,JSON.stringify(result,null,2));console.log(stage);}
async function until(fn,check,n=100){let value;for(let i=0;i<n;i++){value=await fn();if(check(value))return value;await delay(200);}assert.fail(JSON.stringify(value));}
function manager(command){const r=spawnSync(resolve(repo,'.venv/Scripts/python.exe'),['-I','-X','utf8',resolve(repo,'scripts/d4_workspaces.py'),command,'--id',id,'--role','admin','--operation-id',randomUUID()],{cwd:repo,encoding:'utf8',timeout:50000,windowsHide:true});assert.equal(r.status,0,r.stdout+r.stderr);return JSON.parse(r.stdout).data;}
async function launch(role){
 const socket=createServer();await new Promise(r=>socket.listen(0,'127.0.0.1',r));const port=socket.address().port;await new Promise(r=>socket.close(r));
 const config=resolve(directory,'../'+directory.split(/[\\/]/).pop()+'_d10_'+role,'desktop-connection.json');
 const child=spawn(exe,[],{cwd:desktop,stdio:'ignore',env:{...process.env,VERDANTROCK_DEV_ROOT:repo,VERDANTROCK_DEV_ROLE:role==='admin2'?'admin':role,VERDANTROCK_D13_CONFIG:config,WEBVIEW2_USER_DATA_FOLDER:resolve(directory,'d10-webview-'+role),WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS:`--remote-debugging-port=${port}`}});
 let browser;for(let i=0;i<100;i++){try{browser=await chromium.connectOverCDP(`http://127.0.0.1:${port}`);break;}catch{await delay(250);}}assert.ok(browser,'native WebView2 required');
 const page=browser.contexts()[0].pages()[0];page.setDefaultTimeout(18000);page.on('pageerror',e=>result.pageErrors.push(e.message));await page.waitForFunction(()=>location.origin==='http://tauri.localhost'&&document.body.innerText.length>20);
 if(await page.locator('input[type=password]').count()){await page.locator('input').first().fill('D10 ISOLATED');await page.locator('input[type=password]').fill('demo-only');await page.getByRole('button',{name:'进入隔离演示',exact:true}).click();await page.locator('main').first().waitFor();await delay(500);}
 const app={page,child,browser,role};apps.push(app);return app;
}
async function raw(app,command,request){return app.page.evaluate(async({command,request})=>{try{return {ok:true,value:await window.__TAURI_INTERNALS__.invoke(command,{request})};}catch(error){return {ok:false,error};}},{command,request});}
async function data(app,command,request){const r=await raw(app,command,request);assert.ok(r.ok,JSON.stringify(r.error));return r.value.data;}
async function go(app,route){for(let n=0;n<4&&await app.page.locator('.modal').count();n++)await app.page.locator('.modal').last().getByRole('button',{name:'取消',exact:true}).click();for(let n=0;n<5&&await app.page.locator('.drawer__header button[aria-label=关闭]').count();n++)await app.page.locator('.drawer__header button[aria-label=关闭]').last().click();await app.page.goto('http://tauri.localhost/#'+route);await app.page.locator('main').first().waitFor();await delay(300);}
const shot=(app,name)=>app.page.screenshot({path:resolve(out,'screenshots',name+'.png'),scale:'css'});
async function panel(app,authorization){await go(app,authorization?'/leads/sources':'/leads/config');if(authorization)await app.page.getByRole('tab',{name:'真实来源管理',exact:true}).click();await app.page.getByRole('button',{name:authorization?'来源授权与审批':'配置发布与交接',exact:true}).click();await app.page.locator(`[data-live-publication=${authorization?'authorization':'publication'}]`).waitFor();const query=app.page.getByRole('button',{name:'仅查询原操作回执',exact:true});if(await query.count()){await query.click();await until(()=>query.count(),n=>n===0);result.checks.original_control_receipt_recovered=true;}}
async function openRecord(app,authorization,identity){await panel(app,authorization);await app.page.locator(`[data-live-publication=${authorization?'authorization':'publication'}] tr`).filter({hasText:identity}).click();await app.page.locator('[data-publication-detail]').waitFor();}
async function action(app,authorization,identity,label,expected){
 const operation=authorization?'authorization':'publication';let row=await data(app,'api_control',{operation,id:identity});
 if(row.value.status===expected)return row;
 await openRecord(app,authorization,identity);await app.page.getByRole('button',{name:label,exact:true}).last().click();const dialog=app.page.locator('.modal').filter({hasText:'确认受控业务操作'});
 if(await dialog.getByLabel('审批理由',{exact:true}).count())await dialog.getByLabel('审批理由',{exact:true}).fill('D10 retained real offline verification, independently reviewed');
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
 manager('start');let admin=await launch('admin');
 assert.equal((await data(admin,'api_read',{operation:'session'})).role,'admin');
 await go(admin,'/leads/sources');await admin.page.getByRole('tab',{name:'真实多来源准备',exact:true}).click();
 const panel=admin.page.locator('[data-osm-trial]');await until(()=>panel.innerText(),s=>s.includes('READY_PENDING_EXTERNAL_APPROVAL'));
 assert.ok(await panel.getByRole('button',{name:'真实 OSM 请求 · 等待批准',exact:true}).isDisabled());
 assert.ok((await panel.innerText()).includes('真实入库：尚未验证'));
 const proposal=await data(admin,'api_control',{operation:'osm_trial'});assert.equal(proposal.maximum_requests,1);assert.equal(proposal.maximum_records,20);
 assert.equal(proposal.maximum_response_bytes,1048576);assert.equal(proposal.current_execution_enabled,false);assert.equal(proposal.ingested_count,null);
 const exactProposal=JSON.parse(await readFile(resolve(out,'request-proposal.json'),'utf8'));assert.equal(proposal.query_sha256,exactProposal.query_sha256);assert.equal(proposal.query,exactProposal.query);assert.equal(proposal.scope.boundary_sha256,exactProposal.scope.boundary_sha256);assert.ok(proposal.scope.bbox.every((v,i)=>Math.abs(v-exactProposal.scope.bbox[i])<1e-12));
 result.records.proposal=proposal;result.checks.pending_approval_ui_and_fixed_proposal=true;await shot(admin,'osm-pending-approval');
 await panel.getByRole('button',{name:'刷新试运行准备',exact:true}).click();await until(()=>panel.innerText(),s=>s.includes('READY_PENDING_EXTERNAL_APPROVAL'));result.checks.real_refresh=true;
 const denied=await raw(admin,'api_control',{operation:'osm_trial',url:'https://overpass-api.de/api/interpreter'});assert.equal(denied.ok,false);
 const readonly=await launch('readonly');const permissions=await raw(readonly,'api_control',{operation:'osm_trial'});assert.equal(permissions.ok,false);assert.equal(permissions.error.status,403);result.records.permission_denied=permissions.error;
 result.checks.rbac_and_fixed_enum=true;
 const config=JSON.parse(await readFile(resolve(directory,'desktop-connection.json'),'utf8'));
 assert.equal((await fetch(`http://127.0.0.1:${config.port}/v1/experience/osm-trial`)).status,401);result.checks.missing_identity_denied=true;
 const leads=await data(admin,'api_read',{operation:'leads',country_code:'SG',provider:'sg_acra'});assert.equal(leads.items.length,7);
 const ids=leads.items.map(r=>r.id).sort();result.records.historical_acra_ids=ids;
 await go(admin,'/leads/database?lead='+ids[0]);await admin.page.getByRole('tab',{name:'来源验证',exact:true}).click();await admin.page.getByText('后台来源与字段证据',{exact:true}).waitFor();await shot(admin,'historical-acra-evidence');
 const cross=await data(admin,'api_control',{operation:'cross_source',id:ids[0]});assert.equal(cross.status,'not_confirmed');assert.equal(cross.suggestions.length,0);result.records.cross_source=cross;result.checks.no_fabricated_second_source_or_match=true;
 result.checks.historical_acra_query_and_evidence=true;
 for(const route of ['/leads/sources','/leads/config','/leads/tasks','/leads/logs']){await go(admin,route);assert.ok((await admin.page.locator('main').innerText()).length>30);result.routes.push(route);}
 result.checks.affected_routes_render=true;
 for(const app of apps){await app.page.close().catch(()=>{});app.child.kill();await Promise.race([app.browser.close().catch(()=>{}),delay(1200)]);}apps=[];
 manager('stop');manager('start');admin=await launch('admin');
 const reopened=await data(admin,'api_read',{operation:'leads',country_code:'SG',provider:'sg_acra'});assert.deepEqual(reopened.items.map(r=>r.id).sort(),ids);
 await go(admin,'/leads/sources');await admin.page.getByRole('tab',{name:'真实多来源准备',exact:true}).click();await until(()=>admin.page.locator('[data-osm-trial]').innerText(),s=>s.includes('READY_PENDING_EXTERNAL_APPROVAL'));await shot(admin,'restart-pending');
 result.checks.owned_restart_preserves_historical_queries_and_pending_state=true;
 assert.deepEqual(result.pageErrors,[]);result.completed=true;await checkpoint('complete');await writeFile(resolve(out,'e2e.json'),JSON.stringify(result,null,2));
}catch(error){result.failure=String(error.stack||error);await checkpoint('failed');for(const app of apps)await shot(app,'failure-'+stamp+'-'+app.role).catch(()=>{});throw error;}
finally{for(const app of apps){await app.page.close().catch(()=>{});app.child.kill();await Promise.race([app.browser.close().catch(()=>{}),delay(1200)]);}try{manager('stop');}catch{}}
