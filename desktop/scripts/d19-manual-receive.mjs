// User performs Select and Confirm. This harness NEVER invokes either operation.
// Only opens the instruction form and observes read-only receipt state.
import {createRequire} from 'node:module';
import {readFile,writeFile} from 'node:fs/promises';
import {resolve,dirname} from 'node:path';
import {fileURLToPath} from 'node:url';
import {createHash} from 'node:crypto';
import {createServer} from 'node:net';
import {spawn} from 'node:child_process';
import assert from 'node:assert/strict';
const root=resolve(dirname(fileURLToPath(import.meta.url)),'../..'),out=resolve(root,'desktop/evidence/d19');
const {directory}=JSON.parse(await readFile(resolve(root,'desktop/evidence/d18/workspace.json'),'utf8'));
const exe=resolve(root,'desktop/artifacts/windows/verdantrock-desktop-d19.exe');
const {chromium}=createRequire(resolve(process.env.CODEX_NODE_MODULES,'playwright/package.json'))('playwright');
const wait=ms=>new Promise(r=>setTimeout(r,ms));const result={date:new Date().toISOString(),exe_sha256:createHash('sha256').update(await readFile(exe)).digest('hex'),state:'starting',script_select_or_confirm_actions:0,completed:false,seal_count:0,worker_submissions:0};
let browser,child;
async function save(){await writeFile(resolve(out,'manual-receive.json'),JSON.stringify(result,null,2));}
try{const s=createServer();await new Promise(r=>s.listen(0,'127.0.0.1',r));const port=s.address().port;await new Promise(r=>s.close(r));
 child=spawn(exe,[],{cwd:resolve(root,'desktop'),windowsHide:false,stdio:'ignore',env:{...process.env,VERDANTROCK_D13_CONFIG:resolve(directory,'desktop-connection.json'),WEBVIEW2_USER_DATA_FOLDER:resolve(directory,'d19-native-manual'),WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS:`--remote-debugging-port=${port}`}});
 for(let i=0;i<100;i++){try{browser=await chromium.connectOverCDP(`http://127.0.0.1:${port}`);break;}catch{await wait(250);}}assert.ok(browser);const page=browser.contexts()[0].pages()[0];page.setDefaultTimeout(25000);await page.waitForFunction(()=>location.origin==='http://tauri.localhost'&&document.body.innerText.length>20);
 if(await page.locator('input[type=password]').count()){await page.locator('input').first().fill('D19 isolated reception');await page.locator('input[type=password]').fill('demo-only');await page.getByRole('button',{name:'进入隔离演示',exact:true}).click();}
 const read=()=>page.evaluate(async()=>(await window.__TAURI_INTERNALS__.invoke('api_acra_csv',{request:{operation:'imports'}})).data);
 await page.getByRole('link',{name:'线索采集',exact:true}).click();await page.getByRole('link',{name:'数据源管理',exact:true}).click();await page.getByRole('tab',{name:'真实多来源准备',exact:true}).click();await page.getByLabel('真实来源准备国家',{exact:true}).selectOption('SG');await page.locator('[data-acra-csv]').waitFor();const prior=new Set((await read()).items.map(r=>r.id));
 await page.getByRole('button',{name:'接收官方CSV',exact:true}).click();result.state='WAITING_FOR_USER_FILE_SELECTION_AND_EXPLICIT_CONFIRMATION';await save();console.log(result.state);
 for(let i=0;i<600;i++){if(child.exitCode!==null)break;await wait(1000);const rows=(await read()).items;const row=rows.find(r=>!prior.has(r.id)&&r.metadata?.classification==='real_official_csv'&&r.file_sha256==='f95687759df45b5fc1c1995953ba861294882f8f86d20852799c9f7de9afa547');if(row){assert.equal(row.synthetic,false);assert.equal(row.sealed,false);assert.equal(row.worker_submitted,false);result.state='REAL_OFFICIAL_CSV_PENDING_INDEPENDENT_REVIEW';result.receipt=row;result.completed=true;await page.screenshot({path:resolve(out,'screenshots/user-confirmed-real-pending.png')});await save();break;}}
 if(!result.completed){result.state='NO_NEW_REAL_RECEIPT_OBSERVED';await save();}
}catch(e){result.state='read_or_ui_error';result.error=String(e?.stack||e);await save();throw e;}
finally{if(browser)await browser.close().catch(()=>{});if(child)child.kill();}
