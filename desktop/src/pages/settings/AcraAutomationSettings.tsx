import {useState} from "react";
import {automationCommand,type AcraSchedule,type AcraStandingStatus} from "../../api/acraAutomation";
import {normalizeFault} from "../../api/client";
import {ErrorNotice,useConnection,useRead} from "../../api/connection";
import type {ApiFault} from "../../api/contracts";

type Command=Parameters<typeof automationCommand>[0];

export function AcraAutomationSettings() {
  const {session}=useConnection();
  const owner=session?.role==="admin"&&session.countries.includes("SG");
  const status=useRead<AcraStandingStatus>(owner?{operation:"acra_batch_status"}:null,5000);
  const [selection,setSelection]=useState(["Others"]);
  const [newSources,setNewSources]=useState<string[]>([]);
  const [draft,setDraft]=useState<AcraSchedule|null>(null);
  const [busy,setBusy]=useState(false);
  const [result,setResult]=useState("");
  const [error,setError]=useState<ApiFault|null>(null);
  if(!owner)return null;
  const current=status.data;
  const settings=draft??current?.scheduler.settings;
  const chips=(shards:string[])=>shards.join("、");
  const run=async(command:Command)=>{
    setError(null);setResult("");setBusy(true);
    try {
      const receipt=await automationCommand(command);
      const labels:Record<string,string>={approved:"常设授权已生效",revoked:"常设授权已撤销",configured:"调度设置已保存",cancelled:"已取消",blocked:"操作受阻"};
      setResult(`${labels[receipt.state]??receipt.state}${receipt.error?` · ${receipt.error}`:""}`);
      if(receipt.state==="configured")setDraft(null);
      if(receipt.state==="approved"&&command.operation==="acra_standing_approve_sources")setNewSources([]);
    }catch(fault){setError(normalizeFault(fault));}
    finally{setBusy(false);status.refresh();}
  };
  return <section className="setting-group" aria-label="ACRA 自动采集设置">
    <h2 className="setting-group__title">ACRA 常设授权与自动采集</h2>
    <ErrorNotice error={error??status.error}/>
    {result&&<p role="status">{result}</p>}
    {current&&<>
      <p>{current.standing?`已授权 ${chips(current.standing.shards)} · 有效至 ${new Date(current.standing.valid_until).toLocaleString("zh-CN")}`:"当前无有效常设执行授权"}</p>
      <fieldset disabled={busy}>
        <legend>授权分片</legend>
        <div className="toolbar">{Object.entries(current.rights).map(([shard,right])=><label key={shard}>
          <input type="checkbox" disabled={right!=="active"} checked={selection.includes(shard)}
            onChange={()=>setSelection(values=>values.includes(shard)?values.filter(value=>value!==shard):[...values,shard])}/>
          {shard} · {right==="active"?"权利有效":"未取得数据权利"}
        </label>)}</div>
        <button className="btn" disabled={!selection.length||selection.some(shard=>current.rights[shard]!=="active")}
          onClick={()=>void run({operation:"acra_standing_approve",shards:selection})}>审阅手动与自动采集授权</button>
        {current.standing&&<button className="btn btn--danger" onClick={()=>void run({operation:"acra_standing_revoke"})}>撤销常设授权</button>}
      </fieldset>
      {Object.entries(current.rights).some(([shard,right])=>shard!=="C"&&right==="review_required")&&<fieldset disabled={busy}>
        <legend>新增分片数据权利</legend>
        <div className="toolbar">{Object.entries(current.rights).filter(([shard,right])=>shard!=="C"&&right==="review_required").map(([shard])=><label key={shard}>
          <input type="checkbox" checked={newSources.includes(shard)} onChange={()=>setNewSources(values=>
            values.includes(shard)?values.filter(value=>value!==shard):[...values,shard])}/>{shard}
        </label>)}</div>
        <button className="btn" disabled={!newSources.length} onClick={()=>void run({operation:"acra_standing_approve_sources",shards:newSources})}>集中审阅数据权利</button>
      </fieldset>}
      {settings&&<fieldset disabled={busy}>
        <legend>每日计划</legend>
        <p>{current.scheduler.settings.enabled?"自动采集已配置启用":"自动采集关闭"} · {current.scheduler.host?"窗口调度宿主可用":"当前模式关闭自动调度"}</p>
        {current.scheduler.next_run_at&&current.scheduler.host&&<p>下一次计划 {new Date(current.scheduler.next_run_at).toLocaleString("zh-CN")}</p>}
        <p>每日 1 次。关闭计划后仍可手动采集，已启动的子任务按安全检查点收尾。关机期间无法采集，休眠不保证执行。本设置不会注册开机启动。</p>
        <div className="toolbar">
          <label>时间 <input className="input" type="time" value={settings.local_time} onChange={event=>setDraft({...settings,local_time:event.target.value})}/></label>
          <label>时区 <input className="input" value={settings.timezone} onChange={event=>setDraft({...settings,timezone:event.target.value})}/></label>
          <label>错过计划 <select className="select" value={settings.missed_policy}
            onChange={event=>setDraft({...settings,missed_policy:event.target.value as AcraSchedule["missed_policy"]})}>
            <option value="skip">跳过</option><option value="coalesce">一小时内最多补跑最近一次</option>
          </select></label>
        </div>
        <label><input type="checkbox" checked={settings.background} onChange={event=>setDraft({...settings,background:event.target.checked})}/>
          关闭主窗口后继续后台运行</label>
        <div className="toolbar">{current.standing?.shards.map(shard=><label key={shard}>
          <input type="checkbox" checked={settings.shards.includes(shard)} onChange={()=>setDraft({...settings,
            shards:settings.shards.includes(shard)?settings.shards.filter(value=>value!==shard):[...settings.shards,shard]})}/>{shard}
        </label>)}</div>
        <button className="btn btn--primary" disabled={!current.standing?.automatic||!settings.shards.length||!settings.local_time||!settings.timezone}
          onClick={()=>void run({operation:"acra_standing_schedule",enabled:true,shards:settings.shards,time:settings.local_time,timezone:settings.timezone,missed:settings.missed_policy,background:settings.background})}>保存并启用自动采集</button>
        <button className="btn" disabled={!current.scheduler.settings.enabled}
          onClick={()=>void run({operation:"acra_standing_schedule",enabled:false,shards:current.scheduler.settings.shards,
            time:current.scheduler.settings.local_time,timezone:current.scheduler.settings.timezone,missed:current.scheduler.settings.missed_policy})}>关闭自动采集</button>
      </fieldset>}
    </>}
  </section>;
}
