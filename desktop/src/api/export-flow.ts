import {fault,normalizeFault} from "./client.ts";
import type {ApiFault,Envelope,ExportJob,ExportRequest,ExportSave,ReadRequest} from "./contracts.ts";
type Pending={operation_id:string;operation:"create"|"save";export_id?:string};
interface Storage {read:()=>Pending|null;save:(p:Pending|null)=>void}
interface Client {execute:(r:ExportRequest)=>Promise<Envelope<ExportJob|ExportSave>>;read:<T>(r:ReadRequest)=>Promise<Envelope<T>>}
interface State {pending:Pending|null;busy:boolean;job:ExportJob|null;saved:ExportSave|null;error:ApiFault|null}
/** Transport delivery tracking only. Never retries POST or audited download. */
export class ExportFlow {
  state:State;private client:Client;private storage:Storage;private listeners=new Set<()=>void>();
  constructor(client:Client,storage:Storage){this.client=client;this.storage=storage;try{this.state={pending:storage.read(),busy:false,job:null,saved:null,error:null};}catch{this.state={pending:null,busy:false,job:null,saved:null,error:fault("export_storage_unavailable")};}}
  subscribe=(fn:()=>void)=>{this.listeners.add(fn);return()=>{this.listeners.delete(fn);};};
  private update(p:Partial<State>){this.state={...this.state,...p};this.listeners.forEach(fn=>fn());}
  private complete(value:ExportJob|ExportSave){
    const pending=this.state.pending;if(!pending)throw fault("receipt_mismatch");
    if(pending.operation==="create"){
      const job=value as ExportJob;
      if(job.kind!=="export"||typeof job.id!=="string"||job.value?.operation_id!==pending.operation_id||!["completed","failed","processing"].includes(job.value.status))throw fault("receipt_mismatch");
      this.storage.save(null);this.update({pending:null,job,error:null});
    }else{
      const saved=value as ExportSave;
      if(saved.operation_id!==pending.operation_id||saved.export_id!==pending.export_id||!["saved","cancelled"].includes(saved.state))throw fault("receipt_mismatch");
      if(saved.state==="saved"&&(!/^[a-f0-9]{64}$/.test(saved.sha256||"")||!Number.isInteger(saved.bytes)||(saved.bytes??0)<=0))throw fault("invalid_save_receipt");
      this.storage.save(null);this.update({pending:null,saved,error:null});
    }
  }
  async submit(request:Exclude<ExportRequest,{operation:"status"}>){
    if(this.state.busy||this.state.pending||this.state.error?.code==="export_storage_unavailable")return;
    const pending:Pending={operation:request.operation,operation_id:request.operation_id,...(request.operation==="save"?{export_id:request.export_id}:{})};
    try{this.storage.save(pending);}catch{this.update({error:fault("export_storage_unavailable")});return;}
    this.update({pending,busy:true,error:null,saved:null,job:request.operation==="create"?null:this.state.job});
    try{this.complete((await this.client.execute(request)).data);}
    catch(e){const error=normalizeFault(e);this.update({error});if([400,401,403,404,409,410,422,428].includes(error.status)){
      try{this.storage.save(null);this.update({pending:null});}catch{this.update({error:fault("export_storage_unavailable")});}
    }else await this.lookup();}finally{this.update({busy:false});}
  }
  private async lookup(){
    const p=this.state.pending;if(!p)return;
    try{
      if(p.operation==="create"){
        const result=await this.client.read<{state:string;operation_id:string;receipt:ExportJob|null}>({operation:"export_operation",operation_id:p.operation_id});
        if(result.data.state==="persisted"&&result.data.operation_id===p.operation_id&&result.data.receipt)this.complete(result.data.receipt);
        else this.update({error:fault("export_result_unknown")});
      }else{
        const result=await this.client.execute({operation:"status",operation_id:p.operation_id});
        if((result.data as ExportSave).state!=="not_found")this.complete(result.data);
        else {
          const remote=await this.client.read<{state:string}>({operation:"export_operation",operation_id:p.operation_id});
          this.update({error:fault(remote.data.state==="persisted"?"local_save_unconfirmed":"export_result_unknown")});
        }
      }
    }catch(e){this.update({error:normalizeFault(e)});}
  }
  async reconcile(){if(this.state.busy||!this.state.pending)return;this.update({busy:true});try{await this.lookup();}finally{this.update({busy:false});}}
}
const flows=new Map<string,ExportFlow>();
export function exportFlow(identity:string,client:Client){
  let flow=flows.get(identity);if(!flow){const key=`d14b:pending:${identity}`;
    flow=new ExportFlow(client,{read:()=>{const raw=localStorage.getItem(key);if(!raw)return null;const p=JSON.parse(raw) as Pending;if(!p||!["save","create"].includes(p.operation)||typeof p.operation_id!=="string"||(p.operation==="save"&&typeof p.export_id!=="string"))throw Error("invalid_pending");return p;},save:p=>{if(p)localStorage.setItem(key,JSON.stringify(p));else localStorage.removeItem(key);}});flows.set(identity,flow);}
  return flow;
}
