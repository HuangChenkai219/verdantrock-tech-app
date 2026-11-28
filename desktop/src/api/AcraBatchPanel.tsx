import { useState } from "react";
import { api, normalizeFault } from "./client";
import { ErrorNotice, useRead } from "./connection";
import type { ApiFault } from "./contracts";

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

function toggle(values:string[], id:string) {
  return values.includes(id) ? values.filter(value=>value!==id) : [...values,id];
}

export function AcraBatchPanel() {
  const catalog=useRead<{datasets:Dataset[];industries:Industry[]}>({operation:"acra_batch_catalog"});
  const [shards,setShards]=useState<string[]>([]);
  const [codes,setCodes]=useState<string[]>(["23951"]);
  const [side,setSide]=useState<Selection>("primary");
  const [records,setRecords]=useState(20);
  const [batch,setBatch]=useState<Batch|null>(null);
  const [busy,setBusy]=useState(false);
  const [error,setError]=useState<ApiFault|null>(null);
  const datasets=catalog.data?.datasets??[];
  const industries=catalog.data?.industries??[];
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
    <ErrorNotice error={catalog.error??error}/>
    {catalog.loading&&<p role="status">正在读取分片目录</p>}
    <fieldset disabled={busy||!catalog.data}>
      <legend>分片范围</legend>
      <div className="toolbar">
        <button type="button" className="btn btn--sm" onClick={()=>{setShards(datasets.map(d=>d.shard));setBatch(null);}}>选择全部分片</button>
        <button type="button" className="btn btn--sm" onClick={()=>{setShards([]);setBatch(null);}}>清空选择</button>
        <span>{shards.length} / {datasets.length} 已选</span>
      </div>
      <div className="toolbar" style={{flexWrap:"wrap"}}>
        {datasets.map(dataset=><label key={dataset.shard} title={dataset.name}>
          <input type="checkbox" checked={shards.includes(dataset.shard)}
            onChange={()=>{setShards(toggle(shards,dataset.shard));setBatch(null);}}/> {dataset.shard}
        </label>)}
      </div>
      <p>C 分片有历史真实验收。其他分片待核验 Schema 和数据使用权。</p>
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
        :"本机 UTC 日余额未知，以下按内部日上限 6 次估算。"}
        {batch.counts.planned} 项可规划，{batch.counts.waiting_budget} 项等待额度。
        {batch.worst_case.full_plan_fits_batch?"":" 所选任务超过本次批次上限。"}</p>
      <details><summary>查看 {batch.tasks.length} 个子任务</summary>
        <ul>{batch.tasks.map(item=><li key={item.execution_id}>
          {item.shard} · {item.code} · {sides[item.side]} · {item.priority} · {item.status==="planned"?"已规划":"等待额度"}
        </li>)}</ul>
      </details>
      <button type="button" className="btn" disabled>执行批次 · 待扩展授权</button>
    </section>}
  </section>;
}
