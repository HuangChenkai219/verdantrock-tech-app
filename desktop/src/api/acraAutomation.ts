import {fault} from "./client";

export type AcraSchedule = {enabled:boolean; shards:string[]; local_time:string; timezone:string; missed_policy:"skip"|"coalesce"; background:boolean};
export type AcraStandingStatus = {
  rights:Record<string,string>;
  standing:{shards:string[]; manual:boolean; automatic:boolean; valid_until:string}|null;
  scheduler:{settings:AcraSchedule; host:boolean; next_run_at:string|null};
};
type Command = {operation:"acra_standing_approve"; shards:string[]}
  | {operation:"acra_standing_approve_sources"; shards:string[]}
  | {operation:"acra_standing_revoke"}
  | {operation:"acra_standing_manual"; shards:string[]; records:number}
  | {operation:"acra_standing_schedule"; shards:string[]; enabled:boolean; time:string; timezone:string; missed:"skip"|"coalesce"; background?:boolean}
  | {operation:"acra_close_unresolved"; batch_id:string; execution_id:string};

export async function automationCommand(command:Command, operation_id=crypto.randomUUID()) {
  const bridge=window.__TAURI_INTERNALS__;
  if(!bridge) throw fault("native_bridge_required");
  const response=await bridge.invoke("api_workspace",{request:{...command,operation_id}}) as
    {api_version:string; data:{state:string; error?:string; excluded?:Record<string,string>}};
  if(response?.api_version!=="lead-http.v1"||!response.data)throw fault("contract_mismatch");
  return response.data;
}
