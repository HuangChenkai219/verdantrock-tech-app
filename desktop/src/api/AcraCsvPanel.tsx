import {useEffect,useMemo,useRef,useState} from 'react';
import {Modal} from '../components/ui/Modal';
import {Table} from '../components/ui/Table';
import {ErrorNotice,useConnection} from './connection';
import {fault,normalizeFault} from './client';
import type {Envelope} from './contracts';
import {CsvFlow,type CsvMetadata,type CsvPending,type CsvRequest} from './acra-csv';

const api={async execute<T>(request:CsvRequest):Promise<Envelope<T>>{
 try{if(!window.__TAURI_INTERNALS__)throw fault('native_control_required');const v=await window.__TAURI_INTERNALS__.invoke('api_acra_csv',{request}) as Envelope<T>;
 if(v?.api_version!=='lead-http.v1'||!('data'in v))throw fault('invalid_api_response');return v;
 }catch(e){const f=normalizeFault(e);if(f.status===401)window.dispatchEvent(new CustomEvent('d13:identity-invalid',{detail:f}));throw f;}
}};
const DATASET='d_c0650f23e94c42e7a20921f4c5b75c24';
type CsvCapability={can_receive_real:boolean;reception?:{rights_allowed:boolean;workspace_enabled:boolean;session_allowed:boolean;service_configured:boolean}};
export function AcraCsvPanel(){
 const c=useConnection(),[tick,setTick]=useState(0),[open,setOpen]=useState(false),[rows,setRows]=useState<CsvPending[]>([]),[readError,setReadError]=useState<ReturnType<typeof normalizeFault>|null>(null);
 const [confirmed,setConfirmed]=useState(false);
 const [review,setReview]=useState<unknown|null>(null);
 const [capability,setCapability]=useState<{context:string;value:CsvCapability}|null>(null);
 const employee=c.session?.employee_id||'disconnected';
 const contextKey=JSON.stringify([employee,c.generation,c.session?.role,c.session?.countries,c.error?.code||null]);
 const currentContext=useRef(contextKey);currentContext.current=contextKey;
 const flow=useMemo(()=>new CsvFlow(api,{read:()=>localStorage.getItem('acra-csv-pending:'+employee),save:v=>v===null?localStorage.removeItem('acra-csv-pending:'+employee):localStorage.setItem('acra-csv-pending:'+employee,v)}),[employee,c.generation]);
 useEffect(()=>{let closed=false;setRows([]);setReadError(null);setReview(null);setCapability(null);if(!c.session||c.error)return;
 api.execute<CsvCapability>({operation:'catalog'}).then(r=>{if(!closed)setCapability({context:contextKey,value:r.data});}).catch(e=>{if(!closed)setReadError(normalizeFault(e));});
 api.execute<{items:CsvPending[]}>({operation:'imports'}).then(r=>{if(!closed){if(!Array.isArray(r.data.items))throw fault('invalid_api_response');setRows(r.data.items);}}).catch(e=>{if(!closed)setReadError(normalizeFault(e));});
 return()=>{closed=true;};},[contextKey,c.error,tick]);
 const available=capability?.context===contextKey?capability.value:null;
 const receive=available?.reception;
 const locked=c.session?.role!=='admin'||!!c.error||!!readError||available?.can_receive_real!==true||flow.busy||!!flow.pending||flow.error?.code==='csv_storage_unavailable';
 const metadata:CsvMetadata={dataset_id:DATASET,source_url:`https://data.gov.sg/datasets/${DATASET}/view`,downloaded_at:'2026-10-25T05:17:00Z',source_version:'2026-10-14',license_url:'https://data.gov.sg/open-data-licence',classification:'real_official_csv'};
 async function select(){if(locked)return;const task=flow.select(metadata);setTick(n=>n+1);await task;setConfirmed(false);setTick(n=>n+1);}
 async function confirm(){if(locked||!flow.selection||!confirmed)return;const task=flow.confirm(crypto.randomUUID(),flow.selection.selection_id,flow.selection.sha256);setTick(n=>n+1);await task;setTick(n=>n+1);if(flow.result)setOpen(false);}
 async function cancel(){if(flow.busy)return;await flow.cancel();setOpen(false);setTick(n=>n+1);}
 async function showReview(id:string){const expected=contextKey;try{const value=(await api.execute({operation:'detail',id})).data;if(currentContext.current===expected)setReview(value);}catch(e){if(currentContext.current===expected)setReadError(normalizeFault(e));}}
 return <section className="drawer-section" data-acra-csv><h3>官方 ACRA CSV 接收</h3>
  <p>C 是企业名称字母分片，不是混凝土行业全量。请自行从官方页面下载CSV，再选择文件。这里不联网、不封存、不启动Worker。</p>
  <p>支持UTF-8/BOM，最大128MiB；流式扫描后最多保留10条23951 / Local Company待审候选。原文件不改写；未知列及地址等未许可值不保存。</p>
  <p role="status">{receive?(`来源许可 ${receive.rights_allowed?'满足':'不满足'} · 当前工作区 ${receive.workspace_enabled?'支持接收':'禁止接收真实 CSV'} · 会话 ${receive.session_allowed?'权限有效':'无操作权限'} · 服务 ${receive.service_configured?'已装配':'未装配'}`):'尚未验证 CSV 接收能力。'}</p>
  <div className="toolbar"><button className="btn btn--primary" disabled={locked} onClick={()=>{setConfirmed(false);setOpen(true);}}>接收官方CSV</button><button className="btn" disabled={flow.busy} onClick={()=>setTick(n=>n+1)}>刷新CSV接收记录</button>{flow.pending&&<button className="btn" disabled={flow.busy} onClick={async()=>{const task=flow.reconcile();setTick(n=>n+1);await task;setTick(n=>n+1);}}>查询原CSV回执</button>}</div>
  <ErrorNotice error={readError||flow.error}/>{flow.pending&&<p role="status">结果尚未确认，操作 {flow.pending} 已锁定；只查询原回执，不重复上传。</p>}
  {flow.result&&<p role="status">已收到待审保存回执：{flow.result.id||flow.result.pending_id}。尚未正式封存或业务入库。</p>}
  <Table columns={[{key:'state',title:'状态',render:()=> '待独立来源与权利审核'},{key:'synthetic',title:'资料分类',render:r=>r.synthetic?'synthetic · 测试资料':r.metadata?.classification==='real_official_csv'?'已登记真实官方CSV · 待独立审批':'历史用户声明资料 · 尚未独立核实'},{key:'statistics',title:'扫描与候选',render:r=>JSON.stringify(r.statistics||{})},{key:'file_sha256',title:'文件SHA256'},{key:'retention_until',title:'待审保留至'},{key:'review',title:'来源证据',render:r=><button className="link" disabled={flow.busy} onClick={()=>void showReview(r.id||'')}>查看审查材料</button>}]} data={rows} rowKey={r=>r.id||r.pending_id||''} emptyTitle="尚无已验证的CSV接收回执"/>
  <p>正式封存须独立审核文件来源、版本、许可与投影摘要，并取得新的业务处理批准；后续仍经过原发布、Worker与字段权限门禁。没有真实文件和审批时不能宣称真实入库。</p>
  <Modal open={open} onClose={()=>void cancel()} title="接收官方ACRA CSV · 选择后确认">
   <p>仅接受已登记C数据集：版本2026-10-14；负责人声明下载时间2026-10-25 13:17（新加坡，分钟精度）。分类 real_official_csv；仍需独立来源、权利与业务批准。</p>
   <p>官方来源：{metadata.source_url}<br/>许可：{metadata.license_url}</p>
   {!flow.selection?<button className="btn btn--primary" disabled={locked} onClick={()=>void select()}>选择CSV并验证</button>:<>
    <dl><dt>文件</dt><dd>{flow.selection.basename}</dd><dt>字节数</dt><dd>{flow.selection.size}</dd><dt>SHA256</dt><dd style={{overflowWrap:'anywhere'}}>{flow.selection.sha256}</dd><dt>当前身份</dt><dd>{flow.selection.employee_id}</dd><dt>有效至</dt><dd>{flow.selection.expires_at}</dd><dt>来源版本 / 下载时间</dt><dd>{flow.selection.metadata.source_version} / {flow.selection.metadata.downloaded_at}</dd></dl>
    <label><input type="checkbox" checked={confirmed} onChange={e=>setConfirmed(e.target.checked)}/>我已核对以上文件摘要、来源及时间，确认仅发送到隔离待审保存；此操作不批准封存、Worker或正式入库。</label>
    <button className="btn btn--primary" disabled={locked||!confirmed} onClick={()=>void confirm()}>确认发送此CSV到隔离待审</button><button className="btn" disabled={flow.busy} onClick={()=>void cancel()}>取消此文件</button>
   </>}
   <p>选择文件仅在原生宿主持有只读句柄，不上传、不创建待审记录；页面不接收路径或文件内容。取消不会删除文件。</p>
  </Modal>
  <Modal open={review!==null} title="CSV 来源证据与独立审核材料" onClose={()=>setReview(null)}><p>文件完整性与官方真实性分别审核。下列材料不签发批准、不正式封存或启动Worker。synthetic分类不可改标志升级为真实来源。</p><pre style={{whiteSpace:'pre-wrap',overflowWrap:'anywhere'}}>{JSON.stringify(review,null,2)}</pre></Modal>
 </section>;
}
