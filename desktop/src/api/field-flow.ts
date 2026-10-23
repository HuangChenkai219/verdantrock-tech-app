import {fault,normalizeFault} from './client.ts';
import type {ApiFault,Envelope} from './contracts.ts';
export type FieldRead={operation:'fields';id:string}|{operation:'field_receipt';id:string;operation_id:string};
export type FieldWrite={operation:'field_proposal'|'field_decision'|'field_undo';id:string;operation_id:string;expected_revision:string;evidence_id?:string;action_id?:string;body:Record<string,unknown>};
export interface FieldReceipt {operation_id:string;status:'committed';action_id:string;evidence_id:string;revision:string;replayed:boolean}
interface Pending {id:string;operation_id:string;evidence_id?:string}
interface Storage {read:()=>Pending|null;save:(value:Pending|null)=>void}
interface Client {execute:(r:FieldRead|FieldWrite)=>Promise<Envelope<unknown>>}
const uuid=(v:unknown):v is string=>typeof v==='string'&&/^[a-f0-9]{8}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{12}$/.test(v);
/** Tracks delivery only. The backend decides field rights, state and reversibility. */
export class FieldFlow {
 state:{pending:Pending|null;busy:boolean;receipt:FieldReceipt|null;completedLeadId?:string;error:ApiFault|null};private listeners=new Set<()=>void>();private client:Client;private storage:Storage;
 constructor(client:Client,storage:Storage){this.client=client;this.storage=storage;try{const p=storage.read();if(p&&(!uuid(p.id)||!uuid(p.operation_id)||(p.evidence_id&&!uuid(p.evidence_id))))throw Error();this.state={pending:p,busy:false,receipt:null,error:null};}catch{this.state={pending:null,busy:false,receipt:null,error:fault('field_storage_unavailable')};}}
 subscribe=(f:()=>void)=>{this.listeners.add(f);return()=>{this.listeners.delete(f);};};
 private update(p:Partial<typeof this.state>){this.state={...this.state,...p};this.listeners.forEach(f=>f());}
 private complete(value:unknown){const r=value as FieldReceipt,p=this.state.pending;
  if(!p||!r||r.operation_id!==p.operation_id||r.status!=='committed'||!uuid(r.action_id)||!uuid(r.evidence_id)||!(/^[a-f0-9]{64}$/.test(r.revision))||typeof r.replayed!=='boolean'||p.evidence_id&&p.evidence_id!==r.evidence_id)throw fault('field_receipt_mismatch');
  this.storage.save(null);this.update({pending:null,receipt:r,completedLeadId:p.id,error:null});
 }
 async submit(request:FieldWrite){if(this.state.busy||this.state.pending||this.state.error?.code==='field_storage_unavailable')return;
  const marker={id:request.id,operation_id:request.operation_id,...(request.evidence_id?{evidence_id:request.evidence_id}:{})};
  try{this.storage.save(marker);}catch{this.update({error:fault('field_storage_unavailable')});return;}
  this.update({pending:marker,busy:true,receipt:null,completedLeadId:undefined,error:null});
  try{this.complete((await this.client.execute(request)).data);}catch(e){const error=normalizeFault(e);this.update({error});
   if([400,401,403,404,409,422,428].includes(error.status)){try{this.storage.save(null);this.update({pending:null});}catch{this.update({error:fault('field_storage_unavailable')});}}
   else await this.lookup();
  }finally{this.update({busy:false});}
 }
 private async lookup(){const p=this.state.pending;if(!p)return;try{const r=(await this.client.execute({operation:'field_receipt',id:p.id,operation_id:p.operation_id})).data as {operation_id:string;state:string;receipt:unknown};
  if(r.operation_id!==p.operation_id||r.state!=='persisted')throw fault('field_result_unknown');this.complete(r.receipt);
 }catch(e){this.update({error:normalizeFault(e)});}}
 async reconcile(){if(this.state.busy||!this.state.pending)return;this.update({busy:true});try{await this.lookup();}finally{this.update({busy:false});}}
}
