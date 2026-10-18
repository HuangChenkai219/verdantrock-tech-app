import { createContext, useCallback, useContext, useEffect, useState, type ReactNode } from "react";
import { api, normalizeFault } from "./client";
import type { ApiFault, HealthDto, ReadRequest, SessionDto } from "./contracts";

interface ConnectionState { session:SessionDto|null; error:ApiFault|null; checking:boolean; generation:number; reconnect:()=>void }
const Context=createContext<ConnectionState>({session:null,error:null,checking:true,generation:0,reconnect:()=>{}});
export function ConnectionProvider({children}:{children:ReactNode}) {
  const [session,setSession]=useState<SessionDto|null>(null);
  const [error,setError]=useState<ApiFault|null>(null);
  const [checking,setChecking]=useState(true);
  const [generation,setGeneration]=useState(0);
  const reconnect=useCallback(()=>{setSession(null);setError(null);setChecking(true);setGeneration(v=>v+1);},[]);
  useEffect(()=>{
    const invalidate=(event:Event)=>{setSession(null);setError((event as CustomEvent<ApiFault>).detail);setChecking(false);};
    window.addEventListener("d13:identity-invalid",invalidate);
    return()=>window.removeEventListener("d13:identity-invalid",invalidate);
  },[]);
  useEffect(()=>{
    let cancelled=false;
    let busy=false;
    const check=async()=>{
      if(busy)return;busy=true;
      try {
        await api.read<HealthDto>({operation:"health"});
        const result=await api.read<SessionDto>({operation:"session"});
        if(!cancelled){setSession(result.data);setError(null);}
      } catch(e){if(!cancelled){setSession(null);setError(normalizeFault(e));}}
      finally{busy=false;if(!cancelled)setChecking(false);}
    };
    void check();const timer=window.setInterval(check,10000);
    return()=>{cancelled=true;clearInterval(timer);};
  },[generation]);
  return <Context.Provider value={{session,error,checking,generation,reconnect}}>{children}</Context.Provider>;
}
export const useConnection=()=>useContext(Context);

export function useRead<T>(request:ReadRequest|null) {
  const connection=useConnection();
  const key=JSON.stringify(request);
  const [state,setState]=useState<{data:T|null;error:ApiFault|null;loading:boolean;requestId:string}>({data:null,error:null,loading:!!request,requestId:""});
  const [revision,setRevision]=useState(0);
  useEffect(()=>{
    let cancelled=false;
    setState({data:null,error:null,loading:!!request,requestId:""});
    if(!request)return;
    if(connection.error){setState({data:null,error:connection.error,loading:false,requestId:connection.error.request_id});return;}
    if(!connection.session)return;
    api.read<T>(request).then(result=>{if(!cancelled)setState({data:result.data,error:null,loading:false,requestId:result.request_id});})
      .catch(e=>{if(!cancelled)setState({data:null,error:normalizeFault(e),loading:false,requestId:""});});
    return()=>{cancelled=true;};
    // Request identity, connection identity and explicit refresh control lifecycle; stale responses never restore old data.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  },[key,connection.generation,connection.session?.employee_id,connection.error?.code,revision]);
  return {...state,refresh:()=>setRevision(v=>v+1)};
}

export function ErrorNotice({error}:{error:ApiFault|null}) {
  if(!error)return null;
  const label=error.code==="save_file_exists"?"本机文件已存在，请明确选择新的CSV文件名":error.code==="local_save_unconfirmed"?"后台下载已有回执，本机保存未确认；请核对文件，禁止盲目重试":error.status===410?"导出已过期，请重新核对范围后申请":error.status===401?"开发身份无效或已到期":error.status===403?"后台拒绝：权限或业务条件不足":error.status===409?"后台拒绝：数据/版本已变化或操作不可执行，请重新查询":error.status===422?"后台拒绝：参数或独立证据条件不满足":error.status===503?"服务不可用或隔离条件未满足":["review_result_unknown","export_result_unknown"].includes(error.code)?"操作结果未确认，请仅查询回执，禁止重发":error.code==="api_timeout"?"API请求超时":"连接或契约错误";
  return <div className="notice notice--warning" role="alert" data-api-error={error.code}>
    {label} · {error.status||"网络"} / {error.code}{error.request_id&&` · request_id: ${error.request_id}`}{error.fields.length?` · 字段：${error.fields.join("、")}`:""}。未回退演示数据。
  </div>;
}

export function ConnectionBar({review=false}:{review?:boolean}) {
  const c=useConnection();
  return <div className="toolbar" data-connection-state={c.session?"connected":c.checking?"connecting":"disconnected"}>
    <span className="tag">{c.checking?"连接隔离 API…":c.session?`隔离 API · ${c.session.role} · ${c.session.countries.join(",")}`:"隔离 API 未连接"}</span>
    <span className="toolbar__meta">{review?"隔离复核/合规导出 · Sales独立门禁 · 无真实采集授权":"只读 · 无真实采集授权 · 业务写操作未接入"}</span>
    <button className="btn btn--sm" onClick={c.reconnect}>重新连接</button><ErrorNotice error={c.error}/>
  </div>;
}
