import {useEffect,useState} from 'react';
import {Table,type Column} from '../components/ui/Table';
import {Tabs} from '../components/ui/Tabs';
import {Drawer} from '../components/ui/Drawer';
import {Modal} from '../components/ui/Modal';
import {ConnectionBar,ErrorNotice,useConnection} from './connection';
import {ControlForm} from './ControlForm';
import {useControlFlow,useControlRead} from './control-client';
import {configurationApi} from './config-client';
import {CONFIG_KINDS,type Configuration} from './config-flow';
import type {ManagedRecord,ControlWrite} from './control-flow';
import type {ApiPage} from './contracts';
import type {Schema} from './config-form';
import {normalizeFault} from './client';
const labels:Record<string,string>={pending:'待审批',approved_non_executable:'业务批准 · 不可执行',rejected:'已拒绝',revoked:'已撤销',draft:'发布草稿',validated:'校验完成',approved:'已批准待发布',publishing:'发布意图待对账',published:'已发布隔离快照'};
export default function PublicationPanel({authorization=false}:{authorization?:boolean}){
 const connection=useConnection();const [offset,setOffset]=useState(0);const list=useControlRead<ApiPage<ManagedRecord>>({operation:authorization?'authorizations':'publications',offset});
 const schemas=useControlRead<{authorization:Schema;publication:Schema;capabilities:{administration:boolean}}>({operation:'schema'});const {flow,state,locked}=useControlFlow();
 const [opened,setOpened]=useState<string|null>(null);const detail=useControlRead<ManagedRecord>(opened?{operation:authorization?'authorization':'publication',id:opened}:null);
 const history=useControlRead<ApiPage<Record<string,unknown>>>(opened?{operation:authorization?'authorization_history':'publication_history',id:opened}:null);
 const diff=useControlRead<{items:unknown[]}>(!authorization&&opened?{operation:'diff',id:opened}:null);const authority=useControlRead<ApiPage<unknown>>(authorization?{operation:'authority'}:null);
 const [tab,setTab]=useState('detail');const [form,setForm]=useState<Record<string,unknown>|null>(null);const [configs,setConfigs]=useState<Configuration[]>([]);const [manualRefs,setManualRefs]=useState(false);const [directoryError,setDirectoryError]=useState<ReturnType<typeof normalizeFault>|null>(null);
 const [command,setCommand]=useState<string|null>(null);const [reason,setReason]=useState('');
 const refresh=()=>{list.refresh();detail.refresh();history.refresh();diff.refresh();authority.refresh();};
 useEffect(()=>{if(state.receipt){setForm(null);setCommand(null);refresh();}
 // eslint-disable-next-line react-hooks/exhaustive-deps
 },[state.receipt]);
 useEffect(()=>{setOpened(null);setForm(null);setCommand(null);},[connection.session?.employee_id]);
 async function create(){
  setDirectoryError(null);setManualRefs(false);const now=new Date();
  if(authorization){setForm({scope:{country_code:'',region:'',industries:[],purposes:['registry_identity'],providers:['sg_acra']},kind:'standing',valid_from:now.toISOString(),valid_until:new Date(now.getTime()+86400000*7).toISOString(),maximum_requests:20,maximum_daily_requests:10,maximum_cost_microusd:0,minimum_interval_seconds:86400,source_version:'discover_then_lock',license_reference:''});return;}
  try{const rows=(await Promise.all(CONFIG_KINDS.map(k=>configurationApi.directory(k)))).flat();setConfigs(rows);setForm({configurations:[],authorization_request_id:'',selection:null,limits:{max_requests:6,max_records:20,max_bytes:2097152,max_cost_usd:'0'}});}catch(e){setDirectoryError(normalizeFault(e));if(normalizeFault(e).status===403){setManualRefs(true);setConfigs([]);setForm({configurations:[],authorization_request_id:'',selection:null,limits:{max_requests:6,max_records:20,max_bytes:2097152,max_cost_usd:'0'}});}}
 }
 function submitAction(){const d=detail.data;if(!d||!command)return;const r:ControlWrite=authorization?{operation:'authorization_decision',operation_id:crypto.randomUUID(),id:d.id,expected_revision:d.revision,body:{action:command,reason}}:{operation:'publication_action',operation_id:crypto.randomUUID(),id:d.id,expected_revision:d.revision,action:(['approve','reject'].includes(command)?'decision':command) as 'validate'|'decision'|'publish'|'handoff'|'reconcile',body:['approve','reject'].includes(command)?{action:command,reason}:{}};void flow.submit(r);}
 const columns:Column<ManagedRecord>[]=[{key:'id',title:authorization?'申请编号':'发布编号',width:240,render:r=><span className="link">{r.id}</span>},{key:'status',title:'业务状态',width:170,render:r=>labels[String(r.value.status)]||String(r.value.status)},{key:'owner',title:'申请人',width:220},{key:'revision',title:'版本',width:60},{key:'updated_at',title:'更新时间',width:180}];
 return <div data-live-publication={authorization?'authorization':'publication'}>
  <ConnectionBar control/><div className="toolbar"><button className="btn btn--primary" disabled={locked||!schemas.data} onClick={()=>void create()}>{authorization?'申请来源授权':'新建发布草稿'}</button><button className="btn" onClick={refresh}>刷新{authorization?'审批与权威状态':'发布状态'}</button><span className="toolbar__meta">{authorization?'业务批准不签发生产授权；审批需另一管理员':'保存 ≠ 批准 ≠ 发布 ≠ Worker生效；仅隔离离线协议'}</span></div>
  <ErrorNotice error={list.error||directoryError||state.error}/>{state.pending&&<div className="notice notice--warning">未知结果 {state.pending.operation_id}，全部控制写入锁定。<button className="btn" disabled={state.busy} onClick={()=>void flow.reconcile()}>仅查询原操作回执</button></div>}
  {state.receipt&&<p data-control-receipt>已取得后台持久化回执；以重新查询的状态为准。{String((state.receipt.value as Record<string,unknown>|undefined)?.status||'')} · {JSON.stringify(state.receipt.execution_gate||{})}{!!state.receipt.execution_gate&&'权威与管理状态分别记录；权威撤销但元数据待确认时，可明确提交撤销以修复确认，不会再次撤销外部请求。'}</p>}
  <Table columns={columns} data={list.data?.items||[]} rowKey={r=>r.id} onRowClick={r=>{setOpened(r.id);setTab('detail');}} emptyTitle={list.loading?'正在读取真实记录':'暂无可见记录'}/>
  <div className="toolbar"><button className="btn btn--sm" disabled={!offset} onClick={()=>setOffset(Math.max(0,offset-100))}>上一批</button><button className="btn btn--sm" disabled={list.data?.next_offset==null} onClick={()=>setOffset(list.data!.next_offset!)}>下一批</button><span>总量未知 · 本批 {list.data?.items.length??0} 条</span></div>
  {authorization&&<div className="drawer-section"><h3>Worker 权威授权（synthetic，非生产许可）</h3><ErrorNotice error={authority.error}/><pre style={{maxHeight:200,overflow:'auto'}}>{JSON.stringify(authority.data,null,2)}</pre></div>}
  <Drawer open={!!opened} width={700} title={authorization?'来源授权申请与审计':'发布快照、差异与Worker交接'} onClose={()=>setOpened(null)} footer={<>{(authorization?['approve','reject','revoke']:['validate','approve','reject','publish','handoff','reconcile']).map(action=><button className="btn" disabled={locked||!detail.data||(['approve','reject','revoke','publish','handoff','reconcile'].includes(action)&&!schemas.data?.capabilities.administration)} title={!schemas.data?.capabilities.administration&&action!=='validate'?'服务端当前身份不具备管理审批权限':undefined} key={action} onClick={()=>{setReason('');setCommand(action);}}>{{approve:'批准',reject:'拒绝',revoke:'撤销',validate:'发布前校验',publish:'发布暂停计划',handoff:'隔离授权交接',reconcile:'本地回执对账'}[action]}</button>)}</>}>
   <button className="btn btn--sm" onClick={refresh}>重新读取当前版本</button><ErrorNotice error={detail.error||history.error||diff.error}/><Tabs items={[{key:'detail',label:'状态与快照'},{key:'history',label:'版本审计'},{key:'diff',label:'配置差异'}]} activeKey={tab} onChange={setTab}/>
   <p>所有操作由服务端校验身份、版本和许可。隔离交接只接受宿主预装的固定离线适配器；不会获得真实来源或销售权限。</p><pre style={{whiteSpace:'pre-wrap',overflowWrap:'anywhere'}} data-publication-detail>{JSON.stringify(tab==='detail'?detail.data:tab==='history'?history.data:authorization?{message:'申请修改需重新提交，保留原审批审计'}:diff.data,null,2)}</pre>
  </Drawer>
  <Modal open={!!form} title={authorization?'来源授权申请 · 隔离技术流程':'配置发布草稿'} width={680} onClose={()=>{if(!state.busy)setForm(null);}}>
   {!authorization&&manualRefs&&<p>当前身份无权读取配置目录；请填写管理员提供的配置ID及版本引用。不会使用Mock补齐。</p>}{!authorization&&!manualRefs&&<fieldset><legend>选择真实配置版本（六个必需领域；关键词可选）</legend>{configs.map(c=><label key={c.id} style={{display:'block',marginBottom:6}}><input type="checkbox" aria-label={`configuration:${c.id}`} checked={((form?.configurations||[]) as {id:string}[]).some(v=>v.id===c.id)} onChange={e=>setForm(f=>f?{...f,configurations:e.target.checked?[...(f.configurations as unknown[]),{id:c.id,revision:c.revision}]:(f.configurations as {id:string}[]).filter(v=>v.id!==c.id)}:f)}/>{c.kind.replace('configuration:','')} · {String(c.value.name||c.value.key||c.value.provider||c.value.industry||'')} · v{c.revision} · {c.id}</label>)}</fieldset>}
   {form&&schemas.data&&<ControlForm schema={authorization?schemas.data.authorization:manualRefs?schemas.data.publication:{...schemas.data.publication,properties:Object.fromEntries(Object.entries(schemas.data.publication.properties||{}).filter(([k])=>k!=='configurations'))}} value={form} onChange={setForm}/>}<ErrorNotice error={state.error}/><button className="btn btn--primary" disabled={locked} onClick={()=>form&&void flow.submit({operation:authorization?'request_authorization':'draft_publication',operation_id:crypto.randomUUID(),body:form})}>提交{authorization?'申请':'草稿'}</button>
  </Modal>
  <Modal open={!!command} title="确认受控业务操作" width={540} onClose={()=>{if(!state.busy)setCommand(null);}}>
   <p>操作：{command}；版本：{detail.data?.revision}。审批不等于生产授权；重复、自批、失效许可和不安全恢复将被后台拒绝。</p>{['approve','reject','revoke'].includes(command||'')&&<label>审批理由（至少10字符）<textarea className="input" aria-label="审批理由" value={reason} onChange={e=>setReason(e.target.value)}/></label>}<ErrorNotice error={state.error}/><button className="btn btn--primary" disabled={locked} onClick={submitAction}>提交审批发布操作</button>
  </Modal>
 </div>;
}
