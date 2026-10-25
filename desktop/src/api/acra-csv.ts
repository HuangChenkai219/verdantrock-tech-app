import type {Envelope,ApiFault} from './contracts';
export interface CsvMetadata {dataset_id:string;source_url:string;downloaded_at:string;source_version:string;license_url:string;classification:'synthetic_fixture'|'user_supplied_official_claim'|'real_official_csv'}
export type CsvRequest={operation:'catalog'|'imports'}|{operation:'detail';id:string}|{operation:'receipt';operation_id:string}|{operation:'select';metadata:CsvMetadata}|{operation:'confirm';selection_id:string;operation_id:string}|{operation:'cancel';selection_id:string};
export interface CsvSelection {state:'selected';selection_id:string;basename:string;size:number;sha256:string;metadata:CsvMetadata;employee_id:string;expires_at:string}
export interface CsvPending {id?:string;pending_id?:string;operation_id?:string;state:string;synthetic?:boolean;file_sha256?:string;projection_sha256?:string;sha256?:string;source_version?:string;retention_until?:string;statistics?:Record<string,number>;metadata?:CsvMetadata}
type Api={execute<T=CsvPending>(request:CsvRequest):Promise<Envelope<T>>};
type Storage={read():string|null;save(value:string|null):void};
const uuid=(s:unknown):s is string=>typeof s==='string'&&/^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i.test(s);
function error(value:unknown):ApiFault{const e=value as Partial<ApiFault>;return {code:typeof e?.code==='string'?e.code:'csv_result_unknown',status:e?.status||0,request_id:'',fields:[]};}
// Only dispatched operation identities are durable. Selection handles stay native.
export class CsvFlow {
 pending:string|null=null;busy=false;error:ApiFault|null=null;result:CsvPending|null=null;selection:CsvSelection|null=null;
 private api:Api;private storage:Storage;
 constructor(api:Api,storage:Storage){this.api=api;this.storage=storage;try{const p=storage.read();if(p!==null&&!uuid(p))throw Error();this.pending=p;}catch{this.error=error({code:'csv_storage_unavailable'});}}
 private clear(){this.storage.save(null);this.pending=null;}
 async reconcile(){if(!this.pending||this.busy)return;this.busy=true;try{
  const v=(await this.api.execute<CsvPending>({operation:'receipt',operation_id:this.pending})).data;
  if(v.state!=='completed'||v.operation_id!==this.pending||!uuid(v.pending_id)||!v.sha256||!/^[a-f0-9]{64}$/.test(v.sha256))throw {code:'csv_result_unknown'};
  this.clear();this.result=v;this.error=null;
 }catch(e){this.error=error(e);}finally{this.busy=false;}}
 async select(metadata:CsvMetadata){if(this.pending||this.busy||this.error?.code==='csv_storage_unavailable')return;if(this.selection)await this.cancel();this.busy=true;this.error=null;this.result=null;
  try{const v=(await this.api.execute<CsvSelection|{state:'cancelled'}>({operation:'select',metadata})).data;
   if(v.state==='cancelled')return;
   if(v.state!=='selected'||!uuid(v.selection_id)||!/^[a-f0-9]{64}$/.test(v.sha256)||!Number.isFinite(Date.parse(v.expires_at)))throw {code:'invalid_api_response'};
   this.selection=v;
  }catch(e){this.error=error(e);}finally{this.busy=false;}}
 async cancel(){if(this.busy||!this.selection)return;const id=this.selection.selection_id;this.selection=null;this.busy=true;try{await this.api.execute({operation:'cancel',selection_id:id});}catch(e){this.error=error(e);}finally{this.busy=false;}}
 async confirm(key:string,selection_id:string,displayed_sha256:string){
  if(this.pending||this.busy||this.error?.code==='csv_storage_unavailable')return;
  const selected=this.selection;
  if(!uuid(key)||!selected||selected.selection_id!==selection_id||selected.sha256!==displayed_sha256||Date.parse(selected.expires_at)<=Date.now()){this.error=error({code:'csv_selection_invalid'});return;}
  try{this.storage.save(key);this.pending=key;}catch{this.error=error({code:'csv_storage_unavailable'});return;}
  this.selection=null;this.busy=true;this.error=null;this.result=null;
  try{const v=(await this.api.execute<CsvPending>({operation:'confirm',operation_id:key,selection_id})).data;
   if(v.operation_id!==key||v.state!=='PENDING_INDEPENDENT_SOURCE_REVIEW'||!uuid(v.id)||v.file_sha256!==displayed_sha256)throw {code:'csv_result_unknown'};
   this.clear();this.result=v;
  }catch(e){this.error=error(e);
   const preUpload=['csv_selection_invalid','csv_selection_expired','csv_identity_changed','csv_asset_unregistered','csv_read_failed','csv_file_changed','csv_selection_limit'].includes(this.error.code);
   if(preUpload||[400,401,403,413,422,428].includes(this.error.status)||this.error.status===409&&['duplicate_identity','idempotency_conflict'].includes(this.error.code)){try{this.clear();}catch{this.error=error({code:'csv_storage_unavailable'});}}
  }finally{this.busy=false;}
  if(this.pending)await this.reconcile();
 }
}
