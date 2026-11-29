import { useState } from "react";
import { api, fault, normalizeFault } from "./client";
import { ErrorNotice, useConnection, useRead } from "./connection";
import type { ApiFault } from "./contracts";
import { automationCommand, expandAcraQueries, standingAllows, type AcraStandingStatus } from "./acraAutomation";

type Dataset = {shard:string; name:string; schema_status:string; rights_status:string};
type Industry = {code:string; category:string; priority:string; title:string; mismatch_risk:string};
type Selection = "primary" | "secondary" | "either";
type Batch = {
  batch_id:string;
  counts:{planned:number;waiting_budget:number};
  worst_case:{api:number;files:number;full_plan_fits_batch:boolean};
  tasks:{execution_id:string;shard:string;code:string;side:Selection;priority:string;status:string}[];
  daily_balance_verified:boolean;
  remaining_internal_daily_requests:number|null;
};
const sides = {primary:"主要行业",secondary:"次要行业",either:"主要或次要行业"};
type Control = "pause" | "resume" | "stop";
type LiveBatch = {
  batch_id:string; state:string; maximum_requests:number; actual_requests:number; actual_cost_microusd:number;
  completeness:string; trigger?:string; started_at?:string; excluded?:Record<string,string>;
  resume_not_before?:string;
  candidate_totals:{new:number; duplicate:number; conflict:number; updated:number};
  children:{execution_id:string;shard:string;code?:string;side?:Exclude<Selection,"either">;status:string;error:string|null;observations:number;requests:number;committed:boolean;completeness:string}[];
};
type LiveStatus = AcraStandingStatus & { batch:LiveBatch|null; history?:LiveBatch[]; cooldown?:{not_before:string|null}|null;
  internal_daily:{maximum:number;used:number;remaining:number;resets_at:string} };
type LiveCommand = {operation:"acra_collection_start";shards:string[];records:number;daily:number}
  | {operation:"acra_collection_control";batch_id:string;operation_id:string;control:Control};
const states:Record<string,string> = {queued:"待执行",running:"执行中",paused:"已暂停",stopped:"已停止",
  completed:"已完成",partial:"部分完成",succeeded:"成功",failed:"失败",needs_reconciliation:"待对账",
  expired:"授权已到期",source_blocked:"来源请求已暂停",cancelled:"已取消",blocked:"执行受阻",
  pausing:"正在暂停",stopping:"正在停止",closed_unresolved:"已终结 · 结果未知",excluded:"暂无可执行分片",
  waiting_budget:"等待 UTC 日额度",authorization_blocked:"授权失效",UNKNOWN:"完整性未确认",
  COMPLETE:"完整",PARTIAL:"部分完成",OVER_LIMIT:"超出限制",TRUNCATED:"结果截断"};
const errors:Record<string,string> = {request_budget:"等待内部额度",source_rights:"数据使用权失效",
  rate_limit_busy:"来源限流",api_http_error:"来源 HTTP 异常",unsafe_resume:"需要核对原执行记录"};

function toggle(values:string[], id:string) {
  return values.includes(id) ? values.filter(value=>value!==id) : [...values,id];
}

export function AcraBatchPanel() {
  const catalog=useRead<{datasets:Dataset[];industries:Industry[]}>({operation:"acra_batch_catalog"});
  const {session}=useConnection();
  const owner=session?.role==="admin"&&session.countries.includes("SG");
  const status=useRead<LiveStatus>(owner?{operation:"acra_batch_status"}:null,3000);
  const [shards,setShards]=useState<string[]>([]);
  const [codes,setCodes]=useState<string[]>(["23951"]);
  const [side,setSide]=useState<Selection>("primary");
  const [records,setRecords]=useState(20);
  const [batch,setBatch]=useState<Batch|null>(null);
  const [busy,setBusy]=useState(false);
  const [error,setError]=useState<ApiFault|null>(null);
  const [daily,setDaily]=useState<number|null>(null);
  const [operating,setOperating]=useState(false);
  const [outcome,setOutcome]=useState("");
  const datasets=catalog.data?.datasets??[];
  const industries=catalog.data?.industries??[];
  const live=status.data?.batch;
  const history=status.data?.history??[];
  const cooldown=status.data?.cooldown;
  const waiting=!!cooldown&&(!cooldown.not_before||Date.parse(cooldown.not_before)>Date.now());
  const quota=status.data?.internal_daily;
  const proposedDaily=daily??Math.max(12,quota?.maximum===6?30:quota?.maximum??30);
  const liveSelection=shards.length>0&&shards.every(shard=>shard==="A"||shard==="Others")
    &&codes.length===1&&codes[0]==="23951"&&side==="primary";
  const active=live&&(["running","waiting_budget","paused","pausing","stopping","needs_reconciliation"].includes(live.state)
    || live.state==="source_blocked"&&(!cooldown||waiting));
  const allowed=status.data?.standing?.manual?status.data.standing.shards:[];
  const queries=expandAcraQueries(codes,side);
  const manualScopes=shards.flatMap(shard=>allowed.includes(shard)&&status.data?.rights[shard]==="active"
    ?queries.filter(query=>standingAllows(status.data?.standing,shard,query)).map(query=>({shard,...query})):[]);
  const manualShards=[...new Set(manualScopes.map(scope=>scope.shard))];
  const startManual=async()=>{
    if(!manualScopes.length)return;
    setOperating(true);setError(null);setOutcome("");
    try {
      const result=await automationCommand({operation:"acra_standing_manual",shards:manualShards,records,queries});
      setOutcome([states[result.state]??result.state,result.error&&(errors[result.error]??result.error)].filter(Boolean).join(" · "));
    }catch(error){setError(normalizeFault(error));}
    finally{setOperating(false);status.refresh();}
  };
  const reconcile=async(batch_id:string,execution_id:string)=>{
    setOperating(true);setError(null);
    try{
      const result=await automationCommand({operation:"acra_close_unresolved",batch_id,execution_id});
      setOutcome([states[result.state]??result.state,result.error&&(errors[result.error]??result.error)].filter(Boolean).join(" · "));
    }catch(error){setError(normalizeFault(error));}
    finally{setOperating(false);status.refresh();}
  };
  const run=async(request:LiveCommand)=>{
    setOutcome("");setError(null);
    if(request.operation==="acra_collection_start"||request.control==="resume")setOperating(true);
    try {
      const bridge=window.__TAURI_INTERNALS__;
      if(!bridge)throw fault("native_bridge_required");
      const response=await bridge.invoke("api_workspace",{request}) as {api_version:string;data:{state:string;error?:string}};
      if(response?.api_version!=="lead-http.v1"||!response.data)throw fault("contract_mismatch");
      const {state,error:code}=response.data;
      setOutcome([states[state]??state,code&&(errors[code]??code)].filter(Boolean).join(" · "));
    }catch(error){setError(normalizeFault(error));}
    finally{
      if(request.operation==="acra_collection_start"||request.control==="resume")setOperating(false);
      status.refresh();
    }
  };
  const control=(action:Control)=>{
    if(live)void run({operation:"acra_collection_control",batch_id:live.batch_id,operation_id:crypto.randomUUID(),control:action});
  };
  const generate=async()=>{
    setBusy(true);setBatch(null);setError(null);
    try {
      const response=await api.read<Batch>({operation:"acra_batch_preview",shards,codes,selection:side,records});
      setBatch(response.data);
    } catch (fault) {
      setError(normalizeFault(fault));
    } finally {
      setBusy(false);
    }
  };
  return <section className="drawer-section" data-acra-batch>
    <p>新加坡 · ACRA 企业登记 · Filtered Download</p>
    <ErrorNotice error={catalog.error??error??status.error}/>
    {catalog.loading&&<p role="status">正在读取分片目录</p>}
    <fieldset disabled={busy||!catalog.data}>
      <legend>分片范围</legend>
      <div className="toolbar">
        <button type="button" className="btn btn--sm" onClick={()=>{setShards(datasets.map(d=>d.shard));setBatch(null);}}>选择全部分片</button>
        <button type="button" className="btn btn--sm" onClick={()=>{setShards(["A","Others"]);setCodes(["23951"]);setSide("primary");setBatch(null);}}>选择首批 A / Others</button>
        <button type="button" className="btn btn--sm" onClick={()=>{setShards([]);setBatch(null);}}>清空选择</button>
        <span>{shards.length} / {datasets.length} 已选</span>
      </div>
      <div className="toolbar" style={{flexWrap:"wrap"}}>
        {datasets.map(dataset=><label key={dataset.shard} title={dataset.name}>
          <input type="checkbox" checked={shards.includes(dataset.shard)}
            onChange={()=>{setShards(toggle(shards,dataset.shard));setBatch(null);}}/> {dataset.shard}
        </label>)}
      </div>
      <p>A、C 和 Others 有历史真实事务记录。新范围以当前数据权利和常设授权为准。</p>
      {status.data&&<p>数据使用权 · {Object.entries(status.data.rights).map(([shard,state])=>`${shard} ${state==="active"?"有效":"待审阅"}`).join(" / ")}</p>}
    </fieldset>
    <fieldset disabled={busy||!catalog.data}>
      <legend>目标行业（SSIC 2025）</legend>
      {industries.map(industry=><label key={industry.code} style={{display:"block"}} title={industry.title}>
        <input type="checkbox" checked={codes.includes(industry.code)}
          onChange={()=>{setCodes(toggle(codes,industry.code));setBatch(null);}}/> {industry.priority} · {industry.code} · {industry.category}
      </label>)}
      <div className="toolbar">
        <label>行业字段 <select className="select" value={side}
          onChange={event=>{setSide(event.target.value as Selection);setBatch(null);}}>
          {Object.entries(sides).map(([value,label])=><option key={value} value={value}>{label}</option>)}
        </select></label>
        <label>每子任务记录上限 <input className="input" type="number" min={1} max={20} value={records}
          onChange={event=>{setRecords(Number(event.target.value));setBatch(null);}}/></label>
      </div>
    </fieldset>
    <button type="button" className="btn" disabled={busy||!shards.length||!codes.length||records<1||records>20}
      onClick={()=>void generate()}>预览批次与预算</button>
    {batch&&<section className="drawer-section" aria-label="ACRA 批次预算">
      <h3>批次预览</h3>
      <p>最多 {batch.worst_case.api} 次 API 请求、{batch.worst_case.files} 次文件 GET，费用上限为 0。</p>
      <p>{batch.daily_balance_verified?<>当前本机 UTC 日账本剩 {batch.remaining_internal_daily_requests} 次。</>
        :"本机 UTC 日余额未知，预览使用当前可验证的规划上限。"}
        {batch.counts.planned} 项可规划，{batch.counts.waiting_budget} 项等待额度。
        {batch.worst_case.full_plan_fits_batch?"":" 所选任务超过本次批次上限。"}</p>
      <details><summary>查看 {batch.tasks.length} 个子任务</summary>
        <ul>{batch.tasks.map(item=><li key={item.execution_id}>
          {item.shard} · {item.code} · {sides[item.side]} · {item.priority} · {item.status==="planned"?"已规划":"等待额度"}
        </li>)}</ul>
      </details>
      {owner&&allowed.length>0&&<>
        <p>常设授权可执行分片 {manualShards.join("、")||"无"}。
          {shards.some(shard=>!manualShards.includes(shard))&&` 尚未准入 ${shards.filter(shard=>!manualShards.includes(shard)).join("、")}。`}</p>
        <p>{manualScopes.length} 个授权子任务 · 最多预留 {manualScopes.length*6} 次共享请求。其余组合将跳过。额度耗尽时保留同一批次，等待下一 UTC 日。</p>
        <button type="button" className="btn btn--primary" disabled={operating||!!active||!quota||!manualShards.length}
          onClick={()=>void startManual()}>开始采集</button>
      </>}
      {owner&&!allowed.length&&liveSelection&&<>
        <label>拟审阅内部 UTC 日预算 <input type="number" className="input" min={12} max={30} value={proposedDaily}
          onChange={event=>setDaily(Number(event.target.value))}/></label>
        <p>本批最多 {shards.length*6} 次共享请求。预算变更、权利和执行范围由 Owner 在原生窗口审阅。</p>
        <button type="button" className="btn btn--primary" disabled={operating||!!active||!quota||
          !Number.isInteger(proposedDaily)||proposedDaily<12||proposedDaily>30||proposedDaily-quota.used<shards.length*6}
          onClick={()=>void run({operation:"acra_collection_start",shards,records,daily:proposedDaily})}>审阅并开始真实批次</button>
        {quota&&proposedDaily-quota.used<shards.length*6&&<p>拟审阅预算的可用余额不足。</p>}
      </>}
      {!liveSelection&&!allowed.length&&<p>此选择可用于规划，试点入口限 A / Others 的主要行业 23951。</p>}
    </section>}
    {quota&&<p>内部 UTC 日预算 {quota.maximum} · 已预留 {quota.used} · 剩余 {quota.remaining} · <time dateTime={quota.resets_at}>{new Date(quota.resets_at).toLocaleString("zh-CN")}</time> 重置。官方日额度未知。</p>}
    {waiting&&<p role="status">来源请求正在退避。{cooldown?.not_before?`最早 ${new Date(cooldown.not_before).toLocaleString("zh-CN")} 恢复准入。`:"恢复时间待核验。"}</p>}
    {operating&&<p role="status">正在处理原生审阅或运行批次，请勿重复启动。</p>}
    {outcome&&<p role="status">{outcome}</p>}
    {live&&<section className="drawer-section" aria-label="ACRA 实际批次">
      <h3>最近一次真实批次 · {states[live.state]??live.state}</h3>
      {live.state==="waiting_budget"&&live.resume_not_before&&<p role="status">未开始的分片已保存。最早在 <time dateTime={live.resume_not_before}>{new Date(live.resume_not_before).toLocaleString("zh-CN")}</time> 恢复。</p>}
      <p>{live.trigger==="schedule"?"自动计划":"手动采集"}{live.started_at&&` · ${new Date(live.started_at).toLocaleString("zh-CN")}`}</p>
      <p>已提交 {live.children.filter(child=>child.committed).length} / {live.children.length} · 共享请求 {live.actual_requests} / {live.maximum_requests} · 费用 {live.actual_cost_microusd/1000000} 美元 · {states[live.completeness]}</p>
      <p>新增企业 {live.candidate_totals.new} · 重复观察 {live.candidate_totals.duplicate} · 冲突观察 {live.candidate_totals.conflict}</p>
      <ul>{live.children.map(child=><li key={child.execution_id}>{child.shard}{child.code&&child.side&&` · ${child.code} ${sides[child.side]}`} · {states[child.status]??child.status} · 已提交观察 {child.observations} · 请求 {child.requests} · {states[child.completeness]} {child.error&&`· ${errors[child.error]??child.error}`}</li>)}</ul>
      <div className="toolbar">
        <button type="button" className="btn" disabled={live.state!=="running"&&live.state!=="waiting_budget"} onClick={()=>control("pause")}>在子任务结束后暂停</button>
        <button type="button" className="btn" disabled={operating||live.state!=="paused"} onClick={()=>control("resume")}>恢复未开始任务</button>
        <button type="button" className="btn" disabled={!active} onClick={()=>control("stop")}>停止后续任务</button>
        {live.children.filter(child=>child.status==="needs_reconciliation").map(child=><button key={child.execution_id}
          type="button" className="btn" disabled={operating} onClick={()=>void reconcile(live.batch_id,child.execution_id)}>审阅 {child.shard} 待对账请求</button>)}
      </div>
    </section>}
    {history.length>0&&<details><summary>最近历史批次</summary><ul>{history.map(batch=><li key={batch.batch_id}>
      {batch.trigger==="schedule"?"自动计划":"手动采集"} · {batch.started_at&&new Date(batch.started_at).toLocaleString("zh-CN")} ·
      {batch.children.map(child=>child.shard).join("、")} · {states[batch.state]??batch.state} · 请求 {batch.actual_requests} · 新增 {batch.candidate_totals.new}
    </li>)}</ul></details>}
  </section>;
}
