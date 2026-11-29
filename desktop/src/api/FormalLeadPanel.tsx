import {useState} from 'react';
import {Link} from 'react-router-dom';
import {api, fault, normalizeFault} from './client';
import {ErrorNotice, useConnection, useRead} from './connection';
import type {ApiFault, Envelope, FormalLeadAdmission, FormalLeadDto} from './contracts';
import {LeadCustomerPanel} from './LeadCustomerPanel';

type Receipt = {id:string; enterprise_id:string; operation_id:string; status:'committed'; revision:string};
const labels: Record<string,string> = {
  source_not_available:'当前来源证据不可用', identity_conflict:'企业身份存在冲突',
  identity_unconfirmed:'企业身份仍需复核', commercial_evidence_missing:'缺少足够的商业相关证据',
  lead_destination_rights_required:'正式线索用途尚未获准', crm_destination_rights_required:'CRM 用途尚未获准',
};

function verify(value: unknown, enterpriseId: string, operation: string): Receipt {
  const data=(value as Envelope<Receipt>)?.data;
  if ((value as Envelope<Receipt>)?.api_version!=='lead-http.v1' || data?.enterprise_id!==enterpriseId
      || data?.operation_id!==operation || data?.status!=='committed' || typeof data?.id!=='string') {
    throw fault('formal_admission_result_unknown');
  }
  return data;
}

export function FormalAdmissionPanel({enterpriseId}:{enterpriseId:string}) {
  const {session}=useConnection();
  const preview=useRead<FormalLeadAdmission>(session ? {operation:'formal_lead_admission',id:enterpriseId} : null);
  const storageKey=`formal-admission:${session?.employee_id}:${enterpriseId}`;
  const [pending,setPending]=useState<string|null>(()=>localStorage.getItem(storageKey));
  const [receipt,setReceipt]=useState<Receipt|null>(null);
  const [error,setError]=useState<ApiFault|null>(null);
  const [busy,setBusy]=useState(false);
  const [confirmed,setConfirmed]=useState(false);

  function finish(data:Receipt) {
    localStorage.removeItem(storageKey);
    setReceipt(data);setPending(null);setConfirmed(false);
  }

  async function admit() {
    if (!window.__TAURI_INTERNALS__ || pending || !session || !confirmed || !preview.data?.eligible
        || typeof preview.data.revision!=='string' || !/^[a-f0-9]{64}$/.test(preview.data.revision)) return;
    setError(null);setBusy(true);
    const operation=crypto.randomUUID();
    try {
      localStorage.setItem(storageKey,operation);
      setPending(operation);
      const result=await window.__TAURI_INTERNALS__.invoke('api_review',{request:{operation:'formal_lead_admit',
        id:enterpriseId,operation_id:operation,expected_revision:preview.data.revision,confirmed:true}});
      finish(verify(result,enterpriseId,operation));
    } catch (problem) {
      const failure=normalizeFault(problem);
      if ([401,403,409,422,428].includes(failure.status)) {
        localStorage.removeItem(storageKey);setPending(null);setConfirmed(false);preview.refresh();
      }
      setError(failure);
    } finally {setBusy(false);}
  }

  async function queryReceipt() {
    if (!pending) return;
    setError(null);setBusy(true);
    try {finish(verify(await api.read<Receipt>({operation:'formal_lead_operation',id:pending}),enterpriseId,pending));}
    catch (problem) {setError(normalizeFault(problem));}
    finally {setBusy(false);}
  }

  return <section className="card fusion-score" aria-label="正式线索准入">
    <h3>正式线索准入</h3>
    <ErrorNotice error={error||preview.error}/>
    {preview.data?.blocked_reason && <p>{labels[preview.data.blocked_reason]||'尚未满足准入条件'}</p>}
    {receipt && <p role="status">已提交。<Link className="link" to="/leads/database?scope=formal">查看正式线索</Link></p>}
    {pending && <><p>有待确认的准入操作，请先查询回执。</p><button className="btn" disabled={busy} onClick={()=>void queryReceipt()}>查询准入回执</button></>}
    {preview.data?.eligible && !pending && !receipt && <>
      <label><input type="checkbox" checked={confirmed} onChange={e=>setConfirmed(e.target.checked)}/>确认将获准登记字段纳入正式线索</label>
      <button className="btn btn--primary" disabled={!confirmed||busy} onClick={()=>void admit()}>纳入正式线索</button>
    </>}
  </section>;
}

type Page={items:FormalLeadDto[];next_offset:number|null;total:number|null;partial:boolean};
export function FormalLeadPanel() {
  const {session}=useConnection();
  const [text,setText]=useState('');
  const [query,setQuery]=useState('');
  const [offset,setOffset]=useState(0);
  const page=useRead<Page>(session?.countries.includes('SG')?{operation:'formal_leads',country_code:'SG',offset,limit:30,text:query}:null,15000);
  return <section className="card" aria-label="正式线索">
    <h2>正式线索</h2>
    <form className="toolbar" onSubmit={e=>{e.preventDefault();setQuery(text.trim());setOffset(0);}}>
      <input className="input" aria-label="正式线索企业名称" value={text} maxLength={200} onChange={e=>setText(e.target.value)}/>
      <button className="btn" type="submit">搜索正式线索</button><button className="btn" type="button" onClick={page.refresh}>刷新</button>
    </form>
    <ErrorNotice error={page.error}/>
    {page.loading && <p role="status">正在读取正式线索…</p>}
    {page.data?.items.length===0 && <p>当前没有符合条件的正式线索。</p>}
    <ul className="fusion-detail__locations">{page.data?.items.map(row=><li key={row.id}>
      <strong>{row.name||'资料需要重新核验'}</strong><p>新加坡 · {row.state==='converted'?'已转为客户':row.state==='prospect'?'待开发':'待重新核验'}</p>
      <time>{new Date(row.admitted_at).toLocaleDateString('zh-CN')}</time>
      {row.crm_eligible?<LeadCustomerPanel leadId={row.id}/>:<p>当前资料没有适用的客户库写入权。</p>}
    </li>)}</ul>
    <div className="toolbar"><button className="btn" disabled={!offset} onClick={()=>setOffset(Math.max(0,offset-30))}>上一页</button>
      <button className="btn" disabled={page.data?.next_offset==null} onClick={()=>setOffset(page.data!.next_offset!)}>下一页</button></div>
  </section>;
}
