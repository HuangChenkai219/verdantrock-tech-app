import {useState} from 'react';
import {fault, normalizeFault} from './client';
import {useConnection} from './connection';
import type {Envelope} from './contracts';

type Outcome = {state:string; error?:string|null; requests?:number|null; fields?:number|null};
const descriptions: Record<string,string> = {
  website_collection_rights_required:'此企业尚无经审计的官网采集和留存许可。',
  website_collection_multiple_sites:'此企业有多个现行官网许可，需先明确本次适用范围。',
  normal_mode_required:'请在正常开发模式核验官网。',
  unsafe_resume:'工作区有在途或待对账任务。',
  needs_reconciliation:'本次官网请求待对账。',
  authorized_not_started:'审阅已记录，当前没有可确认的执行回执。',
  approval_missing:'未找到此操作的批准。',
  cancelled:'本次已取消。',
  queued:'本次已登记，等待执行。',
  running:'本次正在运行。',
};

async function readWebsite(action:'status'|'collect'|'receipt', enterpriseId:string, operationId?:string) {
  const bridge=window.__TAURI_INTERNALS__;
  if (!bridge) throw fault('native_bridge_required');
  const result=await bridge.invoke('api_workspace',{request:{operation:'sg_website',action,
    enterprise_id:enterpriseId, ...(operationId?{operation_id:operationId}:{})}}) as Envelope<Outcome>;
  if (result?.api_version!=='lead-http.v1' || typeof result.data?.state!=='string') throw fault('contract_mismatch');
  return result.data;
}

export function WebsiteEnrichmentPanel({enterpriseId,onChanged}:{enterpriseId:string;onChanged:()=>void}) {
  const {session}=useConnection();
  const key=`website-enrichment:${session?.employee_id}:${enterpriseId}`;
  const [pending,setPending]=useState(()=>localStorage.getItem(key));
  const [status,setStatus]=useState<Outcome|null>(null);
  const [outcome,setOutcome]=useState<Outcome|null>(null);
  const [error,setError]=useState<string|null>(null);
  const [busy,setBusy]=useState(false);
  const available=!!window.__TAURI_INTERNALS__ && !!session?.countries.includes('SG');

  async function run(action:'status'|'collect'|'receipt') {
    if (!available || busy || (action==='collect' && (pending || status?.state!=='ready')) ||
        (action==='receipt' && !pending)) return;
    setBusy(true);setError(null);
    let operation=action==='receipt'?pending:undefined;
    try {
      if (action==='collect') {
        operation=crypto.randomUUID();
        localStorage.setItem(key,operation);setPending(operation);
      }
      const result=await readWebsite(action,enterpriseId,operation??undefined);
      if (action==='status') {setStatus(result);return;}
      setOutcome(result);
      if (['completed','partial','failed','cancelled','approval_missing'].includes(result.state)) {
        localStorage.removeItem(key);setPending(null);setStatus(null);
        if (result.state==='completed' || result.state==='partial') onChanged();
      }
    } catch (problem) {
      setError(normalizeFault(problem).code);
    } finally {setBusy(false);}
  }

  return <section className="card fusion-score" aria-label="企业官网补全">
    <h3>企业官网补全</h3>
    {!available && <p>请用已登录的新加坡业务桌面会话检查官网许可。</p>}
    {error && <p role="alert">官网操作暂不可用。{descriptions[error]||error}</p>}
    {status?.state==='ready' && <p>已有符合范围的官网许可，本次最多 {status.requests} 次请求。</p>}
    {status && status.state!=='ready' && <p role="status">{descriptions[status.error||'']||'当前无法补全官网。'}</p>}
    {outcome && <p role="status">{['completed','partial'].includes(outcome.state)
      ? `已用 ${outcome.requests} 次请求，${outcome.fields} 个字段待复核。`
      : descriptions[outcome.error||'']||descriptions[outcome.state]||'本次未完成，请查看回执。'}</p>}
    {available && <div className="toolbar">
      <button type="button" className="btn" disabled={busy} onClick={()=>void run('status')}>检查官网许可</button>
      {status?.state==='ready' && !pending && <button type="button" className="btn btn--primary" disabled={busy}
        onClick={()=>void run('collect')}>审阅并补全官网</button>}
      {pending && <button type="button" className="btn" disabled={busy}
        onClick={()=>void run('receipt')}>查询补全回执</button>}
    </div>}
  </section>;
}
