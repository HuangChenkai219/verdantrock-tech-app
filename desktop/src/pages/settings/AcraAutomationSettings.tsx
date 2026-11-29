import {useState} from "react";
import {automationCommand,standardAcraQuery,standingAllows,type AcraSchedule,type AcraStandingStatus,type IndustryQuery} from "../../api/acraAutomation";
import {normalizeFault} from "../../api/client";
import {ErrorNotice,useConnection,useRead} from "../../api/connection";
import type {ApiFault} from "../../api/contracts";

type Command=Parameters<typeof automationCommand>[0];

export function AcraAutomationSettings() {
  const {session}=useConnection();
  const owner=session?.role==="admin"&&session.countries.includes("SG");
  const status=useRead<AcraStandingStatus>(owner?{operation:"acra_batch_status"}:null,5000);
  const catalog=useRead<{industries:{code:string;category:string}[]}>(owner?{operation:"acra_batch_catalog"}:null);
  const [selection,setSelection]=useState(["Others"]);
  const [newSources,setNewSources]=useState<string[]>([]);
  const [draft,setDraft]=useState<AcraSchedule|null>(null);
  const [query,setQuery]=useState(standardAcraQuery);
  const [slots,setSlots]=useState(1);
  const [validity,setValidity]=useState(30);
  const [busy,setBusy]=useState(false);
  const [result,setResult]=useState("");
  const [error,setError]=useState<ApiFault|null>(null);
  if(!owner)return null;
  const current=status.data;
  const settings=draft??current?.scheduler.settings;
  const times=settings?.local_times??(settings?[settings.local_time]:[]);
  const scheduleQuery=settings?.query??standardAcraQuery;
  const maxSlots=current?.standing?.max_daily_slots??1;
  const industries=catalog.data?.industries??[{code:"23951",category:"预拌混凝土"}];
  const industryFields=(value:IndustryQuery,onChange:(value:IndustryQuery)=>void)=><div className="toolbar">
    <label>行业 <select className="select" value={value.code} onChange={event=>onChange({...value,code:event.target.value})}>
      {industries.map(row=><option key={row.code} value={row.code}>{row.code} · {row.category}</option>)}
    </select></label>
    <label>登记字段 <select className="select" value={value.side} onChange={event=>onChange({...value,side:event.target.value as IndustryQuery["side"]})}>
      <option value="primary">主要行业</option><option value="secondary">次要行业</option>
    </select></label>
  </div>;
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
        {industryFields(query,setQuery)}
        <div className="toolbar">{Object.entries(current.rights).map(([shard,right])=><label key={shard}>
          <input type="checkbox" disabled={right!=="active"} checked={selection.includes(shard)}
            onChange={()=>setSelection(values=>values.includes(shard)?values.filter(value=>value!==shard):[...values,shard])}/>
          {shard} · {right==="active"?"权利有效":"未取得数据权利"}
        </label>)}</div>
        <label>每日时段上限 <select className="select" value={slots} onChange={event=>setSlots(Number(event.target.value))}>
          {[1,2,3,4].map(value=><option key={value}>{value}</option>)}
        </select></label>
        <label>授权有效天数 <input type="number" className="input" min={1} max={90} value={validity} onChange={event=>setValidity(Number(event.target.value))}/></label>
        <button className="btn" disabled={!selection.length||selection.some(shard=>current.rights[shard]!=="active")}
          onClick={()=>void run({operation:"acra_standing_approve",shards:selection,slots,validity_days:validity,...query})}>审阅手动与自动采集授权</button>
        {current.standing&&<button className="btn btn--danger" onClick={()=>void run({operation:"acra_standing_revoke"})}>撤销常设授权</button>}
      </fieldset>
      <fieldset disabled={busy}>
        <legend>新增分片数据权利</legend>
        <p>审阅上方选定的行业和字段。新分片仍需逐库核验实际结构。</p>
        <div className="toolbar">{Object.keys(current.rights).map(shard=><label key={shard}>
          <input type="checkbox" checked={newSources.includes(shard)} onChange={()=>setNewSources(values=>
            values.includes(shard)?values.filter(value=>value!==shard):[...values,shard])}/>{shard}
        </label>)}</div>
        <button className="btn" disabled={!newSources.length} onClick={()=>void run({operation:"acra_standing_approve_sources",shards:newSources,...query})}>集中审阅数据权利</button>
      </fieldset>
      {settings&&<fieldset disabled={busy}>
        <legend>每日计划</legend>
        <p>{current.scheduler.settings.enabled?"自动采集已配置启用":"自动采集关闭"} · {current.scheduler.host?"窗口调度宿主可用":"当前模式关闭自动调度"}</p>
        {current.scheduler.next_run_at&&current.scheduler.host&&<p>下一次计划 {new Date(current.scheduler.next_run_at).toLocaleString("zh-CN")}</p>}
        <p>当前授权每日最多 {maxSlots} 次。关闭计划后仍可手动采集，已启动的子任务按安全检查点收尾。关机期间无法采集，休眠不保证执行。</p>
        {industryFields(scheduleQuery,value=>setDraft({...settings,query:value}))}
        <div className="toolbar">
          {times.map((time,index)=><label key={index}>时段 {index+1} <input className="input" type="time" value={time}
            onChange={event=>{const updated=times.map((value,i)=>i===index?event.target.value:value);setDraft({...settings,local_time:updated[0],local_times:updated});}}/></label>)}
          <button type="button" className="btn" disabled={times.length>=maxSlots}
            onClick={()=>setDraft({...settings,local_times:[...times,""]})}>添加时段</button>
          <button type="button" className="btn" disabled={times.length<=1}
            onClick={()=>setDraft({...settings,local_times:times.slice(0,-1)})}>移除最后时段</button>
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
        <button className="btn btn--primary" disabled={!current.standing?.automatic||!settings.shards.length||!settings.timezone
          ||times.length>maxSlots||times.some(value=>!value)||new Set(times).size!==times.length
          ||settings.shards.some(shard=>!standingAllows(current.standing,shard,scheduleQuery))}
          onClick={()=>void run({operation:"acra_standing_schedule",enabled:true,shards:settings.shards,times,timezone:settings.timezone,missed:settings.missed_policy,background:settings.background,...scheduleQuery})}>保存并启用自动采集</button>
        <button className="btn" disabled={!current.scheduler.settings.enabled}
          onClick={()=>void run({operation:"acra_standing_schedule",enabled:false,shards:current.scheduler.settings.shards,
            times:current.scheduler.settings.local_times??[current.scheduler.settings.local_time],timezone:current.scheduler.settings.timezone,
            missed:current.scheduler.settings.missed_policy,...(current.scheduler.settings.query??standardAcraQuery)})}>关闭自动采集</button>
      </fieldset>}
    </>}
  </section>;
}
