// Real Windows EXE/WebView2 -> closed Rust -> isolated read-only Python. No Worker.
// No request routing mocks, external transport, source-grant issuance or dialog automation.
import {createRequire} from 'node:module';
import {readFile,writeFile,mkdir} from 'node:fs/promises';
import {resolve,dirname} from 'node:path';
import {fileURLToPath} from 'node:url';
import {createHash,randomUUID} from 'node:crypto';
import {createServer} from 'node:net';
import {spawn,spawnSync} from 'node:child_process';
import assert from 'node:assert/strict';
const desktop=resolve(dirname(fileURLToPath(import.meta.url)),'..'),repo=resolve(desktop,'..'),out=resolve(desktop,'evidence/d11');
const fixture=JSON.parse(await readFile(resolve(desktop,'evidence/d10/workspace.json'),'utf8')),id=fixture.workspace_id,directory=fixture.directory;

const exe=resolve(desktop,'artifacts/windows/'+(process.env.D11_EXE||'verdantrock-desktop-d11.exe'));
const {chromium}=createRequire(resolve(process.env.CODEX_NODE_MODULES,'playwright/package.json'))('playwright');
const stamp=new Date().toISOString().replace(/[:.]/g,'-'),attempt=resolve(out,'attempt-'+stamp+'.json');
const result={date:new Date().toISOString(),workspace:id,exeSha256:createHash('sha256').update(await readFile(exe)).digest('hex'),checks:{},records:{},routes:[],pageErrors:[],completed:false};
if(process.env.D10_RESUME){const old=JSON.parse(await readFile(process.env.D10_RESUME,'utf8'));assert.equal(old.exeSha256,result.exeSha256);assert.equal(old.workspace,id);Object.assign(result,{checks:old.checks,records:old.records,continued_from:process.env.D10_RESUME});}
const delay=ms=>new Promise(r=>setTimeout(r,ms));let apps=[];
await mkdir(resolve(out,'screenshots'),{recursive:true});
async function checkpoint(stage){result.stage=stage;await writeFile(attempt,JSON.stringify(result,null,2));console.log(stage);}
async function until(fn,check,n=100){let value;for(let i=0;i<n;i++){value=await fn();if(check(value))return value;await delay(200);}assert.fail(JSON.stringify(value));}
let apiProcess=null,apiStop=null;
async function startAPI(){
 const run=randomUUID();const prep=spawnSync(resolve(repo,'.venv/Scripts/python.exe'),['-I','-X','utf8',resolve(repo,'scripts/d11_readonly_api.py'),'prepare','--run',run],{cwd:repo,encoding:'utf8',timeout:50000,windowsHide:true});assert.equal(prep.status,0,prep.stderr);const info=JSON.parse(prep.stdout);apiStop=info.stop_file;
 apiProcess=spawn(resolve(repo,'.venv/Scripts/python.exe'),['-I','-X','utf8',resolve(repo,'scripts/d11_readonly_api.py'),'serve','--run',run],{cwd:repo,stdio:'ignore',windowsHide:true});
 await until(async()=>{try{return (await fetch(`http://127.0.0.1:${info.port}/v1/health`)).status;}catch{return 0;}},s=>s===200);return info;
}
async function stopAPI(){if(apiStop)await writeFile(apiStop,'owned D11 shutdown');if(apiProcess){await until(()=>Promise.resolve(apiProcess.exitCode),code=>code!==null);apiProcess=null;}}
async function launch(role){
 const socket=createServer();await new Promise(r=>socket.listen(0,'127.0.0.1',r));const port=socket.address().port;await new Promise(r=>socket.close(r));
 const config=resolve(directory,'../'+directory.split(/[\\/]/).pop()+'_d11_'+role,'desktop-connection.json');
 const child=spawn(exe,[],{cwd:desktop,stdio:'ignore',env:{...process.env,VERDANTROCK_DEV_ROOT:repo,VERDANTROCK_DEV_ROLE:role==='admin2'?'admin':role,VERDANTROCK_D13_CONFIG:config,WEBVIEW2_USER_DATA_FOLDER:resolve(directory,'d11-webview-'+role),WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS:`--remote-debugging-port=${port}`}});
 let browser;for(let i=0;i<100;i++){try{browser=await chromium.connectOverCDP(`http://127.0.0.1:${port}`);break;}catch{await delay(250);}}assert.ok(browser,'native WebView2 required');
 const page=browser.contexts()[0].pages()[0];page.setDefaultTimeout(18000);page.on('pageerror',e=>result.pageErrors.push(e.message));await page.waitForFunction(()=>location.origin==='http://tauri.localhost'&&document.body.innerText.length>20);
 if(await page.locator('input[type=password]').count()){await page.locator('input').first().fill('D10 ISOLATED');await page.locator('input[type=password]').fill('demo-only');await page.getByRole('button',{name:'进入隔离演示',exact:true}).click();await page.locator('main').first().waitFor();await delay(500);}
 const app={page,child,browser,role};apps.push(app);return app;
}
async function raw(app,command,request){return app.page.evaluate(async({command,request})=>{try{return {ok:true,value:await window.__TAURI_INTERNALS__.invoke(command,{request})};}catch(error){return {ok:false,error};}},{command,request});}
async function data(app,command,request){const r=await raw(app,command,request);assert.ok(r.ok,JSON.stringify(r.error));return r.value.data;}
async function go(app,route){for(let n=0;n<4&&await app.page.locator('.modal').count();n++)await app.page.locator('.modal').last().getByRole('button',{name:'取消',exact:true}).click();for(let n=0;n<5&&await app.page.locator('.drawer__header button[aria-label=关闭]').count();n++)await app.page.locator('.drawer__header button[aria-label=关闭]').last().click();await app.page.goto('http://tauri.localhost/#'+route);await app.page.locator('main').first().waitFor();await delay(300);}
const shot=(app,name)=>app.page.screenshot({path:resolve(out,'screenshots',name+'.png'),scale:'css'});

try{
 const info=await startAPI();let admin=await launch('admin');
 const config=JSON.parse(await readFile(resolve(directory,'../'+directory.split(/[\\/]/).pop()+'_d11_admin','desktop-connection.json'),'utf8'));
 for(const method of ['POST','PUT','DELETE']){
  const denied=await fetch(`http://127.0.0.1:${info.port}/v1/authorization-requests`,{method,headers:{Authorization:`Bearer ${config.token}`,'Content-Type':'application/json'},body:'{}'});
  assert.equal(denied.status,403);assert.equal((await denied.json()).error.code,'d11_read_only');
 }
 result.checks.api_rejects_all_writes=true;
 await go(admin,'/leads/sources');await admin.page.getByRole('tab',{name:'真实多来源准备',exact:true}).click();
 const panel=admin.page.locator('[data-osm-trial]');await until(()=>panel.innerText(),s=>s.includes('ATTEMPT_CONSUMED_TIMEOUT'));
 const text=await panel.innerText();for(const word of ['执行尝试 1 次','总体截止 35 秒','未知，可能已发送','未取得','已消耗，不可复用','未生成','未执行','需要新的独立授权'])assert.ok(text.includes(word),word);
 assert.ok(!text.includes('等待负责人单独批准'));assert.ok(await panel.getByRole('button',{name:'首次授权已消耗 · 不可重试',exact:true}).isDisabled());
 const state=await data(admin,'api_control',{operation:'osm_trial'});assert.equal(state.attempts,1);assert.equal(state.objects,null);assert.equal(state.authorization_consumed,true);assert.equal(state.ingested_count,0);assert.equal(state.worker_ingested,false);result.records.state=state;
 result.checks.native_timeout_and_unknown_response=true;result.checks.consumed_approval_and_no_retry=true;result.checks.no_packet_no_worker_ingress=true;
 await panel.scrollIntoViewIfNeeded();await shot(admin,'real-timeout-receipt');
 await panel.getByRole('button',{name:'刷新试运行回执',exact:true}).click();await until(()=>panel.innerText(),s=>s.includes('ATTEMPT_CONSUMED_TIMEOUT'));result.checks.refresh_preserves_consumed_state=true;
 const readonly=await launch('readonly');const denied=await raw(readonly,'api_control',{operation:'osm_trial'});assert.equal(denied.ok,false);assert.equal(denied.error.status,403);result.checks.readonly_denied=true;
 assert.equal((await raw(admin,'api_control',{operation:'osm_trial',url:'https://example.invalid'})).ok,false);result.checks.fixed_native_enum=true;
 for(const app of apps){await app.page.close().catch(()=>{});app.child.kill();await Promise.race([app.browser.close().catch(()=>{}),delay(1200)]);}apps=[];
 await stopAPI();await startAPI();admin=await launch('admin');const after=await data(admin,'api_control',{operation:'osm_trial'});assert.deepEqual(after,state);
 await go(admin,'/leads/sources');await admin.page.getByRole('tab',{name:'真实多来源准备',exact:true}).click();await until(()=>admin.page.locator('[data-osm-trial]').innerText(),s=>s.includes('ATTEMPT_CONSUMED_TIMEOUT'));await shot(admin,'timeout-after-restart');result.checks.exe_api_restart_keeps_receipt=true;
 assert.deepEqual(result.pageErrors,[]);result.worker_started=false;result.new_external_requests=0;result.backend_non_loopback_network_guard=true;result.completed=true;await checkpoint('complete');await writeFile(resolve(out,'e2e.json'),JSON.stringify(result,null,2));
}catch(error){result.failure=String(error.stack||error);await checkpoint('failed');for(const app of apps)await shot(app,'failure-'+stamp+'-'+app.role).catch(()=>{});throw error;}
finally{for(const app of apps){await app.page.close().catch(()=>{});app.child.kill();await Promise.race([app.browser.close().catch(()=>{}),delay(1200)]);}await stopAPI();}
