import { useEffect, useMemo, useRef, useState } from "react";
import { Modal } from "../components/ui/Modal";
import { Table, type Column } from "../components/ui/Table";
import { api } from "./client";
import { ErrorNotice, useConnection, useRead } from "./connection";
import { sharedReviewFlow, reviewStorage, receiptForCandidate } from "./review-flow";
import type { ApiPage, ReviewAction, ReviewCapabilities, ReviewDimension, ReviewEvent, ReviewWrite } from "./contracts";
import { pageSummary } from "./view-model";

const dimensionLabels:Record<ReviewDimension,string>={industry:"行业相关",production:"生产确认",factory:"工厂确认"};
const actionLabels:Record<ReviewAction,string>={confirm:"确认",reject:"标记不符",defer:"保留待核实",undo:"撤销最近决定"};
export function ReviewPanel({candidateId,onResult}:{candidateId:string;onResult:()=>void}){
  const {session}=useConnection();
  const capabilities=useRead<ReviewCapabilities>({operation:"review_capabilities",id:candidateId});
  const [historyOffset,setHistoryOffset]=useState(0);
  const history=useRead<ApiPage<ReviewEvent>>({operation:"registration_history",id:candidateId,offset:historyOffset});
  const flow=useMemo(()=>sharedReviewFlow(session?.employee_id||"unavailable",api,reviewStorage(session?.employee_id||"unavailable")),[session?.employee_id]);
  const [state,setState]=useState(flow.state);const callback=useRef(onResult);callback.current=onResult;
  const receipt=receiptForCandidate(state,candidateId);
  const seen=useRef("");
  useEffect(()=>{setState(flow.state);return flow.subscribe(()=>setState(flow.state));},[flow]);
  useEffect(()=>{if(receipt&&seen.current!==receipt.action_id){seen.current=receipt.action_id;capabilities.refresh();history.refresh();callback.current();}},[receipt]);
  const [dimension,setDimension]=useState<ReviewDimension>("industry");const [action,setAction]=useState<ReviewAction|null>(null);
  const [auditEvent,setAuditEvent]=useState<ReviewEvent|null>(null);
  const [reason,setReason]=useState("");const [url,setUrl]=useState("");const [basis,setBasis]=useState("");const [rights,setRights]=useState<ReviewWrite['rights_status']>("unknown");
  const cap=capabilities.data;
  const selectedDimension=cap?.dimensions.includes(dimension)?dimension:cap?.dimensions[0];
  const unavailable=state.busy||!!state.pending||!session||!cap||!!cap.blocked_reason||!!capabilities.error||state.error?.code==="review_storage_unavailable";
  const close=()=>{if(!state.busy)setAction(null);};
  async function submit(){
    if(!action||unavailable||!reason.trim())return;
    const target=action==="undo"?cap!.undo_dimension:selectedDimension;if(!target)return;
    const request:ReviewWrite={operation:"registration_review",candidate_id:candidateId,operation_id:crypto.randomUUID(),expected_revision:cap!.revision,action,dimension:target,reason,evidence_url:url.trim()||null,rights_status:rights,rights_basis:basis};
    await flow.submit(request);setAction(null);
    // A rejection may mean another reviewer changed the version. Read again; never repeat POST.
    if(!flow.state.receipt){capabilities.refresh();history.refresh();callback.current();}
  }
  const columns:Column<ReviewEvent>[]=[
    {key:"created_at",title:"操作时间",width:170,render:r=>r.created_at},
    {key:"actor",title:"后台操作者",width:180,render:r=>r.actor},
    {key:"action",title:"动作",width:130,render:r=>r.action},
    {key:"reason",title:"理由",width:230,render:r=>r.reason},
    {key:"reverses_action_id",title:"撤销关联",width:200,render:r=>r.reverses_action_id||"—"},
  ];
  return <section className="drawer-section" data-review-panel={candidateId}>
    <div className="drawer-section__title">人工复核 · 隔离真实写入</div>
    <p>仅修改本轮开发副本，不改变正式判断或销售资格。确认必须提供独立证据与许可依据；登记候选本身不能证明生产或工厂。</p>
    <ErrorNotice error={capabilities.error||history.error||((state.candidateId===candidateId||state.pending||state.error?.code==="review_storage_unavailable")?state.error:null)}/>
    {cap?.blocked_reason&&<div className="notice notice--warning" role="alert" data-review-blocked={cap.blocked_reason}>后台不允许当前身份操作：{cap.blocked_reason}</div>}
    <div className="review-actions">
      <select className="select" aria-label="复核维度" value={selectedDimension||""} disabled={unavailable} onChange={e=>setDimension(e.target.value as ReviewDimension)}>
        {!selectedDimension&&<option value="">无可用维度</option>}{cap?.dimensions.map(value=><option key={value} value={value}>{dimensionLabels[value]}</option>)}
      </select>
      {cap?.actions.map(value=><button key={value} className={`btn btn--sm ${value==="confirm"?"btn--primary":""}`} disabled={unavailable} data-review-action={value} onClick={()=>{setReason("");setUrl("");setBasis("");setRights("unknown");setAction(value);}}>{actionLabels[value]}</button>)}
      <button className="btn btn--sm" data-review-action="undo" disabled={unavailable||!cap?.undo_dimension} onClick={()=>{setReason("");setUrl("");setBasis("");setRights("unknown");setAction("undo");}}>撤销最近决定</button>
    </div>
    <p>当前版本：<span data-review-revision>{cap?.revision||"未知"}</span> · 销售准入操作未接入</p>
    {state.pending&&<div className="notice notice--warning" data-review-pending role="status">提交结果尚未确认，禁止重发。操作键：{state.pending.operation_id}；候选：{state.pending.candidate_id}。未查到回执也不代表未执行。<button className="btn btn--sm" disabled={state.busy||!session} onClick={()=>void flow.reconcile()}>查询提交结果</button></div>}
    {receipt&&<div className="notice" role="status" data-review-receipt={receipt.action_id}>后台成功回执 · {receipt.action_id}{receipt.replayed?" · 已有回执":""} · 行业：{receipt.industry_confirmation||"未知"} · 生产：{receipt.production_confirmation||"未知"} · 工厂：{receipt.factory_confirmation||"未知"} · request_id: {state.requestId}</div>}
    <div className="drawer-section__title" style={{marginTop:16}}>后台人工复核与撤销审计</div>
    <p>{history.data?pageSummary(history.data):"尚未取得审计历史"}；当前有界批次，未知总量不填零。</p>
    <button className="btn btn--sm" onClick={()=>{capabilities.refresh();history.refresh();callback.current();}}>刷新复核状态与历史</button>
    <Table columns={columns} data={history.data?.items||[]} rowKey={r=>r.action_id} onRowClick={setAuditEvent} resizable emptyTitle={history.loading?"正在读取审计":"本批无复核记录"} emptyDesc="复核与销售资格相互独立"/>
    <button className="btn btn--sm" disabled={!historyOffset} onClick={()=>setHistoryOffset(Math.max(0,historyOffset-(history.data?.limit||100)))}>上一批复核历史</button><button className="btn btn--sm" disabled={history.data?.next_offset==null} onClick={()=>setHistoryOffset(history.data!.next_offset!)}>下一批复核历史</button>
    <p className="toolbar__meta">点击审计行查看完整时间、操作者、理由和撤销引用。</p>
    <Modal open={!!auditEvent} title="后台复核审计详情" onClose={()=>setAuditEvent(null)} width={480}>
      <dl className="kv">{auditEvent&&[["动作编号",auditEvent.action_id],["操作时间",auditEvent.created_at],["后台操作者",auditEvent.actor],["动作",auditEvent.action],["理由",auditEvent.reason],["独立证据网址",auditEvent.evidence_url||"—"],["撤销原动作",auditEvent.reverses_action_id||"—"]].map(([label,value])=><div key={label} style={{display:"contents"}}><dt>{label}</dt><dd style={{whiteSpace:"pre-wrap",overflowWrap:"anywhere"}}>{value}</dd></div>)}</dl>
    </Modal>
    <Modal open={!!action} title={`${action?actionLabels[action]:"复核"} · ${dimensionLabels[(action==="undo"?cap?.undo_dimension:selectedDimension)||"industry"]}`} onClose={close} width={480}>
      <form onSubmit={event=>{event.preventDefault();void submit();}}>
        <p>后台身份：{session?.employee_id}；版本：{cap?.revision}。提交后以后台实际回执为准。</p>
        <label>操作理由<input className="input" aria-label="操作理由" value={reason} maxLength={1000} required disabled={state.busy} onChange={e=>setReason(e.target.value)}/></label>
        {action!=="undo"&&<><label>独立证据网址<input className="input" type="url" aria-label="独立证据网址" value={url} maxLength={2048} required={action==="confirm"} onChange={e=>setUrl(e.target.value)}/></label>
          <label>证据使用权<select className="select" aria-label="证据使用权" value={rights} onChange={e=>setRights(e.target.value as ReviewWrite['rights_status'])}><option value="unknown">未知</option><option value="permitted">已获许可</option><option value="denied">不允许</option><option value="contract_required">需要合同</option></select></label>
          <label>许可依据<input className="input" aria-label="许可依据" value={basis} maxLength={500} required={action==="confirm"} onChange={e=>setBasis(e.target.value)}/></label></>}
        <p>本界面不会访问证据网站，也不会自动确认其他维度。</p>
        <button type="submit" className="btn btn--primary" disabled={unavailable||!reason.trim()}>{state.busy?"提交中…":"提交后台复核"}</button>
      </form>
    </Modal>
  </section>;
}
