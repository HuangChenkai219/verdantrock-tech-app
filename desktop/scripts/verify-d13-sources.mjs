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
const desktop=resolve(dirname(fileURLToPath(import.meta.url)),'..'),repo=resolve(desktop,'..'),out=resolve(desktop,'evidence/d13');
const fixture=JSON.parse(await readFile(resolve(out,process.env.D13_WORKSPACE||'workspace.json'),'utf8')),id=fixture.workspace_id,directory=fixture.directory;
const prepared=JSON.parse(await readFile(resolve(directory,'d12-control-fixtures.json'),'utf8'));
const exe=resolve(desktop,'artifacts/windows/'+(process.env.D13_EXE||'verdantrock-desktop-d13-sources.exe'));
const {chromium}=createRequire(resolve(process.env.CODEX_NODE_MODULES,'playwright/package.json'))('playwright');
const stamp=new Date().toISOString().replace(/[:.]/g,'-'),attempt=resolve(out,'attempt-'+stamp+'.json');
const result={date:new Date().toISOString(),workspace:id,exeSha256:createHash('sha256').update(await readFile(exe)).digest('hex'),checks:{},records:{},routes:[],pageErrors:[],completed:false};
if(process.env.D13_RESUME){const old=JSON.parse(await readFile(process.env.D13_RESUME,'utf8'));assert.equal(old.exeSha256,result.exeSha256);assert.equal(old.workspace,id);Object.assign(result,{checks:old.checks,records:old.records,continued_from:process.env.D13_RESUME});}
const delay=ms=>new Promise(r=>setTimeout(r,ms));let apps=[];
await mkdir(resolve(out,'screenshots'),{recursive:true});
async function checkpoint(stage){result.stage=stage;await writeFile(attempt,JSON.stringify(result,null,2));console.log(stage);}
async function until(fn,check,n=100){let value;for(let i=0;i<n;i++){value=await fn();if(check(value))return value;await delay(200);}assert.fail(JSON.stringify(value));}
function manager(command){const r=spawnSync(resolve(repo,'.venv/Scripts/python.exe'),['-I','-X','utf8',resolve(repo,'scripts/d4_workspaces.py'),command,'--id',id,'--role','admin','--operation-id',randomUUID()],{cwd:repo,encoding:'utf8',timeout:50000,windowsHide:true});assert.equal(r.status,0,r.stdout+r.stderr);return JSON.parse(r.stdout).data;}
async function launch(role){
 const socket=createServer();await new Promise(r=>socket.listen(0,'127.0.0.1',r));const port=socket.address().port;await new Promise(r=>socket.close(r));
 const config=resolve(directory,'../'+directory.split(/[\\/]/).pop()+'_d12_'+role,'desktop-connection.json');
 const child=spawn(exe,[],{cwd:desktop,stdio:'ignore',env:{...process.env,VERDANTROCK_DEV_ROOT:repo,VERDANTROCK_DEV_ROLE:role==='admin2'?'admin':role,VERDANTROCK_D13_CONFIG:config,WEBVIEW2_USER_DATA_FOLDER:resolve(directory,'d12-webview-'+role),WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS:`--remote-debugging-port=${port}`}});
 let browser;for(let i=0;i<100;i++){try{browser=await chromium.connectOverCDP(`http://127.0.0.1:${port}`);break;}catch{await delay(250);}}assert.ok(browser,'native WebView2 required');
 const page=browser.contexts()[0].pages()[0];page.setDefaultTimeout(18000);page.on('pageerror',e=>result.pageErrors.push(e.message));await page.waitForFunction(()=>location.origin==='http://tauri.localhost'&&document.body.innerText.length>20);
 if(await page.locator('input[type=password]').count()){await page.locator('input').first().fill('D12 ISOLATED');await page.locator('input[type=password]').fill('demo-only');await page.getByRole('button',{name:'进入隔离演示',exact:true}).click();await page.locator('main').first().waitFor();await delay(500);}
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
 if(await dialog.getByLabel('审批理由',{exact:true}).count())await dialog.getByLabel('审批理由',{exact:true}).fill('D13 SYNTHETIC reception verification, independently reviewed');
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
 manager('start');let admin=await launch('admin');const researcher=await launch('researcher');
 assert.equal((await data(admin,'api_read',{operation:'session'})).role,'admin');
 await go(admin,'/leads/sources');await admin.page.getByRole('tab',{name:'真实多来源准备',exact:true}).click();const receivePanel=admin.page.locator('[data-acra-reception]');await until(()=>receivePanel.innerText(),s=>s.includes('SYNTHETIC_SEAL_VERIFIED'));assert.ok((await receivePanel.innerText()).includes('synthetic_test'));assert.ok(await receivePanel.getByRole('button',{name:'ACRA 真实采集 · 仍未授权',exact:true}).isDisabled());await shot(admin,'received-seal-before-worker');assert.ok((await receivePanel.locator('[data-datastore-preparation]').innerText()).includes('未执行，等待独立批准'));assert.ok((await receivePanel.locator('[data-pbf-preparation]').innerText()).includes('尚未取得'));result.checks.datastore_and_pbf_approval_status=true;result.checks.received_seal_real_status_ui=true;result.checks.native_connection=true;await checkpoint('native-connection');
 for(const source of ['sg_acra']){
  const record=result.records[source]||{};result.records[source]=record;if(result.checks[source+'_result_ui'])continue;
  if(!record.request_id){await panel(researcher,true);await researcher.page.getByRole('button',{name:'申请来源授权',exact:true}).click();const d=researcher.page.getByRole('dialog').filter({hasText:'来源授权申请 · 隔离技术流程'}).last();for(const [key,value] of Object.entries(prepared.sources[source].scope)){const input=d.getByLabel('scope.'+key,{exact:true});if(await input.evaluate(e=>e.tagName==='SELECT'))await input.selectOption(String(value));else await input.fill(Array.isArray(value)?JSON.stringify(value):String(value));}await d.getByLabel('maximum_requests',{exact:true}).fill('10');await d.getByLabel('maximum_daily_requests',{exact:true}).fill('10');await d.getByLabel('license_reference',{exact:true}).fill('D13 '+source+' SYNTHETIC reception only; no external authority or real source claim');await d.getByRole('button',{name:'提交申请',exact:true}).click();await until(()=>d.count(),n=>n===0);const rows=await data(researcher,'api_control',{operation:'authorizations'});const row=rows.items.find(r=>r.value.request.scope.providers[0]===source);assert.ok(row);record.request_id=row.id;await checkpoint(source+'-requested');}
  await action(admin,true,record.request_id,'批准','approved_non_executable');
  if(!record.publication_id){await panel(researcher,false);await researcher.page.getByRole('button',{name:'新建发布草稿',exact:true}).click();const d=researcher.page.getByRole('dialog').filter({hasText:'配置发布草稿'}).last();await d.getByLabel('configurations',{exact:true}).fill(JSON.stringify(prepared.sources[source].configurations));await d.getByLabel('authorization_request_id',{exact:true}).fill(record.request_id);await d.getByLabel('limits.max_requests',{exact:true}).fill('0');await d.getByRole('button',{name:'填写ACRA 精确筛选',exact:true}).click();for(const [key,value] of Object.entries(prepared.sources[source].selection)){const input=d.getByLabel('selection.'+key,{exact:true});if(await input.evaluate(e=>e.tagName==='SELECT'))await input.selectOption(String(value));else await input.fill(String(value));}await d.getByRole('button',{name:'提交草稿',exact:true}).click();await until(()=>d.count(),n=>n===0);const rows=await data(researcher,'api_control',{operation:'publications'});record.publication_id=rows.items.find(r=>r.value.draft.authorization_request_id===record.request_id)?.id;assert.ok(record.publication_id);await checkpoint(source+'-draft');}
  let row=await data(researcher,'api_control',{operation:'publication',id:record.publication_id});
  if(row.value.status==='draft')await action(researcher,false,record.publication_id,'发布前校验','validated');
  row=await data(admin,'api_control',{operation:'publication',id:record.publication_id});if(row.value.status==='validated')await action(admin,false,record.publication_id,'批准','approved');
  row=await data(admin,'api_control',{operation:'publication',id:record.publication_id});if(row.value.status==='approved')await action(admin,false,record.publication_id,'发布暂停计划','published');
  row=await data(admin,'api_control',{operation:'publication',id:record.publication_id});record.plan_id=row.value.worker_plan_id;assert.ok(record.plan_id);
  const plan=await data(admin,'api_read',{operation:'plan',id:record.plan_id});if(!plan.enabled){await openRecord(admin,false,record.publication_id);await admin.page.getByRole('button',{name:'隔离授权交接',exact:true}).click();await admin.page.getByRole('button',{name:'提交审批发布操作',exact:true}).click();await until(()=>data(admin,'api_read',{operation:'plan',id:record.plan_id}),p=>p.enabled);}
  if(!record.execution_id){await go(admin,'/leads/tasks');await admin.page.locator('tr').filter({hasText:record.plan_id}).click();await admin.page.getByRole('button',{name:'手动触发',exact:true}).click();await admin.page.getByRole('button',{name:'提交任务操作',exact:true}).click();const history=await until(()=>data(admin,'api_read',{operation:'history',plan_id:record.plan_id}),p=>p.items.some(r=>r.status==='completed'));record.execution_id=history.items.find(r=>r.status==='completed').execution_id;await checkpoint(source+'-worker-completed');}
  const run=await data(admin,'api_read',{operation:'run',id:record.execution_id});assert.equal(run.status,'completed');assert.equal(run.receipt.actual_requests,0);await go(admin,'/leads/logs');await admin.page.locator('tr').filter({hasText:record.execution_id}).click();await admin.page.getByRole('tab',{name:'编译执行结果',exact:true}).click();await until(()=>admin.page.locator('[data-compiled-run]').innerText(),s=>s.includes('ingested'));const batch=await data(admin,'api_control',{operation:'compile_run',id:record.execution_id});assert.equal(batch.ingested,true);assert.equal(batch.business_ingested,false);assert.ok(batch.persistence.committed&&batch.persistence.lead_ids.length);assert.equal(batch.storage_scope,'synthetic_test');record.batch=batch;result.checks[source+'_approved_worker']=true;result.checks[source+'_result_ui']=true;await checkpoint(source+'-completed-result');
 }

 for(const source of ['sg_acra']){
   const record=result.records[source];
   await go(admin,'/leads/database');await admin.page.getByLabel('筛选数据来源',{exact:true}).selectOption(source);await admin.page.getByRole('button',{name:'查询',exact:true}).click();
   await until(()=>admin.page.locator('tbody').innerText(),s=>s.includes('测试已持久化'));
   const list=await data(admin,'api_read',{operation:'leads',provider:source,country_code:'SG'});
   const found=list.items.filter(r=>record.batch.persistence.lead_ids.includes(r.id));assert.equal(found.length,record.batch.persistence.lead_ids.length);
   assert.ok(found.every(r=>r.storage_scope==='synthetic_test'&&r.persistence.committed));
   if(source==='osm')assert.ok(found.every(r=>!Object.keys(r.fields).length&&r.geometry===null));
   if(source==='overture')assert.ok(found.every(r=>r.fields.company_name.includes('SYNTHETIC')));
   await go(admin,'/leads/database?lead='+found[0].id);await admin.page.locator('[data-ingress-provenance]').waitFor();
   assert.ok((await admin.page.locator('[data-ingress-provenance]').innerText()).includes(record.execution_id));
   await admin.page.getByRole('tab',{name:'来源验证',exact:true}).click();await admin.page.getByText('后台来源与字段证据',{exact:true}).waitFor();
   record.query_rows=found;result.checks[source+'_database_ui']=true;await shot(admin,source+'-persisted');await checkpoint(source+'-database-ui');
 }
 const oldReceipts={};for(const source of ['sg_acra'])oldReceipts[source]=(await data(admin,'api_control',{operation:'compile_run',id:result.records[source].execution_id})).persistence;
 // Real owned supervisor/API/Worker and EXE process restart. Do not replay writes.
 for(const app of apps){await app.page.close().catch(()=>{});app.child.kill();await Promise.race([app.browser.close().catch(()=>{}),delay(1200)]);}apps=[];
 manager('stop');manager('start');admin=await launch('admin');
 for(const source of ['sg_acra']){
   const record=result.records[source];const receipt=await data(admin,'api_control',{operation:'compile_run',id:record.execution_id});assert.deepEqual(receipt.persistence,oldReceipts[source]);
   const lead=await data(admin,'api_read',{operation:'lead',id:oldReceipts[source].lead_ids[0]});assert.equal(lead.storage_scope,'synthetic_test');assert.equal(lead.persistence.committed,true);
   await go(admin,'/leads/logs?run='+record.execution_id);await admin.page.locator('[data-compiled-run]').waitFor();await admin.page.getByRole('link',{name:/查看持久化候选/}).first().click();await admin.page.locator('[data-ingress-provenance]').waitFor();await shot(admin,source+'-after-restart');
 }
 result.checks.restart_receipt_and_query=true;await checkpoint('restart-original-receipts');
 await go(admin,'/leads/sources');await admin.page.getByRole('tab',{name:'真实多来源准备',exact:true}).click();
 const statusPanel=admin.page.locator('[data-acra-reception]');await until(()=>statusPanel.innerText(),s=>s.includes('已提交')&&s.includes('1 / 0 / 0'));
 assert.ok((await statusPanel.innerText()).includes('仅测试存储'));await statusPanel.getByRole('button',{name:'刷新 ACRA 接收状态',exact:true}).click();
 const status=await data(admin,'api_control',{operation:'acra_reception'});assert.equal(status.can_execute,false);assert.ok(status.seal.synthetic);assert.equal(status.new_external_requests,0);assert.equal(status.seal.protocol,'datastore_search');assert.equal(status.datastore.maximum_requests,1);result.checks.datastore_protocol_receipt=true;result.records.reception_status=status;
 assert.equal((await raw(admin,'api_control',{operation:'acra_reception',url:'https://example.invalid'})).ok,false);
 result.checks.received_commit_counts_and_restart_status_ui=true;await shot(admin,'received-commit-after-restart');
 
 const acra=await data(admin,'api_read',{operation:'leads',country_code:'SG'});assert.equal(acra.total,1);assert.ok(acra.items.every(r=>r.synthetic));result.checks.synthetic_received_candidates_query=true;
 assert.equal((await raw(admin,'api_read',{operation:'leads',country_code:'US',provider:'all'})).error.status,403);
 assert.equal((await raw(admin,'api_read',{operation:'leads',country_code:'SG',provider:'overture&country_code=US'})).ok,false);
 const readonly=await launch('readonly');const denied=await raw(readonly,'api_control',{operation:'compile',body:{configurations:prepared.sources.sg_acra.configurations,selection:prepared.sources.sg_acra.selection,limits:prepared.sources.sg_acra.limits}});assert.equal(denied.ok,false);assert.equal(denied.error.status,403);result.records.permission_denied=denied.error;
 const readDenied=await raw(readonly,'api_control',{operation:'acra_reception'});assert.equal(readDenied.ok,false);assert.equal(readDenied.error.status,403);result.checks.permissions_and_enum=true;
 const leadId=result.records.sg_acra.batch.persistence.lead_ids[0];await go(admin,'/leads/database?lead='+leadId);await admin.page.getByRole('button',{name:'添加为客户',exact:true}).last().click();await admin.page.locator('[data-crm-admission-blocked]').waitFor();result.checks.sales_pending_crm_blocked=true;await shot(admin,'sales-pending-crm-blocked');
 assert.deepEqual(result.pageErrors,[]);result.new_external_requests=0;result.synthetic=true;result.new_real_business_ingress=false;result.completed=true;await checkpoint('complete');await writeFile(resolve(out,'e2e.json'),JSON.stringify(result,null,2));
}catch(error){result.failure=String(error.stack||error);await checkpoint('failed');for(const app of apps)await shot(app,'failure-'+stamp+'-'+app.role).catch(()=>{});throw error;}
finally{for(const app of apps){await app.page.close().catch(()=>{});app.child.kill();await Promise.race([app.browser.close().catch(()=>{}),delay(1200)]);}try{manager('stop');}catch{}}
