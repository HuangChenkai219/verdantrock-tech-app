import { createContext, useCallback, useContext, useEffect, useState, type ReactNode } from "react";
import { api, normalizeFault } from "./client";
import type { ApiFault, HealthDto, ReadRequest, SessionDto } from "./contracts";

interface ConnectionState { session:SessionDto|null; health:HealthDto|null; error:ApiFault|null; checking:boolean; generation:number; reconnect:()=>void }
const Context=createContext<ConnectionState>({session:null,health:null,error:null,checking:true,generation:0,reconnect:()=>{}});
export function ConnectionProvider({children}:{children:ReactNode}) {
  const [session,setSession]=useState<SessionDto|null>(null);
  const [health,setHealth]=useState<HealthDto|null>(null);
  const [error,setError]=useState<ApiFault|null>(null);
  const [checking,setChecking]=useState(true);
  const [generation,setGeneration]=useState(0);
  const reconnect=useCallback(()=>{setSession(null);setHealth(null);setError(null);setChecking(true);setGeneration(v=>v+1);},[]);
  useEffect(()=>{
    const invalidate=(event:Event)=>{setSession(null);setHealth(null);setError((event as CustomEvent<ApiFault>).detail);setChecking(false);};
    window.addEventListener("d13:identity-invalid",invalidate);
    return()=>window.removeEventListener("d13:identity-invalid",invalidate);
  },[]);
  useEffect(()=>{
    let cancelled=false;
    let busy=false;
    const check=async()=>{
      if(busy)return;busy=true;
      try {
        const heartbeat=await api.read<HealthDto>({operation:"health"});
        const result=await api.read<SessionDto>({operation:"session"});
        if(!cancelled){setSession(result.data);setHealth(heartbeat.data);setError(null);}
      } catch(e){if(!cancelled){setSession(null);setHealth(null);setError(normalizeFault(e));}}
      finally{busy=false;if(!cancelled)setChecking(false);}
    };
    void check();const timer=window.setInterval(check,10000);
    return()=>{cancelled=true;clearInterval(timer);};
  },[generation]);
  return <Context.Provider value={{session,health,error,checking,generation,reconnect}}>{children}</Context.Provider>;
}
export const useConnection=()=>useContext(Context);

export function useRead<T>(request:ReadRequest|null, revalidateMs?:number) {
  const connection=useConnection();
  const key=JSON.stringify(request);
  const [state,setState]=useState<{data:T|null;error:ApiFault|null;loading:boolean;requestId:string;validatedAt?:number}>({data:null,error:null,loading:!!request,requestId:""});
  const [revision,setRevision]=useState(0);
  useEffect(()=>{
    let cancelled=false;
    setState({data:null,error:null,loading:!!request,requestId:""});
    if(!request)return;
    if(connection.error){setState({data:null,error:connection.error,loading:false,requestId:connection.error.request_id});return;}
    if(!connection.session)return;
    let busy=false;
    const refresh=async()=>{
      if(busy)return;
      busy=true;
      try{
        const result=await api.read<T>(request);
        if(!cancelled)setState({data:result.data,error:null,loading:false,requestId:result.request_id,validatedAt:Date.now()});
      }catch(e){if(!cancelled)setState({data:null,error:normalizeFault(e),loading:false,requestId:""});}
      finally{busy=false;}
    };
    void refresh();
    const timer=revalidateMs===undefined?undefined:window.setInterval(refresh,revalidateMs);
    return()=>{cancelled=true;clearInterval(timer);};
    // Request identity, connection identity and explicit refresh control lifecycle; stale responses never restore old data.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  },[key,connection.generation,connection.session?.employee_id,connection.session?.role,JSON.stringify(connection.session?.countries),connection.error?.code,revision,revalidateMs]);
  return {...state,refresh:()=>setRevision(v=>v+1)};
}

export function ErrorNotice({error}:{error:ApiFault|null}) {
  if(!error)return null;
  const localLabels:Record<string,string>={safe_start_route_unavailable:"安全启动模式未开放此业务接口",dev_local_route_unavailable:"当前本机服务尚未开放此接口",dev_local_route_write_unavailable:"当前本机服务尚未开放此写操作",acra_rights_result_check_required:"权利操作未确认，请先刷新状态核对原结果",workspace_busy:'工作区管理器正在处理另一操作，请稍后刷新；本次请求未执行',workspace_shared_running_requires_stop:'该目录由其他后台占用，无法接管；请从原启动器核实并停止其所属进程',workspace_database_invalid:'工作区数据库完整性检查失败，恢复已阻断',workspace_unsupported_schema:'工作区数据库版本尚不兼容，未自动迁移',workspace_database_identity_mismatch:'数据库绑定位置或所属工作区不一致，恢复已阻断',workspace_managed_identity_required:'历史目录缺少合法开发身份管理库，不能自动恢复或补建身份',workspace_fixture_identity_unavailable:'原开发员工已停用或身份/角色范围不一致，不能续用',workspace_result_query_required:'工作区操作结果待确认，只能查询原回执；不要重复启动',workspace_path_invalid:'工作区宿主路径或文件安全校验失败',workspace_start_failed:'隔离后台启动失败，请检查工作区状态和本机诊断',workspace_owned_shutdown_incomplete:'所属进程尚未确认完整退出，工作区状态待核实',system_storage_unavailable:'无法可靠保存操作标记，系统设置写入已关闭',system_writes_disabled:'当前宿主尚未开放隔离系统设置写入',system_result_query_required:'该系统操作已投递，只能查询原回执'};
  if(localLabels[error.code])return <div className="notice notice--warning" role="alert" data-api-error={error.code}>{localLabels[error.code]} · {error.code}</div>;
  const configurationLabels:Record<string,string>={control_result_unknown:"任务或审批写入结果未确认，全部控制写入锁定，请查询原回执",control_storage_unavailable:"无法可靠保存待确认操作，控制写入已关闭",control_writes_disabled:"当前宿主未启用隔离任务与审批写入",configuration_result_unknown:'配置保存结果未确认，请只查询原回执，禁止重发',configuration_directory_incomplete:'配置引用目录超过当前有界读取范围，保持写入关闭',configuration_storage_unavailable:'无法可靠保存待确认操作标记，配置写入已关闭',configuration_form_invalid:'配置字段格式无效，请检查边界JSON等输入',configuration_writes_disabled:'当前宿主未启用隔离配置草稿写入'};
  if(configurationLabels[error.code])return <div className="notice notice--warning" role="alert" data-api-error={error.code}>{configurationLabels[error.code]} · {error.status||'本机'} / {error.code}。未回退演示数据。</div>;
  const label=error.code==="save_file_exists"?"本机文件已存在，请明确选择新的CSV文件名":error.code==="local_save_unconfirmed"?"后台下载已有回执，本机保存未确认；请核对文件，禁止盲目重试":error.status===410?"导出已过期，请重新核对范围后申请":error.status===401?"开发身份无效或已到期":error.status===403?"后台拒绝：权限或业务条件不足":error.status===409?"后台拒绝：数据/版本已变化或操作不可执行，请重新查询":error.status===422?"后台拒绝：参数或独立证据条件不满足":error.status===503?"服务不可用或隔离条件未满足":["review_result_unknown","export_result_unknown"].includes(error.code)?"操作结果未确认，请仅查询回执，禁止重发":error.code==="api_timeout"?"API请求超时":"连接或契约错误";
  return <div className="notice notice--warning" role="alert" data-api-error={error.code}>
    {label} · {error.status||"网络"} / {error.code}{error.request_id&&` · request_id: ${error.request_id}`}{error.fields.length?` · 字段：${error.fields.join("、")}`:""}。未回退演示数据。
  </div>;
}

export function ConnectionBar({review=false,configuration=false,control=false,crm=false,material=false,system=false}:{review?:boolean;configuration?:boolean;control?:boolean;crm?:boolean;material?:boolean;system?:boolean}) {
  const c=useConnection();
  const runtime=c.health?.startup_profile;
  const normalHints=runtime==="DEV_LOCAL_NORMAL"?"本机正常模式 · ACRA 经现有授权按需执行":
    runtime==="SAFE_START"?"本机安全启动 · 自动调度关闭":null;
  return <div className="toolbar" data-connection-state={c.session?"connected":c.checking?"connecting":"disconnected"}>
    <span className="tag">{c.checking?"连接隔离 API…":c.session?`隔离 API · ${c.session.role} · ${c.session.countries.join(",")}`:"隔离 API 未连接"}</span>
    <span className="toolbar__meta">{system?'个人资料/通知已读/会话撤销已接线 · 独立业务回执 · 不启动采集':material?'隔离研发 · 独立资料与试验 · 无生产迁移 · 不自动生成研发结论':crm?'隔离CRM · 独立客户主档 · 线索准入独立校验 · 无生产迁移':configuration?'隔离配置草稿 · 保存不发布/激活/启动采集':review?"隔离复核/合规导出 · 销售准入独立校验":normalHints??(control?'隔离任务、审批和发布':'当前本机连接')}</span>
    <button className="btn btn--sm" onClick={c.reconnect}>重新连接</button><ErrorNotice error={c.error}/>
  </div>;
}
