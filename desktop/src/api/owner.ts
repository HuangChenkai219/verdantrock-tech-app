import type {ApiFault,Envelope} from './contracts.ts';
import {fault,normalizeFault} from './client.ts';

export const OWNER_ACTIONS=['enroll','reauth','activate_policy','migrate','source_review','seal','execute_seal','worker_execution','execute_worker','revoke'] as const;
export const STANDING_LABELS={standing_submit:'提交审核',standing_approve:'批准常设授权',standing_activate:'激活常设授权',standing_pause:'暂停常设授权',standing_resume:'恢复常设授权',standing_revoke:'撤销常设授权',standing_renew:'续期并创建草案'} as const;
export type StandingAction=keyof typeof STANDING_LABELS;
export type OwnerAction=typeof OWNER_ACTIONS[number]|StandingAction;
export type OwnerPayload=Record<string,unknown>;
export type OwnerRequest={operation:'status'|'materials'}|{operation:'receipt';operation_id:string}|{operation:'standing_catalog';after_id?:string}|{operation:'standing_history';id:string;before_revision?:string}|{operation:'apply';action:OwnerAction;operation_id:string;payload:OwnerPayload};
export interface OwnerRow {id:string;revision:string;value:Record<string,unknown>}
export interface OwnerStatus {locked:boolean;authenticated:boolean;enrolled:boolean;owner:OwnerRow|{enrolled:true}|null;policy:OwnerRow|null;decisions:OwnerRow[];actions:OwnerAction[];[key:string]:unknown}
export interface OwnerMaterials {pending_id?:string;revision?:string;legacy_subject_sha256?:string;current_processing_sha256?:string;file_sha256?:string;projection_sha256?:string;candidates?:Array<Record<string,unknown>>;action_payloads?:Partial<Record<OwnerAction,OwnerPayload>>;[key:string]:unknown}
export interface OwnerReceipt {state:'completed';operation_id:string;action:OwnerAction;result:Record<string,unknown>}
export interface OwnerPending {operation_id:string;action:OwnerAction}
type OwnerStorage={read():unknown;save(value:OwnerPending|null):void};
export type OwnerApi={execute<T=Record<string,unknown>>(request:OwnerRequest):Promise<Envelope<T>>};
const record=(value:unknown):value is Record<string,unknown>=>!!value&&typeof value==='object'&&!Array.isArray(value);
const uuid=(value:unknown):value is string=>typeof value==='string'&&/^[a-f0-9]{8}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{12}$/i.test(value);
export const standingAction=(value:unknown):value is StandingAction=>typeof value==='string'&&Object.prototype.hasOwnProperty.call(STANDING_LABELS,value);
const action=(value:unknown):value is OwnerAction=>typeof value==='string'&&((OWNER_ACTIONS as readonly string[]).includes(value)||standingAction(value));
const authorityKeys=new Set(['windows','actor','role','proof','windows_proof','session_claim','bearer','token','access_token','credential_verified','sid_sha256','native_exe_sha256','challenge_id','nonce','signature','host_key','key_hex']);
const secretKeys=new Set(['session_claim','bearer','token','access_token','key_hex','protected_key']);
function secretsAbsent(value:unknown,depth=0):boolean {
 if(depth>30)return false;
 if(Array.isArray(value))return value.every(item=>secretsAbsent(item,depth+1));
 if(record(value))return Object.entries(value).every(([key,item])=>!secretKeys.has(key.toLowerCase())&&secretsAbsent(item,depth+1));
 return true;
}
function safePayload(value:unknown,depth=0):boolean {
 if(depth>20)return false;
 if(Array.isArray(value))return value.every(item=>safePayload(item,depth+1));
 if(record(value))return Object.entries(value).every(([key,item])=>!authorityKeys.has(key.toLowerCase())&&safePayload(item,depth+1));
 return value===null||['string','number','boolean'].includes(typeof value);
}
function requestValid(value:OwnerRequest):boolean {
 if(!record(value))return false;
 if(value.operation==='status'||value.operation==='materials')return Object.keys(value).length===1;
 if(value.operation==='receipt')return Object.keys(value).length===2&&uuid(value.operation_id);
 if(value.operation==='standing_catalog')return Object.keys(value).every(k=>['operation','after_id'].includes(k))&&(value.after_id===undefined||uuid(value.after_id));
 if(value.operation==='standing_history')return Object.keys(value).every(k=>['operation','id','before_revision'].includes(k))&&uuid(value.id)&&(value.before_revision===undefined||/^\d{1,18}$/.test(value.before_revision));
 return value.operation==='apply'&&Object.keys(value).length===4&&action(value.action)&&uuid(value.operation_id)&&record(value.payload)&&safePayload(value.payload);
}
export function createOwnerApi(transport:(request:OwnerRequest)=>Promise<unknown>):OwnerApi {
 return {async execute<T>(request:OwnerRequest):Promise<Envelope<T>>{
  if(!requestValid(request))throw fault('owner_request_invalid');
  try {
   const response=await transport(request);
   if(!record(response)||response.api_version!=='lead-http.v1'||typeof response.request_id!=='string'||!record(response.data))throw fault('invalid_api_response');
   if(!secretsAbsent(response.data))throw fault('invalid_api_response');
   return response as unknown as Envelope<T>;
  }catch(error){throw normalizeFault(error);}
 }};
}
export const ownerApi=createOwnerApi(async request=>{
 if(typeof window==='undefined'||!window.__TAURI_INTERNALS__)throw fault('native_owner_required');
 return window.__TAURI_INTERNALS__.invoke('api_owner',{request});
});
export function ownerStatus(value:unknown):OwnerStatus {
 const row=(item:unknown)=>record(item)&&typeof item.id==='string'&&typeof item.revision==='string'&&record(item.value);
 if(!record(value)||typeof value.locked!=='boolean'||typeof value.authenticated!=='boolean'||typeof value.enrolled!=='boolean'||!('owner'in value)||value.owner!==null&&!row(value.owner)&&!(record(value.owner)&&value.owner.enrolled===true)||!('policy'in value)||value.policy!==null&&!row(value.policy)||!Array.isArray(value.decisions)||!value.decisions.every(row)||!Array.isArray(value.actions)||!value.actions.every(item=>action(item)||['standing_evidence','standing_draft','standing_supplement'].includes(item)))throw fault('invalid_api_response');
 return value as unknown as OwnerStatus;
}
export function ownerMaterials(value:unknown):OwnerMaterials {
 if(!record(value)||value.candidates!==undefined&&(!Array.isArray(value.candidates)||!value.candidates.every(record))||value.action_payloads!==undefined&&(!record(value.action_payloads)||!Object.entries(value.action_payloads).every(([key,payload])=>action(key)&&record(payload)&&safePayload(payload))))throw fault('invalid_api_response');
 return value;
}
export function ownerPolicyCurrent(status:OwnerStatus|null,now=Date.now()):boolean {
 const policy=status?.policy?.value,document=status?.policy_document;
 return !!policy&&record(document)&&typeof document.sha256==='string'&&/^[a-f0-9]{64}$/.test(document.sha256)&&typeof document.code_sha256==='string'&&/^[a-f0-9]{64}$/.test(document.code_sha256)&&policy.revoked===false&&policy.emergency_stopped===false&&Date.parse(String(policy.valid_until))>now&&policy.document_sha256===document.sha256&&policy.code_sha256===document.code_sha256;
}
export interface OwnerActionInput {reason:string;valid_until:string;display_name?:string;manual_source_review?:boolean;lawful_use_confirmed?:boolean;external_requirement?:string;target_id?:string}
export interface StandingGrant {
 snapshot:{id:string;revision:string;sha256:string;source:{provider_id:string;product_id:string;dataset_id:string};terms:Record<string,unknown>&{regions:Record<string,string[]>;subjects:{employees:string[];roles:string[]};purpose:string;valid_from:string;valid_until:string}};
 current_status:string;blocked_reason:string|null;actions:StandingAction[];
}
export function prepareStandingAction(selected:StandingAction,grant:StandingGrant,status:OwnerStatus,input:OwnerActionInput):OwnerPayload {
 if(!status.authenticated||status.locked||!grant.actions.includes(selected))throw fault('owner_action_unavailable');
 const {id,revision,sha256,terms}=grant.snapshot;
 const payload:OwnerPayload={id,revision,sha256};
 if(selected==='standing_renew'){
  const expiry=Date.parse(input.valid_until);
  if(!Number.isFinite(expiry)||expiry<=Math.max(Date.now(),Date.parse(terms.valid_until)))throw fault('owner_expiry_required');
  payload.terms={...terms,valid_from:new Date(Math.max(Date.now(),Date.parse(terms.valid_from))).toISOString(),valid_until:new Date(expiry).toISOString()};
 }
 if(['standing_approve','standing_pause','standing_revoke'].includes(selected)){
  if(input.reason.trim().length<3)throw fault('owner_reason_required');
  payload.reason=input.reason.trim();
 }
 if(selected==='standing_approve'){
  if(!status.policy)throw fault('owner_policy_materials_required');
  payload.policy_id=status.policy.id;payload.policy_revision=status.policy.revision;
 }
 return payload;
}
export function prepareOwnerAction(selected:OwnerAction,status:OwnerStatus|null,materials:OwnerMaterials|null,input:OwnerActionInput):OwnerPayload {
 if(selected==='enroll')return input.display_name?.trim()?{display_name:input.display_name.trim()}:{};
 if(selected==='reauth')return {};
 if(!status?.authenticated||status.locked)throw fault('owner_session_required');
 if(!input.reason.trim())throw fault('owner_reason_required');
 let payload:OwnerPayload;
 if(selected==='activate_policy'){
  const document=status.policy_document;
  if(!record(document)||typeof document.sha256!=='string'||! /^[a-f0-9]{64}$/.test(document.sha256))throw fault('owner_policy_materials_required');
  payload={document_sha256:document.sha256};
  if(status.policy)payload.revision=status.policy.revision;
 }else if(selected==='revoke'){
  const target=[status.policy,...status.decisions].find(row=>row&&row.id===input.target_id);
  if(!target)throw fault('owner_revoke_target_required');
  payload={target_id:target.id,revision:target.revision};
 }else {
  const current=materials?.action_payloads?.[selected];
  if(!record(current))throw fault('owner_action_unavailable');
  payload={...current};
 }
 payload.reason=input.reason.trim();
 if(['activate_policy','source_review','seal','worker_execution'].includes(selected)){
  const expiry=Date.parse(input.valid_until);
  const limit=selected==='activate_policy'?Date.now()+30*86400000:Date.parse(String(status.policy?.value.valid_until||''));
  if(!Number.isFinite(expiry)||!Number.isFinite(limit)||expiry<=Date.now()||expiry>limit)throw fault('owner_expiry_required');
  payload.valid_until=new Date(expiry).toISOString();
 }
 if(selected==='activate_policy'||selected==='source_review'){
  if(input.external_requirement!=='no_external_dual_identified')throw fault('owner_external_review_required');
  payload.external_requirement=input.external_requirement;
 }
 if(selected==='source_review'){
  if(!input.manual_source_review||!input.lawful_use_confirmed)throw fault('owner_manual_review_required');
  payload.manual_source_review=true;payload.lawful_use_confirmed=true;
 }
 return payload;
}
// Only immutable operation identities are durable. Credentials and payloads stay out of WebView storage.
export class OwnerFlow {
 pending:OwnerPending|null=null;busy=false;error:ApiFault|null=null;result:OwnerReceipt|null=null;
 private api:OwnerApi;private storage:OwnerStorage;
 constructor(api:OwnerApi,storage:OwnerStorage){this.api=api;this.storage=storage;try{const value=storage.read();if(value!==null&&(!record(value)||Object.keys(value).length!==2||!uuid(value.operation_id)||!action(value.action)))throw Error();this.pending=value as OwnerPending|null;}catch{this.error=fault('owner_storage_unavailable');}}
 private clear(){this.storage.save(null);this.pending=null;}
 private accept(value:unknown){
  const pending=this.pending;
  if(!pending||!record(value)||value.operation_id!==pending.operation_id||value.action!==pending.action)throw fault('owner_result_unknown');
  if(value.state==='cancelled'){this.clear();this.error=null;return;}
  if(value.state==='rejected'){
   if(!record(value.error)||typeof value.error.code!=='string'||!value.error.code||!record(value.result)||value.result.outcome!=='rejected'||value.result.code!==value.error.code)throw fault('owner_result_unknown');
   this.clear();this.result=null;this.error=fault(value.error.code);return;
  }
  if(value.state!=='completed'||!record(value.result))throw fault('owner_result_unknown');
  this.clear();this.result=value as unknown as OwnerReceipt;this.error=null;
 }
 async submit(selected:OwnerAction,id:string,payload:OwnerPayload){
  if(this.pending||this.busy||this.error?.code==='owner_storage_unavailable')return;
  const request:OwnerRequest={operation:'apply',action:selected,operation_id:id,payload};
  if(!requestValid(request)){this.error=fault('owner_request_invalid');return;}
  try{this.storage.save({operation_id:id,action:selected});this.pending={operation_id:id,action:selected};}catch{this.error=fault('owner_storage_unavailable');return;}
  this.busy=true;this.error=null;this.result=null;
  try{this.accept((await this.api.execute(request)).data);}catch(error){
   this.error=normalizeFault(error);
   if(['owner_cancelled','owner_not_dispatched','owner_credential_prompt_failed','owner_credential_unpack_failed','owner_windows_password_invalid','owner_credential_validation_failed','owner_verification_unavailable','owner_window_unavailable','owner_diagnostics_unavailable','owner_identity_unavailable','owner_identity_mismatch','owner_session_required','owner_session_expired','owner_host_unavailable','owner_host_binding_mismatch','native_owner_required'].includes(this.error.code)){try{this.clear();}catch{this.error=fault('owner_storage_unavailable');}}
  }finally{this.busy=false;}
 }
 async reconcile(){
  if(!this.pending||this.busy)return;
  this.busy=true;this.error=null;
  try{this.accept((await this.api.execute({operation:'receipt',operation_id:this.pending.operation_id})).data);}catch(error){this.error=normalizeFault(error);}finally{this.busy=false;}
 }
}
