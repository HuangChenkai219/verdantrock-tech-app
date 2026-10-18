import { useState } from "react";
import { Table, type Column } from "../components/ui/Table";
import { Drawer } from "../components/ui/Drawer";
import { Tabs } from "../components/ui/Tabs";
import { Tag } from "../components/ui/Tag";
import { SearchIcon, MapPinIcon } from "../components/ui/icons";
import { ConnectionBar, ErrorNotice, useRead } from "./connection";
import type { ApiPage, EvidenceDto, LeadDto } from "./contracts";
import { leadView, pageSummary } from "./view-model";
import { ReviewPanel } from "./ReviewPanel";
import { ExportPanel } from "./ExportPanel";

type Row=ReturnType<typeof leadView>;
const labels:Record<string,string>={name:"企业名称",country:"国家",region:"省份/城市",category:"企业类别",address:"企业地址",phone:"联系电话",website:"企业网站",source:"数据来源",production:"验证状态",review:"复核状态",sync:"E-teams 同步"};
const widths=[240,90,100,110,240,140,180,160,96,96,106];
export default function ConnectedDatabasePage(){
  const [keyword,setKeyword]=useState("");const [search,setSearch]=useState("");const [offset,setOffset]=useState(0);
  const [selected,setSelected]=useState<string[]>([]);const [current,setCurrent]=useState<LeadDto|null>(null);
  const [tab,setTab]=useState("basic");const [visible,setVisible]=useState(Object.keys(labels));const [menu,setMenu]=useState(false);
  const list=useRead<ApiPage<LeadDto>>({operation:"leads",country_code:"SG",text:search,offset});
  const detail=useRead<LeadDto>(current?{operation:"lead",id:current.id}:null);
  const evidence=useRead<EvidenceDto>(current&&tab==="verify"?{operation:"evidence",id:current.id}:null);
  const suggestions=useRead<ApiPage<Record<string,unknown>>>(current&&tab==="dedup"?{operation:"suggestions",id:current.id}:null);
  const places=useRead<ApiPage<LeadDto>>(current&&tab==="map"?{operation:"places",id:current.id}:null);
  const relations=useRead<ApiPage<Record<string,unknown>>>(current&&tab==="dedup"?{operation:"relationships"}:null);
  const rows=(list.data?.items||[]).map(leadView);
  const columns:Column<Row>[] = Object.keys(labels).filter(k=>visible.includes(k)).map(key=>({key,title:labels[key],width:widths[Object.keys(labels).indexOf(key)],
    render:r=>key==="name"?<span className="link">{r.name}</span>:key==="sync"?"未接入":key==="production"?<Tag tone="neutral">生产：{r.production}</Tag>:key==="review"?<Tag tone="neutral">{r.review}</Tag>:String(r[key as keyof Row]??"—")}));
  const d=detail.data?leadView(detail.data):null;
  return <div className="page" data-live-page="leads">
    <header className="page__header"><div><h1 className="page__title">线索数据库</h1><div className="page__subtitle">{list.data?pageSummary(list.data):list.loading?"正在读取隔离后台…":"未取得后台数据"} · ACRA 历史候选，不代表销售资格</div></div>
      <ExportPanel search={search}/></header>
    <ConnectionBar review/><ErrorNotice error={list.error}/>
    <div className="toolbar"><div style={{position:"relative"}}><input className="input input--search" style={{paddingLeft:30}} placeholder="搜索企业名称" value={keyword} onChange={e=>setKeyword(e.target.value)} onKeyDown={e=>{if(e.key==="Enter"){setSearch(keyword);setOffset(0);}}}/><span style={{position:"absolute",left:9,top:7}}><SearchIcon size={14}/></span></div>
      <button className="btn" onClick={()=>{setSearch(keyword);setOffset(0);list.refresh();}}>查询</button>
      <select className="select" value="SG" disabled><option value="SG">新加坡 · SG</option></select>
      <select className="select" disabled><option>类别：后台字段</option></select><select className="select" disabled><option>ACRA · sg_acra</option></select>
      <select className="select" disabled><option>验证筛选未接入</option></select><select className="select" disabled><option>去重筛选未接入</option></select>
      <div style={{position:"relative"}}><button className="btn" onClick={()=>setMenu(!menu)}>显示列</button>{menu&&<div style={{position:"absolute",zIndex:20,background:"var(--color-bg-white)",padding:8,minWidth:140}}>{Object.keys(labels).map(k=><label key={k} style={{display:"block"}}><input type="checkbox" checked={visible.includes(k)} onChange={()=>setVisible(v=>v.includes(k)?v.filter(x=>x!==k):[...v,k])}/>{labels[k]}</label>)}</div>}</div>
      <span className="toolbar__spacer"/><button className="btn" disabled>批量确认有效 · 只读</button><span className="toolbar__meta">已选 {selected.length} 项</span></div>
    <Table columns={columns} data={rows} rowKey={r=>r.id} selectable selectedKeys={selected} onSelectionChange={setSelected} onRowClick={r=>{setCurrent(r.raw);setTab("basic");}} resizable emptyTitle={list.loading?"正在读取后台":"没有可显示的后台候选"} emptyDesc={list.error?"请查看真实错误并重新连接，不使用Mock补齐":"空值和受限字段保持原状"}/>
    <div className="table__pagination" style={{padding:12,display:"flex",gap:8}}><span>{list.data?pageSummary(list.data):"总量未知"}</span><button className="btn btn--sm" disabled={!offset} onClick={()=>setOffset(Math.max(0,offset-12))}>上一页</button><button className="btn btn--sm" disabled={list.data?.next_offset==null} onClick={()=>setOffset(list.data!.next_offset!)}>下一页</button><button className="btn btn--sm" onClick={list.refresh}>刷新</button></div>
    <Drawer open={!!current} title={d?.name||"正在读取线索详情"} width={560} onClose={()=>setCurrent(null)} footer={<button className="btn" disabled>同步到 E-teams · 未接入</button>}>
      <ErrorNotice error={detail.error}/>{detail.loading&&<p>正在读取详情…</p>}{d&&<><Tabs items={[{key:"basic",label:"基本资料"},{key:"verify",label:"来源验证"},{key:"map",label:"地图位置"},{key:"dedup",label:"去重记录"},{key:"review",label:"审核记录"}]} activeKey={tab} onChange={setTab}/><div style={{paddingTop:16}}>
        {tab==="basic"&&<><dl className="kv">{[["线索编号",d.id],["企业名称",d.name],["国家/地区",`${d.country} · ${d.region}`],["企业类别",d.category],["企业地址",d.address],["联系电话",d.phone],["企业网站",d.website],["数据来源",d.source],["复核状态",d.review],["行业确认",d.raw.confirmations.industry||"unknown"],["生产确认",d.production],["工厂确认",d.raw.confirmations.factory||"unknown"],["销售准入",d.sales],["被阻断字段",d.raw.blocked_fields.join("、")||"—"],["合成数据",String(d.raw.synthetic)]].map(([label,value])=><div key={label} style={{display:"contents"}}><dt>{label}</dt><dd>{value}</dd></div>)}</dl></>}
        {tab==="verify"&&<><ErrorNotice error={evidence.error}/><div className="drawer-section"><div className="drawer-section__title">后台来源与字段证据</div>{evidence.data?<><dl className="kv"><dt>版本</dt><dd>{evidence.data.source_version||"—"}</dd><dt>来源地址</dt><dd>{evidence.data.source_url||"—"}</dd><dt>许可</dt><dd>{evidence.data.source_license||"—"}</dd><dt>署名</dt><dd>{evidence.data.attribution||"—"}</dd><dt>允许字段</dt><dd>{evidence.data.allowed_fields.join("、")||"—"}</dd><dt>阻断字段</dt><dd>{evidence.data.blocked_fields.join("、")||"—"}</dd></dl><pre style={{whiteSpace:"pre-wrap",overflowWrap:"anywhere"}}>{JSON.stringify(evidence.data.field_evidence,null,2)}</pre></>:<p>{evidence.loading?"正在读取证据…":"未取得证据"}</p>}</div></>}
        {tab==="map"&&<><ErrorNotice error={places.error}/><div className="map-placeholder"><MapPinIcon size={28}/><span>后台已关联地点：{places.data?pageSummary(places.data):"未知"}</span><span>地图服务未接入，缺少坐标不推测工厂位置；只显示本批结果</span></div></>}
        {tab==="dedup"&&<><ErrorNotice error={suggestions.error||relations.error}/><div className="drawer-section__title">后台关联关系与建议（只读）</div><p>候选建议：{suggestions.data?pageSummary(suggestions.data):"未知"}；关系列表：{relations.data?pageSummary(relations.data):"未知"}。只在当前返回批次筛选本候选，不自动加载后续页。</p><pre style={{whiteSpace:"pre-wrap",overflowWrap:"anywhere"}}>{JSON.stringify({suggestions:suggestions.data?.items,relationships:relations.data?.items.filter(r=>r.candidate_id===d.raw.candidate_id)},null,2)}</pre><p>本批无记录不等同不存在关系；前端不执行身份合并。</p></>}

      </div></>}{current?.candidate_id&&(tab==="basic"||tab==="review")&&<ReviewPanel key={current.candidate_id} candidateId={current.candidate_id} onResult={()=>{list.refresh();detail.refresh();}}/>}</Drawer>
  </div>;
}
