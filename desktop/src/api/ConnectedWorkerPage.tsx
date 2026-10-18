import { useState } from "react";
import { Table, type Column } from "../components/ui/Table";
import { Drawer } from "../components/ui/Drawer";
import { Tabs } from "../components/ui/Tabs";
import { Tag } from "../components/ui/Tag";
import { ConnectionBar, ErrorNotice, useRead } from "./connection";
import type { ApiPage, PlanDto, RunDto } from "./contracts";
import { pageSummary } from "./view-model";

const statusLabel:Record<string,string>={queued:"已排队",running:"运行中",completed:"已完成",partial:"部分完成",blocked:"已阻断",waiting:"等待",needs_reconciliation:"需要人工对账",failed:"失败",cancelled:"已取消",skip_unchanged:"版本未变跳过"};
export default function ConnectedWorkerPage({historyOnly=false}:{historyOnly?:boolean}){
  const plans=useRead<ApiPage<PlanDto>>({operation:"plans"});const history=useRead<ApiPage<RunDto>>({operation:"history"});
  const budget=useRead<Record<string,unknown>>({operation:"budget"});
  const [tab,setTab]=useState("config");const [selected,setSelected]=useState<PlanDto|RunDto|null>(null);const [keyword,setKeyword]=useState("");
  const isRun=!!selected&&"execution_id" in selected;
  const detail=useRead<PlanDto|RunDto>(selected?isRun?{operation:"run",id:(selected as RunDto).execution_id}:{operation:"plan",id:(selected as PlanDto).plan_id}:null);
  const logs=useRead<ApiPage<Record<string,unknown>>>(selected&&isRun&&tab==="history"?{operation:"logs",execution_id:(selected as RunDto).execution_id}:null);
  const planColumns:Column<PlanDto>[]=[{key:"name",title:"任务名称",width:220,render:r=><span className="link">{r.plan_id}</span>},
    {key:"country",title:"国家/地区",width:96,render:r=>r.spec.scope.country_code},
    {key:"provider",title:"采集数据源",width:180,render:r=>`${r.spec.provider} · ${r.spec.handler}`},
    {key:"frequency",title:"执行频率",width:110,render:r=>`${r.spec.schedule.local_time} ${r.spec.schedule.timezone}`},
    {key:"last",title:"上次运行",width:140,render:r=>r.last_attempt_at||"—"},
    {key:"next",title:"下次计划",width:140,render:r=>r.next_run_at},
    {key:"mode",title:"执行范围",width:100,render:r=>r.execution_mode},
    {key:"status",title:"计划状态",width:96,render:r=><Tag tone="neutral">{r.enabled?"隔离计划启用":"暂停"}</Tag>},
    {key:"actions",title:"操作",width:120,render:r=><button className="btn btn--text btn--sm" onClick={e=>{e.stopPropagation();setSelected(r);setTab("config");}}>详情</button>}];
  const runColumns:Column<RunDto>[]=[{key:"execution_id",title:"执行编号",width:240,render:r=><span className="link">{r.execution_id}</span>},
    {key:"plan_id",title:"任务",width:220},{key:"created_at",title:"运行时间",width:160},
    {key:"status",title:"执行结果",width:150,render:r=><Tag tone={r.status==="blocked"||r.status==="needs_reconciliation"?"warning":"neutral"}>{statusLabel[r.status]||r.status}</Tag>},
    {key:"error_code",title:"阻断/异常原因",width:180,render:r=>r.error_code||"—"},
    {key:"heartbeat_at",title:"执行心跳",width:160,render:r=>r.heartbeat_at||"—"},
    {key:"checkpoint",title:"检查点",width:160,render:r=>JSON.stringify(r.checkpoint)}];
  const open=(r:PlanDto|RunDto)=>{setSelected(r);setTab("config");};
  return <div className="page" data-live-page={historyOnly?"history":"plans"}>
    <header className="page__header"><div><h1 className="page__title">{historyOnly?"运行日志":"采集任务"}</h1><div className="page__subtitle">隔离后台真实状态 · Worker样本为合成演练，不代表真实来源运行</div></div><button className="btn btn--primary" disabled>{historyOnly?"导出日志 · 未接入":"新建采集任务 · 只读"}</button></header>
    <ConnectionBar/><div className="toolbar"><input className="input input--search" placeholder="筛选当前已返回记录" value={keyword} onChange={e=>setKeyword(e.target.value)}/><span className="toolbar__meta">仅当前返回批次本地筛选，不代表完整服务端搜索</span><span className="toolbar__spacer"/><button className="btn" onClick={()=>{plans.refresh();history.refresh();budget.refresh();detail.refresh();logs.refresh();}}>刷新后台状态</button><button className="btn" disabled>批量启用 · 只读</button><button className="btn" disabled>批量暂停 · 只读</button></div>
    <ErrorNotice error={historyOnly?history.error:plans.error}/>
    {historyOnly?<Table columns={runColumns} data={(history.data?.items||[]).filter(r=>JSON.stringify(r).includes(keyword))} rowKey={r=>r.execution_id} onRowClick={open} resizable emptyTitle={history.loading?"正在读取执行历史":"没有可显示的后台执行"}/>:<Table columns={planColumns} data={(plans.data?.items||[]).filter(r=>JSON.stringify(r).includes(keyword))} rowKey={r=>r.plan_id} onRowClick={open} resizable emptyTitle={plans.loading?"正在读取计划":"没有可显示的后台计划"}/>}
    <p style={{padding:12}}>{historyOnly?history.data&&pageSummary(history.data):plans.data&&pageSummary(plans.data)}；独立Worker进程存活未知（现有API无全局进程心跳接口）。API健康不等同Worker健康。</p>
    {!historyOnly&&<><div className="drawer-section__title">执行历史与阻断状态（后台返回）</div><ErrorNotice error={history.error}/><Table columns={runColumns} data={history.data?.items||[]} rowKey={r=>r.execution_id} onRowClick={open} resizable/></>}
    <div className="drawer-section" data-budget-state={budget.error?"denied":budget.data?"loaded":"loading"}><div className="drawer-section__title">配额与预算（隔离账本）</div><ErrorNotice error={budget.error}/>{budget.data?<pre style={{whiteSpace:"pre-wrap",overflowWrap:"anywhere"}}>{JSON.stringify(budget.data,null,2)}</pre>:!budget.error&&<p>正在读取或未取得预算</p>}<p>合成预留不等于已发送真实HTTP；客户端不能签发或增加额度。</p></div>
    <Drawer open={!!selected} title={selected?isRun?`执行 ${(selected as RunDto).execution_id}`:`计划 ${selected.plan_id}`:""} width={560} onClose={()=>setSelected(null)} footer={<><button className="btn" disabled>立即运行 · 未接入</button><button className="btn btn--primary" disabled>保存修改 · 只读</button></>}>
      <button className="btn btn--sm" onClick={()=>{detail.refresh();logs.refresh();history.refresh();}}>刷新当前详情</button><ErrorNotice error={detail.error}/><Tabs items={[{key:"config",label:isRun?"执行状态":"配置详情"},{key:"history",label:"运行历史"},{key:"progress",label:"进度与检查点"},{key:"error",label:"异常信息"}]} activeKey={tab} onChange={setTab}/>
      {tab==="history"&&<p>{isRun?(logs.data?`${pageSummary(logs.data)} · 后续游标 ${(logs.data as ApiPage<unknown>&{next_after_id?:number|null}).next_after_id??"无"}（仅本批，未自动加载更多）`:"正在读取日志"):(history.data?pageSummary(history.data):"未取得历史")}</p>}
      {detail.data&&<div className="drawer-section" data-detail-request-id={detail.requestId} data-log-request-id={logs.requestId}><pre style={{whiteSpace:"pre-wrap",overflowWrap:"anywhere"}}>{JSON.stringify(tab==="config"?detail.data:tab==="history"?isRun?logs.data?.items:history.data?.items.filter(r=>r.plan_id===selected?.plan_id):tab==="progress"?isRun?{status:(detail.data as RunDto).status,heartbeat_at:(detail.data as RunDto).heartbeat_at,checkpoint:(detail.data as RunDto).checkpoint}:"请选择实际执行记录查看检查点":isRun?{status:(detail.data as RunDto).status,error_code:(detail.data as RunDto).error_code,provider_execution:(detail.data as RunDto).provider_execution}:"计划本身不等同运行结果",null,2)}</pre><ErrorNotice error={logs.error}/></div>}
    </Drawer>
  </div>;
}
