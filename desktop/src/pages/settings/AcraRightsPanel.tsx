import {useState} from 'react';
import {Link} from 'react-router-dom';
import {fault,normalizeFault} from '../../api/client';
import {ErrorNotice,useConnection} from '../../api/connection';
import type {ApiFault} from '../../api/contracts';
import {useScopedLoad} from '../../system/client';

type Status={state:string;revision_id:string|null;columns:string[];filters:{columnName:string;value:string}[];
  retention:{metadata_days:number;csv_hours:number;candidate_days:number;review_days:number;audit_days:number};
  review_days:number;budget:{remaining:number;maximum:number};blockers:string[];execution_ready:boolean;
  last_execution:{execution_id:string;status:string;error:string|null}|null};
type Command={operation:'acra_rights_status'}|{operation:'acra_rights_approve';country:string;local_only:true}
  |{operation:'acra_rights_revoke';revision_id:string}|{operation:'acra_observed_execute'};
const outcomes:Record<string,string>={approved:'权利修订已批准',revoked:'权利修订已撤销',cancelled:'已取消'};

async function invoke<T>(request:Command):Promise<T>{
  const bridge=window.__TAURI_INTERNALS__;
  if(!bridge)throw fault('native_bridge_required');
  const response=await bridge.invoke('api_workspace',{request}) as {api_version:string;data:T};
  if(response?.api_version!=='lead-http.v1'||!response.data)throw fault('contract_mismatch');
  return response.data;
}

export function AcraRightsPanel(){
  const {session}=useConnection();
  const owner=session?.role==='admin'&&session.countries.includes('SG');
  const status=useScopedLoad('acra-rights:'+session?.employee_id,()=>invoke<Status>({operation:'acra_rights_status'}),owner);
  const [country,setCountry]=useState('');
  const [localOnly,setLocalOnly]=useState(false);
  const [busy,setBusy]=useState(false);
  const [outcome,setOutcome]=useState('');
  const [error,setError]=useState<ApiFault|null>(null);
  const execute=async(request:Command)=>{
    setBusy(true);setError(null);setOutcome('');
    try{
      const receipt=await invoke<{state:string;execution_id?:string;error?:string}>(request);
      setOutcome(receipt.execution_id
        ? `执行 ${receipt.execution_id} · ${receipt.state}${receipt.error?' · '+receipt.error:''}`
        : outcomes[receipt.state]??'请刷新查询权利状态');
    }catch(e){setError(normalizeFault(e));}
    finally{setBusy(false);status.refresh();}
  };
  const current=status.data;
  return <section className="setting-group" aria-label="ACRA C 数据使用权">
    <h2 className="setting-group__title">ACRA C 数据使用权</h2>
    <p>用于隔离候选、公司内部线索发现与人工复核。真实执行另行授权。</p>
    <Link className="link" to="/leads/database">查看隔离候选</Link>
    {owner&&<>
      <ErrorNotice error={status.error}/><ErrorNotice error={error}/>
      <button className="btn" type="button" disabled={busy} onClick={status.refresh}>刷新权利状态</button>
      {outcome&&<p role="status">{outcome}</p>}
      {current&&<>
        <p>{current.state==='APPROVED'?`有效修订 ${current.revision_id}`:'当前环境未绑定有效修订'}</p>
        <p>本机 UTC 日预算余量 {current.budget.remaining} / {current.budget.maximum}</p>
        <details><summary>查看范围与建议留存</summary>
          <p>{current.filters.map(filter=>`${filter.columnName} = ${filter.value}`).join('，')}</p>
          <p>{current.columns.join('、')}</p>
          <p>Metadata {current.retention.metadata_days} 日，原 CSV {current.retention.csv_hours} 小时，候选 {current.retention.candidate_days} 日，复核理由 {current.retention.review_days} 日，最小审计 {current.retention.audit_days} 日。审阅期上限 {current.review_days} 日。</p>
        </details>
        <div className="toolbar">
          <label>实际处理和存储国家 <input className="input" value={country} maxLength={2} placeholder="两位国家代码" onChange={e=>setCountry(e.target.value.toUpperCase())}/></label>
          <label><input type="checkbox" checked={localOnly} onChange={e=>setLocalOnly(e.target.checked)}/>仅本机处理，无云同步、远程内容备份或外部处理</label>
          <button className="btn btn--primary" type="button" disabled={busy||!localOnly||!/^[A-Z]{2}$/.test(country)}
            onClick={()=>void execute({operation:'acra_rights_approve',country,local_only:true})}>打开 Owner 原生审阅</button>
          {current.revision_id&&<button className="btn btn--danger" type="button" disabled={busy}
            onClick={()=>void execute({operation:'acra_rights_revoke',revision_id:current.revision_id!})}>复核并撤销</button>}
        </div>
        <div className="toolbar">
          <button className="btn" type="button" disabled={busy||!current.execution_ready}
            onClick={()=>void execute({operation:'acra_observed_execute'})}>审阅并执行一次 ACRA C 采集</button>
          {!current.execution_ready&&current.blockers.length>0&&<span>{current.blockers.join('、')}</span>}
        </div>
        {current.last_execution&&<p>最近一次执行 {current.last_execution.execution_id} · {current.last_execution.status}
          {current.last_execution.error?' · '+current.last_execution.error:''}</p>}
      </>}
    </>}
  </section>;
}
