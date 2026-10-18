import {useEffect,useMemo,useState} from "react";
import {Modal} from "../components/ui/Modal";
import {Table,type Column} from "../components/ui/Table";
import {ExportIcon} from "../components/ui/icons";
import {api,normalizeFault,fault} from "./client";
import {ErrorNotice,useConnection,useRead} from "./connection";
import {exportFlow} from "./export-flow";
import {pageSummary} from "./view-model";
import type {ApiPage,Envelope,ExportJob,ExportSave,ExportRequest,ExportCapabilities} from "./contracts";

async function execute(request:ExportRequest):Promise<Envelope<ExportJob|ExportSave>>{
  try{
    if(!window.__TAURI_INTERNALS__)throw fault("native_export_required");
    const response=await window.__TAURI_INTERNALS__.invoke("api_export",{request}) as Envelope<ExportJob|ExportSave>;
    if(!response||response.api_version!=="lead-http.v1"||!response.data||typeof response.request_id!=="string")throw fault("invalid_export_response");
    return response;
  }catch(e){const error=normalizeFault(e);if(error.status===401)window.dispatchEvent(new CustomEvent("d13:identity-invalid",{detail:error}));throw error;}
}
export function ExportPanel({search=""}:{search?:string}){
  const {session}=useConnection();const [open,setOpen]=useState(false);
  const flow=useMemo(()=>exportFlow(session?.employee_id||"unavailable",{execute,read:api.read}),[session?.employee_id]);
  const [state,setState]=useState(flow.state);
  useEffect(()=>{setState(flow.state);return flow.subscribe(()=>setState(flow.state));},[flow]);
  const cap=useRead<ExportCapabilities>(open?{operation:"export_capabilities"}:null);
  const [offset,setOffset]=useState(0);const jobs=useRead<ApiPage<ExportJob>>(open?{operation:"exports",offset}:null);
  const attempts=useRead<ApiPage<Record<string,unknown>>>(open?{operation:"export_history"}:null);
  const [selected,setSelected]=useState<string|null>(null);
  const detail=useRead<ExportJob>(open&&selected?{operation:"export_detail",id:selected}:null);
  const audit=useRead<ApiPage<Record<string,unknown>>>(open&&selected?{operation:"export_audit",id:selected}:null);
  const [mode,setMode]=useState<"review"|"sales">("review");const [country,setCountry]=useState("SG");
  const [region,setRegion]=useState("");const [status,setStatus]=useState("");const [text,setText]=useState(search);const [limit,setLimit]=useState(100);const [seconds,setSeconds]=useState(900);
  useEffect(()=>{if(cap.data&&!cap.data.review&&cap.data.sales)setMode("sales");},[cap.data]);
  useEffect(()=>{if(state.job){setSelected(state.job.id);jobs.refresh();attempts.refresh();}},[state.job]);
  useEffect(()=>{if(state.saved){audit.refresh();attempts.refresh();}},[state.saved]);
  const refresh=()=>{cap.refresh();jobs.refresh();detail.refresh();audit.refresh();attempts.refresh();};
  const blocked=state.busy||!!state.pending||!session||!cap.data||!!cap.error||state.error?.code==="export_storage_unavailable";
  const columns:Column<ExportJob>[]=[
    {key:"created_at",title:"申请时间",width:180,render:r=>r.created_at},
    {key:"owner",title:"后台操作者",width:190,render:r=>r.owner},
    {key:"mode",title:"用途",width:90,render:r=>r.value.request.mode},
    {key:"status",title:"状态/失败原因",width:180,render:r=>r.value.error_code||r.value.status},
    {key:"count",title:"实际条数",width:90,render:r=>r.value.receipt?.exported_records??"未知"},
    {key:"scope",title:"实际范围",width:220,render:r=>JSON.stringify(r.value.request.query)},
  ];
  const job=detail.data||state.job;
  return <><button className="btn" data-export-open onClick={()=>{setOpen(true);setText(search);}}><ExportIcon size={14}/>合规导出</button>
    <Modal open={open} title="合规导出 · 隔离真实业务" width={920} onClose={()=>{if(!state.busy)setOpen(false);}}>
      <p>只读取本轮开发副本。Review用于内部审阅；Sales仍需独立资格和使用权，员工角色不代表企业可销售。文件在服务端许可复验后，由你选择本机新CSV路径保存。</p>
      <ErrorNotice error={cap.error||jobs.error||detail.error||audit.error||attempts.error||state.error}/>
      {cap.data&&<><p>服务端可申请列（每条仍需许可）：{cap.data.fields.join("、")}。</p><p>禁止字段：{cap.data.blocked_fields.join("、")}。未返回字段不补Mock。{cap.data.usage}</p></>}
      <form onSubmit={e=>{e.preventDefault();void flow.submit({operation:"create",operation_id:crypto.randomUUID(),mode,query:{country_code:country,provider:"sg_acra",limit,...(region.trim()?{region:region.trim()}:{}),...(status.trim()?{review_status:status.trim()}:{}),...(text.trim()?{text:text.trim()}:{})},expires_in_seconds:seconds});}}>
        <div className="toolbar" style={{flexWrap:"wrap"}}>
          <label>用途 <select className="select" aria-label="导出用途" value={mode} onChange={e=>setMode(e.target.value as "review"|"sales")} disabled={blocked}><option value="review" disabled={!cap.data?.review}>Review 内部审阅</option><option value="sales" disabled={!cap.data?.sales}>Sales 独立准入</option></select></label>
          <label>国家 <select className="select" aria-label="导出国家" value={country} onChange={e=>setCountry(e.target.value)} disabled={blocked}>{(cap.data?.countries||["SG"]).map(c=><option key={c}>{c}</option>)}</select></label>
          <label>来源 <select className="select" aria-label="导出来源" disabled><option>ACRA · sg_acra</option></select></label>
          <label>名称 <input className="input" aria-label="导出名称筛选" value={text} maxLength={200} onChange={e=>setText(e.target.value)} disabled={blocked}/></label>
          <label>地区 <input className="input" aria-label="导出地区筛选" placeholder="后端精确地区，可留空" value={region} maxLength={200} onChange={e=>setRegion(e.target.value)} disabled={blocked}/></label>
          <label>复核状态 <input className="input" aria-label="导出复核状态" placeholder="后端精确状态，可留空" value={status} maxLength={40} onChange={e=>setStatus(e.target.value)} disabled={blocked}/></label>
          <label>最多记录 <input className="input" aria-label="导出记录上限" type="number" min={1} max={cap.data?.max_records||100} value={limit} onChange={e=>setLimit(Number(e.target.value))} disabled={blocked}/></label>
          <label>有效秒数 <input className="input" aria-label="导出有效秒数" type="number" min={60} max={3600} value={seconds} onChange={e=>setSeconds(Number(e.target.value))} disabled={blocked}/></label>
          <button className="btn btn--primary" data-export-create type="submit" disabled={blocked||!(mode==="review"?cap.data?.review:cap.data?.sales)}>申请后台导出</button>
        </div>
      </form>
      {cap.data&&!cap.data.review&&!cap.data.sales&&<p data-export-role-denied>当前后台角色无Review或Sales导出权限。</p>}
      <button className="btn btn--sm" onClick={refresh}>刷新导出状态与历史</button>
      {state.pending&&<div className="notice notice--warning" data-export-pending>操作结果尚待确认，禁止重复申请/下载。{state.pending.operation_id}<button className="btn btn--sm" disabled={state.busy} onClick={()=>void flow.reconcile()}>查询导出操作结果</button></div>}
      {job&&<section className="drawer-section" data-export-job={job.id} data-export-state={job.value.status}>
        <div className="drawer-section__title">后台真实回执 · {job.id}</div>
        <p data-export-job-status>状态：{job.value.status}{job.value.error_code&&` / ${job.value.error_code}`}；记录：{job.value.receipt?.exported_records??"未知"}；到期：{job.value.expires_at}</p>
        <p>署名：{job.value.receipt?.attribution||"以后端回执/文件为准"}；用途：{job.value.receipt?.business_use||job.value.request.mode}</p>
        <p>SHA-256：{job.value.sha256||"未生成可下载文件"}</p>
        <button className="btn btn--primary" data-export-save disabled={blocked||job.value.status!=="completed"} onClick={()=>void flow.submit({operation:"save",operation_id:crypto.randomUUID(),export_id:job.id})}>选择位置并保存 CSV</button>
      </section>}
      {state.saved&&<p data-export-saved={state.saved.state}>{state.saved.state==="saved"?`本机文件已写入并校验：${state.saved.file_name} · ${state.saved.bytes} bytes · SHA-256 ${state.saved.sha256}`:"已取消保存，未下载或写入文件。"}</p>}
      <p>{jobs.data?pageSummary(jobs.data):"尚未取得导出历史"}；点击行查看实际范围、状态和审计。</p>
      <Table columns={columns} data={jobs.data?.items||[]} rowKey={r=>r.id} onRowClick={r=>setSelected(r.id)} resizable emptyTitle="本批暂无导出作业"/>
      <button className="btn btn--sm" disabled={!offset} onClick={()=>setOffset(Math.max(0,offset-100))}>上一批导出</button><button className="btn btn--sm" disabled={jobs.data?.next_offset==null} onClick={()=>setOffset(jobs.data!.next_offset!)}>下一批导出</button>
      <div className="drawer-section__title">所选导出审计（后台原始元信息）</div><pre style={{whiteSpace:"pre-wrap",overflowWrap:"anywhere"}}>{JSON.stringify(audit.data?.items||[],null,2)}</pre>
      <div className="drawer-section__title">本人导出尝试（含拒绝/失败，仅本批）</div><pre style={{whiteSpace:"pre-wrap",overflowWrap:"anywhere"}}>{JSON.stringify(attempts.data?.items||[],null,2)}</pre>
    </Modal></>;
}
