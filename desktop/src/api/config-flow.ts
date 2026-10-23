import {fault,normalizeFault} from './client.ts';
import type {ApiFault,Envelope} from './contracts.ts';
export const CONFIG_KINDS=['country','region','industry','keyword','search_rule','provider','execution_policy'] as const;
export type ConfigKind=typeof CONFIG_KINDS[number];
export interface Configuration {id:string;kind:`configuration:${ConfigKind}`;owner:string;revision:string;value:Record<string,unknown>;effective:boolean;created_at:string;updated_at:string}
export interface ConfigBody {kind:ConfigKind;value:Record<string,unknown>}
export type ConfigWrite={operation:'create';operation_id:string;body:ConfigBody}|{operation:'update';operation_id:string;id:string;expected_revision:string;body:ConfigBody}|{operation:'batch';operation_id:string;items:ConfigBody[]};
export type ConfigRead={operation:'schema'}|{operation:'list';kind:ConfigKind;offset?:number}|{operation:'detail'|'activation';id:string}|{operation:'history';id:string;offset?:number}|{operation:'receipt';operation_id:string};
export type ConfigResult=Configuration|{items:Configuration[]};
interface Pending {operation_id:string;kinds:ConfigKind[];id?:string}
interface Storage {read:()=>Pending|null;save:(p:Pending|null)=>void}
interface Client {execute:(r:ConfigWrite|ConfigRead)=>Promise<Envelope<unknown>>}
interface State {pending:Pending|null;busy:boolean;receipt:ConfigResult|null;error:ApiFault|null}
export const configurationRows=(value:ConfigResult):Configuration[]=>'items' in value?value.items:[value];
export function isConfiguration(value:unknown):value is Configuration {
 const r=value as Configuration;return !!r&&typeof r==='object'&&/^[a-f0-9-]{36}$/.test(r.id)&&typeof r.revision==='string'&&/^\d+$/.test(r.revision)&&CONFIG_KINDS.some(k=>r.kind==='configuration:'+k)&&!!r.value&&typeof r.value==='object'&&!Array.isArray(r.value)&&typeof r.effective==='boolean';
}
/** Delivery tracking only: the Python service remains the configuration authority. */
export class ConfigFlow {
 state:State;private client:Client;private storage:Storage;private listeners=new Set<()=>void>();
 constructor(client:Client,storage:Storage){this.client=client;this.storage=storage;try{const pending=storage.read();if(pending&&(!/^[a-f0-9-]{36}$/.test(pending.operation_id)||!Array.isArray(pending.kinds)||!pending.kinds.length||pending.kinds.length>20||pending.kinds.some(k=>!CONFIG_KINDS.includes(k))))throw Error('invalid_pending');this.state={pending,busy:false,receipt:null,error:null};}catch{this.state={pending:null,busy:false,receipt:null,error:fault('configuration_storage_unavailable')};}}
 subscribe=(fn:()=>void)=>{this.listeners.add(fn);return()=>{this.listeners.delete(fn);};};
 private update(p:Partial<State>){this.state={...this.state,...p};this.listeners.forEach(f=>f());}
 private complete(value:unknown){
  const p=this.state.pending;if(!p)throw fault('receipt_mismatch');
  const data=value as ConfigResult;const rows=isConfiguration(data)?[data]:(data&&'items' in data?data.items:[]);
  if(!Array.isArray(rows)||rows.length!==p.kinds.length||rows.some((r,i)=>!isConfiguration(r)||r.kind!=='configuration:'+p.kinds[i])||(p.id&&rows[0].id!==p.id))throw fault('receipt_mismatch');
  this.storage.save(null);this.update({pending:null,receipt:data,error:null});
 }
 async submit(request:ConfigWrite){
  if(this.state.busy||this.state.pending||this.state.error?.code==='configuration_storage_unavailable')return;
  const pending:Pending={operation_id:request.operation_id,kinds:request.operation==='batch'?request.items.map(i=>i.kind):[request.body.kind],...(request.operation==='update'?{id:request.id}:{})};
  try{this.storage.save(pending);}catch{this.update({error:fault('configuration_storage_unavailable')});return;}
  this.update({pending,busy:true,receipt:null,error:null});
  try{this.complete((await this.client.execute(request)).data);}
  catch(e){const error=normalizeFault(e);this.update({error});if([400,401,403,404,409,422,428].includes(error.status)){try{this.storage.save(null);this.update({pending:null});}catch{this.update({error:fault('configuration_storage_unavailable')});}}else await this.lookup();}
  finally{this.update({busy:false});}
 }
 private async lookup(){
  const p=this.state.pending;if(!p)return;
  try{const r=(await this.client.execute({operation:'receipt',operation_id:p.operation_id})).data as {state:string;operation_id:string;receipt:unknown};
   if(r.state==='persisted'&&r.operation_id===p.operation_id)this.complete(r.receipt);else this.update({error:fault('configuration_result_unknown')});
  }catch(e){this.update({error:normalizeFault(e)});}
 }
 async reconcile(){if(this.state.busy||!this.state.pending)return;this.update({busy:true});try{await this.lookup();}finally{this.update({busy:false});}}
}
const flows=new Map<string,ConfigFlow>();
export class LatestRead {private sequence=0;start(){return ++this.sequence;}current(value:number){return value===this.sequence;}invalidate(){this.sequence++;}}
export function configFlow(identity:string,client:Client){let flow=flows.get(identity);if(!flow){const key='d14c1:pending:'+identity;flow=new ConfigFlow(client,{read:()=>JSON.parse(localStorage.getItem(key)||'null'),save:p=>{if(p)localStorage.setItem(key,JSON.stringify(p));else localStorage.removeItem(key);}});flows.set(identity,flow);}return flow;}
