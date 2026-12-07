import {useState} from 'react';
import {Link} from 'react-router-dom';
import {api, fault, normalizeFault} from './client';
import {ErrorNotice, useConnection, useRead} from './connection';
import type {ApiFault, Envelope, FormalFollowup, FormalFollowupPage, FormalLeadAdmission, FormalLeadDto,
  FollowUpOutcome, FollowUpPriority, FollowUpStage} from './contracts';
import {LeadCustomerPanel} from './LeadCustomerPanel';

type Receipt = {id:string; enterprise_id:string; operation_id:string; status:'committed'; revision:string};
const labels: Record<string,string> = {
  source_not_available:'当前来源证据不可用', identity_conflict:'企业身份存在冲突',
  identity_unconfirmed:'企业身份仍需复核', commercial_evidence_missing:'缺少足够的商业相关证据',
  lead_destination_rights_required:'正式线索用途尚未获准', crm_destination_rights_required:'CRM 用途尚未获准',
  independent_business_evidence_required:'缺少已核实且获准使用的经营场所证据',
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

const stages:Record<FollowUpStage,string>={new:'待跟进',contacted:'已联系',qualifying:'跟进核实',waiting:'等待回复',closed:'结束跟进'};
const priorities:Record<FollowUpPriority,string>={low:'低',normal:'普通',high:'高'};
const outcomes:Record<FollowUpOutcome,string>={internal_review:'内部复核',contact_made:'已取得联系',no_reply:'暂未回复',
  meeting:'已安排会谈',qualified:'商业条件已核实',closed:'已结束跟进'};
type FollowupReceipt={id:string;lead_id:string;operation_id:string;status:'committed';recorded_at:string};

function FormalFollowupEditor({leadId,onChanged}:{leadId:string;onChanged:()=>void}) {
  const {session}=useConnection();
  const storageKey=`formal-followup:${session?.employee_id}:${leadId}`;
  const [offset,setOffset]=useState(0);
  const history=useRead<FormalFollowupPage>({operation:'formal_followups',id:leadId,offset,limit:10});
  const [draft,setDraft]=useState<Partial<FormalFollowup>>({});
  const [pending,setPending]=useState<string|null>(()=>localStorage.getItem(storageKey));
  const [error,setError]=useState<ApiFault|null>(null);
  const [busy,setBusy]=useState(false);
  const [saved,setSaved]=useState(false);
  const stage=draft.stage??history.data?.stage??'new';
  const priority=draft.priority??history.data?.priority??'normal';
  const due=draft.next_followup_on===undefined?history.data?.next_followup_on??null:draft.next_followup_on;

  function finish(result:unknown, operation:string) {
    const envelope=result as Envelope<FollowupReceipt>;
    const data=envelope?.data;
    if(envelope?.api_version!=='lead-http.v1'||data?.lead_id!==leadId||data.operation_id!==operation
      ||data.status!=='committed'||typeof data.id!=='string'||typeof data.recorded_at!=='string') {
      throw fault('formal_followup_result_unknown');
    }
    localStorage.removeItem(storageKey);
    setPending(null);setDraft({});setSaved(true);setOffset(0);history.refresh();onChanged();
  }

  async function submit() {
    if(!window.__TAURI_INTERNALS__||busy||pending||!history.data?.writable||!draft.outcome) return;
    const operation=crypto.randomUUID();
    setBusy(true);setError(null);setSaved(false);
    try {
      localStorage.setItem(storageKey,operation);
      setPending(operation);
      const result=await window.__TAURI_INTERNALS__.invoke('api_review',{request:{operation:'formal_followup_record',
        id:leadId,operation_id:operation,expected_revision:history.data.revision,stage,priority,
        outcome:draft.outcome,next_followup_on:due}});
      finish(result,operation);
    } catch (problem) {
      const failure=normalizeFault(problem);
      if([401,403,409,422,428].includes(failure.status) && failure.code!=='operation_conflict') {
        localStorage.removeItem(storageKey);setPending(null);history.refresh();
      }
      setError(failure);
    } finally {setBusy(false);}
  }

  async function queryReceipt() {
    if(!pending||busy) return;
    setBusy(true);setError(null);
    try {finish(await api.read<FollowupReceipt>({operation:'formal_followup_operation',id:pending}),pending);}
    catch(problem){setError(normalizeFault(problem));}
    finally {setBusy(false);}
  }

  return <section aria-label="正式线索跟进">
    <ErrorNotice error={error||history.error}/>
    {history.loading&&<p role="status">正在读取跟进记录…</p>}
    {saved&&<p role="status">已保存跟进记录。</p>}
    {pending&&<button className="btn" type="button" disabled={busy} onClick={()=>void queryReceipt()}>查询跟进回执</button>}
    {history.data?.writable&&!pending&&<form onSubmit={event=>{event.preventDefault();void submit();}}>
      <div className="toolbar">
        <label>跟进状态<select value={stage} onChange={event=>setDraft({...draft,stage:event.target.value as FollowUpStage})}>
          {Object.entries(stages).map(([key,label])=><option key={key} value={key}>{label}</option>)}
        </select></label>
        <label>优先级<select value={priority} onChange={event=>setDraft({...draft,priority:event.target.value as FollowUpPriority})}>
          {Object.entries(priorities).map(([key,label])=><option key={key} value={key}>{label}</option>)}
        </select></label>
        <label>跟进结果<select required value={draft.outcome??''} onChange={event=>setDraft({...draft,outcome:(event.target.value||undefined) as FollowUpOutcome|undefined})}>
          <option value="">选择结果</option>
          {Object.entries(outcomes).map(([key,label])=><option key={key} value={key}>{label}</option>)}
        </select></label>
        <label>下次跟进<input type="date" className="input" value={due??''} onChange={event=>setDraft({...draft,next_followup_on:event.target.value||null})}/></label>
        <button className="btn btn--primary" type="submit" disabled={busy||!draft.outcome}>保存跟进记录</button>
      </div>
    </form>}
    {history.data&&<>{history.data.items.length===0?<p>暂无跟进记录。</p>:<ul>
      {history.data.items.map(item=><li key={item.id}><time>{new Date(item.recorded_at).toLocaleString('zh-CN')}</time>
        {' · '}{outcomes[item.outcome]}{' · '}{stages[item.stage]}{' · 优先级'}{priorities[item.priority]}
        {item.next_followup_on&&` · 下次跟进 ${item.next_followup_on}`}</li>)}
    </ul>}
    {(offset>0||history.data.next_offset!==null)&&<div className="toolbar">
      <button className="btn" type="button" disabled={!offset} onClick={()=>setOffset(Math.max(0,offset-10))}>上一页跟进</button>
      <button className="btn" type="button" disabled={history.data.next_offset===null} onClick={()=>setOffset(history.data!.next_offset!)}>下一页跟进</button>
    </div>}</>}
  </section>;
}

function FormalFollowupDetails({leadId,onChanged}:{leadId:string;onChanged:()=>void}) {
  const [open,setOpen]=useState(false);
  return <details onToggle={event=>setOpen(event.currentTarget.open)}>
    <summary>跟进与历史</summary>
    {open&&<FormalFollowupEditor leadId={leadId} onChanged={onChanged}/>}
  </details>;
}

type Page={items:FormalLeadDto[];next_offset:number|null;total:number|null;partial:boolean;export_blocked_reason?:'export_denied'};

type BatchAdmissionPreview={revision:string;assessed:number;eligible:number;existing:number;blocked:Record<string,number>;writable:boolean};
type BatchAdmissionReceipt={action:string;operation_id:string;admitted:number;status:string};

function FormalBatchAdmission({ownerId,onChanged}:{ownerId:string;onChanged:()=>void}) {
  const storageKey=`formal-batch-admission:${ownerId}`;
  const [pending,setPending]=useState(()=>localStorage.getItem(storageKey));
  const [error,setError]=useState<ApiFault|null>(null);
  const [busy,setBusy]=useState(false);
  const [admitted,setAdmitted]=useState<number|null>(null);
  const preview=useRead<BatchAdmissionPreview>({operation:'formal_batch_admission'});
  const data=preview.data;

  function finish(result:unknown, operation:string) {
    const envelope=result as Envelope<BatchAdmissionReceipt>;
    const receipt=envelope?.data;
    if(envelope?.api_version!=='lead-http.v1'||receipt?.action!=='formal_lead_batch_admitted'
      ||receipt.operation_id!==operation||receipt.status!=='committed'||!Number.isSafeInteger(receipt.admitted)||receipt.admitted<1) {
      throw fault('formal_batch_admission_result_unknown');
    }
    localStorage.removeItem(storageKey);
    setPending(null);setAdmitted(receipt.admitted);preview.refresh();onChanged();
  }

  async function submit() {
    if(!window.__TAURI_INTERNALS__||!data?.writable||data.eligible<1||busy||pending) return;
    const operation=crypto.randomUUID();
    setBusy(true);setError(null);setAdmitted(null);
    try {
      localStorage.setItem(storageKey,operation);
      setPending(operation);
      const result=await window.__TAURI_INTERNALS__.invoke('api_review',{request:{operation:'formal_batch_admit',
        operation_id:operation,expected_revision:data.revision,confirmed:true}});
      finish(result,operation);
    } catch(problem) {
      const failure=normalizeFault(problem);
      if([401,403,409,422,428].includes(failure.status)&&failure.code!=='operation_conflict') {
        localStorage.removeItem(storageKey);setPending(null);preview.refresh();
      }
      setError(failure);
    } finally {setBusy(false);}
  }

  async function recover() {
    if(!pending||busy) return;
    setBusy(true);setError(null);
    try {finish(await api.read<BatchAdmissionReceipt>({operation:'formal_batch_admission_operation',id:pending}),pending);}
    catch(problem) {setError(normalizeFault(problem));}
    finally {setBusy(false);}
  }

  return <section aria-label="批量准入">
    <ErrorNotice error={error||preview.error}/>
    {preview.loading&&<p role="status">正在核验候选及业务去向权限…</p>}
    {data&&<><p>核验 {data.assessed} 家 · 符合条件 {data.eligible} 家 · 已有线索 {data.existing} 家</p>
      {Object.entries(data.blocked).map(([reason,count])=><p key={reason}>{labels[reason]||'候选需要复核'} · {count} 家</p>)}
      {data.writable&&data.eligible>0&&!pending&&<button type="button" className="btn btn--primary"
        disabled={busy||preview.loading} onClick={()=>void submit()}>确认准入 {data.eligible} 家企业</button>}
    </>}
    {admitted!==null&&<p role="status">已新增 {admitted} 条正式线索。</p>}
    {pending&&<button type="button" className="btn" disabled={busy} onClick={()=>void recover()}>查询批量准入回执</button>}
  </section>;
}

export function FormalLeadPanel() {
  const {session}=useConnection();
  const [text,setText]=useState('');
  const [query,setQuery]=useState('');
  const [stage,setStage]=useState<FollowUpStage|''>('');
  const [priority,setPriority]=useState<FollowUpPriority|''>('');
  const [sort,setSort]=useState<'newest'|'priority'>('newest');
  const [offset,setOffset]=useState(0);
  const [admissionOpen,setAdmissionOpen]=useState(false);
  const page=useRead<Page>(session?.countries.includes('SG')?{operation:'formal_leads',country_code:'SG',offset,limit:30,
    text:query,stage:stage||undefined,priority:priority||undefined,sort}:null,15000);
  return <section className="card" aria-label="正式线索">
    <h2>正式线索</h2>
    <form className="toolbar" onSubmit={e=>{e.preventDefault();setQuery(text.trim());setOffset(0);}}>
      <input className="input" aria-label="正式线索企业名称" value={text} maxLength={200} onChange={e=>setText(e.target.value)}/>
      <label>跟进状态筛选<select value={stage} onChange={event=>{setStage(event.target.value as FollowUpStage|'');setOffset(0);}}>
        <option value="">全部跟进状态</option>{Object.entries(stages).map(([key,label])=><option key={key} value={key}>{label}</option>)}
      </select></label>
      <label>优先级筛选<select value={priority} onChange={event=>{setPriority(event.target.value as FollowUpPriority|'');setOffset(0);}}>
        <option value="">全部优先级</option>{Object.entries(priorities).map(([key,label])=><option key={key} value={key}>{label}</option>)}
      </select></label>
      <label>正式线索排序<select value={sort} onChange={event=>{setSort(event.target.value as 'newest'|'priority');setOffset(0);}}>
        <option value="newest">最近准入</option><option value="priority">优先级</option>
      </select></label>
      <button className="btn" type="submit">搜索正式线索</button><button className="btn" type="button" onClick={page.refresh}>刷新</button>
    </form>
    <ErrorNotice error={page.error}/>
    {session?.role==='admin'&&session.countries.includes('SG')&&<details onToggle={event=>setAdmissionOpen(event.currentTarget.open)}>
      <summary>批量准入正式线索</summary>
      {admissionOpen&&<FormalBatchAdmission key={session.employee_id} ownerId={session.employee_id} onChanged={page.refresh}/>}
    </details>}
    {page.data?.export_blocked_reason==='export_denied' && <p>正式线索的 CSV 导出尚未获准。</p>}
    {page.loading && <p role="status">正在读取正式线索…</p>}
    {page.data?.partial && <p role="status">搜索、筛选或排序仅覆盖最近 1,000 条正式线索。</p>}
    {page.data?.items.length===0 && <p>当前没有符合条件的正式线索。</p>}
    <ul className="fusion-detail__locations">{page.data?.items.map(row=><li key={row.id}>
      <strong>{row.name||'资料需要重新核验'}</strong><p>新加坡 · {row.state==='converted'?'已转为客户':row.state==='prospect'?'待开发':'待重新核验'}</p>
      <time>{new Date(row.admitted_at).toLocaleDateString('zh-CN')}</time>
      {row.follow_up_stage&&row.follow_up_priority&&<p>{stages[row.follow_up_stage]} · 优先级{priorities[row.follow_up_priority]}</p>}
      {row.state!=='needs_recheck'&&session?.role==='admin'&&<FormalFollowupDetails leadId={row.id} onChanged={page.refresh}/>}
      {row.crm_eligible?<LeadCustomerPanel leadId={row.id}/>:<p>当前资料没有适用的客户库写入权。</p>}
    </li>)}</ul>
    <div className="toolbar"><button className="btn" disabled={!offset} onClick={()=>setOffset(Math.max(0,offset-30))}>上一页</button>
      <button className="btn" disabled={page.data?.next_offset==null} onClick={()=>setOffset(page.data!.next_offset!)}>下一页</button></div>
  </section>;
}
