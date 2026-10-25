export interface CaptureHost {
 status:string;attempt_consumed:boolean;owner_approval_installed?:boolean;
 http_response_received?:boolean;http_status?:number|null;response_bytes?:number;
 returned_records?:number|null;request_attempts?:number;projection_saved?:boolean;
 sealed_count?:number;committed_count?:number;filter_validated?:boolean;
}

export function captureView(host?:CaptureHost){
 const consumed=host?.attempt_consumed===true;
 const authorization=consumed?'本次授权已消耗，不可复用或重试':!host?'宿主状态未知，执行保持关闭':host.owner_approval_installed?'已登记本次批准；仍须可信宿主核验独立联网许可':'未登记本次外部批准';
 const validation=!consumed?'尚未执行真实请求':!host?.http_response_received?'未取得可验证的HTTP响应':host.status==='response_schema_stopped'?'真实响应已取得；结构校验未通过，已停止':host.filter_validated?'响应字段与筛选已核验；业务处理仍需独立批准':'来源、筛选及许可尚未完成全部校验，已停止';
 return {consumed,authorization,validation,status:host?.status||'宿主状态未知',records:host?.returned_records==null?'未知':String(host.returned_records),
  button:consumed?'本次授权已消耗 · 不可重试':'ACRA 真实采集 · 仍未授权',
  buttonTitle:consumed?'本次唯一尝试已消耗，不提供重试或备用请求':'真实请求仅允许经独立批准的可信宿主执行，普通UI不能触发'};
}
