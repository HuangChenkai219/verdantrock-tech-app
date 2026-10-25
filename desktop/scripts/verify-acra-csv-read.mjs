// Read-only native evidence. Deliberately has no file selection/upload/receive.
import {createRequire} from 'node:module';
import {readFile,writeFile,mkdir} from 'node:fs/promises';
import {resolve,dirname} from 'node:path';
import {fileURLToPath} from 'node:url';
import {createHash} from 'node:crypto';
import {createServer} from 'node:net';
import {spawn} from 'node:child_process';
import assert from 'node:assert/strict';
const root=resolve(dirname(fileURLToPath(import.meta.url)),'../..'),out=resolve(root,'desktop/evidence/acra_csv');
const {directory}=JSON.parse(await readFile(resolve(root,'desktop/evidence/d18/workspace.json'),'utf8'));
const observed=JSON.parse(await readFile(resolve(out,'unexpected-selection.json'),'utf8'));
const exe=resolve(root,'desktop/artifacts/windows/verdantrock-desktop-acra-csv.exe');
const {chromium}=createRequire(resolve(process.env.CODEX_NODE_MODULES,'playwright/package.json'))('playwright');
const report={date:new Date().toISOString(),scope:'READ_ONLY_EXISTING_UNVERIFIED_PENDING',exe_sha256:createHash('sha256').update(await readFile(exe)).digest('hex'),checks:{},pageErrors:[],upload_attempts_by_this_script:0,external_source_requests:0,real_business_verified:false,production_authorized:false,completed:false};
const delay=ms=>new Promise(r=>setTimeout(r,ms));let app;
async function launch(){const s=createServer();await new Promise(r=>s.listen(0,'127.0.0.1',r));const port=s.address().port;await new Promise(r=>s.close(r));
 const child=spawn(exe,[],{cwd:resolve(root,'desktop'),windowsHide:false,stdio:'ignore',env:{...process.env,VERDANTROCK_D13_CONFIG:resolve(directory,'desktop-connection.json'),WEBVIEW2_USER_DATA_FOLDER:resolve(directory,'acra-csv-readonly'),WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS:`--remote-debugging-port=${port}`}});
 let browser;for(let i=0;i<100;i++){try{browser=await chromium.connectOverCDP(`http://127.0.0.1:${port}`);break;}catch{await delay(250);}}
 assert.ok(browser);const page=browser.contexts()[0].pages()[0];page.setDefaultTimeout(20000);page.on('pageerror',e=>report.pageErrors.push(e.message));
 await page.waitForFunction(()=>location.origin==='http://tauri.localhost'&&document.body.innerText.length>20);
 if(await page.locator('input[type=password]').count()){await page.locator('input').first().fill('CSV read-only test');await page.locator('input[type=password]').fill('demo-only');await page.getByRole('button',{name:'进入隔离演示',exact:true}).click();}
 return {page,child,browser};}
async function read(){return app.page.evaluate(async id=>{try{return (await window.__TAURI_INTERNALS__.invoke('api_acra_csv',{request:{operation:'detail',id}})).data;}catch(e){throw Error(JSON.stringify(e));}},observed.pending_id);}
async function show(){await app.page.goto('http://tauri.localhost/#/leads/sources');await app.page.getByRole('tab',{name:'真实多来源准备',exact:true}).click();const country=app.page.getByLabel('真实来源准备国家',{exact:true});await country.waitFor();await country.selectOption('SG');await app.page.locator('[data-acra-csv]').waitFor();await app.page.getByText(observed.observed_file_sha256,{exact:true}).waitFor();}
try{await mkdir(resolve(out,'screenshots'),{recursive:true});app=await launch();await show();const first=await read();assert.equal(first.file_sha256,observed.observed_file_sha256);assert.equal(first.sealed,false);assert.equal(first.worker_submitted,false);assert.equal(first.state,'PENDING_INDEPENDENT_SOURCE_REVIEW');
 report.checks.native_existing_pending_read=true;assert.ok(first.review?.sha256);await app.page.getByRole('button',{name:'查看审查材料',exact:true}).first().click();await app.page.getByRole('dialog').getByText('CSV 来源证据与独立审核材料',{exact:true}).waitFor();
 assert.ok((await app.page.getByRole('dialog').innerText()).includes(first.review.sha256));report.checks.native_review_subject_read=true;
 await app.page.screenshot({path:resolve(out,'screenshots/readonly-review.png')});await app.page.getByRole('dialog').getByRole('button',{name:'取消',exact:true}).click();await app.page.screenshot({path:resolve(out,'screenshots/readonly-pending.png')});
 app.child.kill();await app.browser.close().catch(()=>{});app=await launch();await show();assert.deepEqual(await read(),first);report.checks.native_window_restart_pending_readback=true;report.checks.no_seal_or_worker=true;
 await app.page.screenshot({path:resolve(out,'screenshots/readonly-restart.png')});assert.deepEqual(report.pageErrors,[]);report.completed=true;
}catch(e){report.error=String(e?.stack||e);if(app){report.visible_text=await app.page.locator('body').innerText().catch(()=> 'unavailable');await app.page.screenshot({path:resolve(out,'screenshots/readonly-failure-'+Date.now()+'.png')}).catch(()=>{});}throw e;}finally{const attempt='native-readonly-'+new Date().toISOString().replace(/[:.]/g,'-')+'.json';await writeFile(resolve(out,attempt),JSON.stringify(report,null,2));if(report.completed)await writeFile(resolve(out,'native-readonly.json'),JSON.stringify(report,null,2));if(app){app.child.kill();await app.browser.close().catch(()=>{});}}
