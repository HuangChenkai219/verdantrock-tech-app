// Actual Windows WebView2, fixed native bridge and local API; no request mocks.
// Browser plugin absent: reuse the project's Playwright CDP native harness.
import {createRequire} from 'node:module';
import {readFile,writeFile,mkdir} from 'node:fs/promises';
import {resolve,dirname} from 'node:path';
import {fileURLToPath} from 'node:url';
import {createHash} from 'node:crypto';
import {createServer} from 'node:net';
import {spawn} from 'node:child_process';
import assert from 'node:assert/strict';
const root=resolve(dirname(fileURLToPath(import.meta.url)),'../..'),out=resolve(root,'desktop/evidence/acra_csv');
const prepared=JSON.parse(await readFile(resolve(root,'desktop/evidence/d18/workspace.json'),'utf8')),directory=prepared.directory;
const exe=resolve(root,'desktop/artifacts/windows/verdantrock-desktop-acra-csv.exe');
const {chromium}=createRequire(resolve(process.env.CODEX_NODE_MODULES,'playwright/package.json'))('playwright');
const delay=ms=>new Promise(r=>setTimeout(r,ms));
const report={date:new Date().toISOString(),synthetic:true,exe_sha256:createHash('sha256').update(await readFile(exe)).digest('hex'),checks:{},pageErrors:[],real_external_requests:0,real_new_leads:0,production_authorized:false,completed:false};
const stamp=new Date().toISOString().replace(/[:.]/g,'-'),attempt=resolve(out,`native-${stamp}.json`);
let app;
async function checkpoint(stage){report.stage=stage;await writeFile(attempt,JSON.stringify(report,null,2));console.log(stage);}
async function launch(){const s=createServer();await new Promise(r=>s.listen(0,'127.0.0.1',r));const port=s.address().port;await new Promise(r=>s.close(r));
 const child=spawn(exe,[],{cwd:resolve(root,'desktop'),windowsHide:false,stdio:'ignore',env:{...process.env,VERDANTROCK_D13_CONFIG:resolve(directory,'desktop-connection.json'),WEBVIEW2_USER_DATA_FOLDER:resolve(directory,'acra-csv-native'),WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS:`--remote-debugging-port=${port}`}});
 let browser;for(let i=0;i<100;i++){try{browser=await chromium.connectOverCDP(`http://127.0.0.1:${port}`);break;}catch{await delay(250);}}
 assert.ok(browser);const page=browser.contexts()[0].pages()[0];page.setDefaultTimeout(20000);page.on('pageerror',e=>report.pageErrors.push(e.message));
 await page.waitForFunction(()=>location.origin==='http://tauri.localhost'&&document.body.innerText.length>20);
 if(await page.locator('input[type=password]').count()){await page.locator('input').first().fill('CSV isolated native test');await page.locator('input[type=password]').fill('demo-only');await page.getByRole('button',{name:'进入隔离演示',exact:true}).click();}
 return {page,child,browser};
}
async function data(request){return app.page.evaluate(async request=>{try{return (await window.__TAURI_INTERNALS__.invoke('api_acra_csv',{request})).data;}catch(e){throw Error(JSON.stringify(e));}},request);}
async function go(){await app.page.goto('http://tauri.localhost/#/leads/sources');await app.page.getByRole('tab',{name:'真实多来源准备',exact:true}).click();await app.page.locator('[data-acra-csv]').waitFor();}
try{
 await mkdir(resolve(out,'screenshots'),{recursive:true});app=await launch();await go();
 const catalog=await data({operation:'catalog'});assert.equal(catalog.can_download,false);assert.equal(catalog.can_auto_seal,false);report.checks.native_catalog_no_network_or_seal=true;
 const fixture=resolve(out,`synthetic-native-${stamp}.csv`);
 const bytes=Buffer.from('uen,entity_name,entity_type_description,entity_status_description,registration_incorporation_date,primary_ssic_code,phone\r\n201000001A,SYNTHETIC CSV NATIVE PTE LTD,Local Company,Live Company,2010-01-01,23951,DO_NOT_PERSIST_PHONE\r\n');
 await writeFile(fixture,bytes,{flag:'wx'});report.fixture_path=fixture;report.file_sha256=createHash('sha256').update(bytes).digest('hex');
 await app.page.getByRole('button',{name:'接收官方CSV',exact:true}).click();await app.page.getByLabel('CSV官方版本',{exact:true}).fill(`SYNTHETIC native ${stamp}`);
 const downloaded=new Date(Date.now()-60000);const local=new Date(downloaded.getTime()-downloaded.getTimezoneOffset()*60000).toISOString().slice(0,16);
 await app.page.getByLabel('CSV下载时间',{exact:true}).fill(local);await app.page.getByLabel('CSV资料分类',{exact:true}).selectOption('synthetic_fixture');
 await app.page.getByRole('dialog').getByRole('checkbox').check();await app.page.getByRole('button',{name:'选择CSV并验证',exact:true}).click();
 await checkpoint('awaiting_real_native_csv_picker');
 let row;for(let i=0;i<900;i++){const page=await data({operation:'imports'});row=page.items.find(v=>v.file_sha256===report.file_sha256&&v.metadata?.source_version===`SYNTHETIC native ${stamp}`);if(row)break;await delay(200);}
 assert.ok(row,'Native picker must choose the exact synthetic fixture; no substituted upload');
 assert.equal(row.synthetic,true);assert.equal(row.state,'PENDING_INDEPENDENT_SOURCE_REVIEW');assert.equal(row.statistics.selected,1);assert.equal(row.worker_submitted,false);
 assert.equal(row.sealed,false);assert.notEqual(row.file_sha256,row.projection_sha256);report.pending_id=row.id;
 report.checks.native_picker_stream_hash_pending=true;report.checks.no_seal_or_worker_side_effect=true;
 await app.page.getByRole('dialog').waitFor({state:'hidden'});await app.page.getByRole('button',{name:'刷新CSV接收记录',exact:true}).click();await app.page.getByText(row.file_sha256,{exact:true}).waitFor();
 await app.page.screenshot({path:resolve(out,'screenshots/native-pending.png')});report.checks.visible_pending_receipt=true;
 app.child.kill();await app.browser.close().catch(()=>{});app=await launch();await go();
 const reopened=await data({operation:'detail',id:row.id});assert.equal(reopened.file_sha256,report.file_sha256);assert.equal(reopened.synthetic,true);assert.equal(reopened.worker_submitted,false);
 await app.page.getByText(report.file_sha256,{exact:true}).waitFor();await app.page.screenshot({path:resolve(out,'screenshots/native-reopen.png')});report.checks.native_window_restart_pending_readback=true;
 const denied=await app.page.evaluate(async()=>{try{await window.__TAURI_INTERNALS__.invoke('api_acra_csv',{request:{operation:'receive',path:'C:/not-allowed.csv'}});return false;}catch{return true;}});assert.ok(denied);report.checks.renderer_path_injection_denied=true;
 assert.deepEqual(report.pageErrors,[]);report.completed=true;await checkpoint('completed');await writeFile(resolve(out,'native.json'),JSON.stringify(report,null,2));
}catch(error){report.error=String(error?.stack||error);await checkpoint('failed');throw error;}
finally{if(app){app.child.kill();await app.browser.close().catch(()=>{});}}
