import type { ApiFault, Envelope, ReadRequest, ReviewOperation, ReviewReceipt, ReviewWrite } from "./contracts.ts";
import { fault, normalizeFault, validReceipt } from "./client.ts";

export interface PendingReview {candidate_id:string;operation_id:string;expected_revision:string}
interface Persistence {read:()=>PendingReview|null;save:(value:PendingReview|null)=>void}
interface Client {write:(request:ReviewWrite)=>Promise<Envelope<ReviewReceipt>>;read:<T>(request:ReadRequest)=>Promise<Envelope<T>>}
export interface ReviewState {pending:PendingReview|null;busy:boolean;receipt:ReviewReceipt|null;error:ApiFault|null;requestId:string;candidateId:string|null}
export const receiptForCandidate=(state:ReviewState,candidateId:string)=>state.receipt?.candidate_id===candidateId?state.receipt:null;
/** A delivery state tracker, not a business state machine. Never retries POST. */
export class ReviewFlow {
  state:ReviewState;
  private client:Client;
  private storage:Persistence;
  private listeners=new Set<()=>void>();
  constructor(client:Client,storage:Persistence){
    this.client=client;this.storage=storage;
    try {const pending=storage.read();this.state={pending,busy:false,receipt:null,error:null,requestId:"",candidateId:pending?.candidate_id||null};}
    catch {this.state={pending:null,busy:false,receipt:null,error:fault("review_storage_unavailable"),requestId:"",candidateId:null};}
  }
  subscribe=(listener:()=>void)=>{this.listeners.add(listener);return()=>{this.listeners.delete(listener);};};
  private update(patch:Partial<ReviewState>){this.state={...this.state,...patch};this.listeners.forEach(fn=>fn());}
  private complete(receipt:ReviewReceipt,requestId:string){
    if(!validReceipt(receipt)||receipt.candidate_id!==this.state.pending?.candidate_id||receipt.operation_id!==this.state.pending.operation_id)throw fault("receipt_mismatch");
    this.storage.save(null);this.update({pending:null,receipt,error:null,requestId});
  }
  async submit(request:ReviewWrite){
    if(this.state.busy||this.state.pending||this.state.error?.code==="review_storage_unavailable")return;
    const pending={candidate_id:request.candidate_id,operation_id:request.operation_id,expected_revision:request.expected_revision};
    try{this.storage.save(pending);}catch{this.update({error:fault("review_storage_unavailable")});return;}
    this.update({pending,busy:true,receipt:null,error:null,requestId:"",candidateId:request.candidate_id});
    try {const result=await this.client.write(request);this.complete(result.data,result.request_id);}
    catch(e){
      const error=normalizeFault(e);this.update({error});
      if([400,401,403,404,409,422,428].includes(error.status)){
        try{this.storage.save(null);this.update({pending:null});}catch{this.update({error:fault("review_storage_unavailable")});}
      }else{await this.lookup();}
    }finally{this.update({busy:false});}
  }
  private async lookup(){
    const pending=this.state.pending;if(!pending)return;
    try{
      const result=await this.client.read<ReviewOperation>({operation:"review_operation",id:pending.candidate_id,operation_id:pending.operation_id});
      if(result.data.state==="persisted"&&result.data.receipt){
        if(result.data.operation_id!==pending.operation_id)throw fault("receipt_mismatch");
        this.complete(result.data.receipt,result.request_id);
      }
      else this.update({error:fault("review_result_unknown"),requestId:result.request_id});
    }catch(e){this.update({error:normalizeFault(e)});}
  }
  async reconcile(){if(this.state.busy||!this.state.pending)return;this.update({busy:true});try{await this.lookup();}finally{this.update({busy:false});}}
}

// Survives Drawer/Tab unmounts. One in-flight delivery per authenticated identity.
const flows=new Map<string,ReviewFlow>();
export function sharedReviewFlow(identity:string,client:Client,storage:Persistence){
  let flow=flows.get(identity);
  if(!flow){flow=new ReviewFlow(client,storage);flows.set(identity,flow);}
  return flow;
}

export function reviewStorage(employee:string):Persistence {
  const key=`d14a:pending:${employee}`;
  return {read:()=>{
    const raw=localStorage.getItem(key);if(!raw)return null;
    const item=JSON.parse(raw) as PendingReview;
    if(!item||typeof item.candidate_id!=="string"||typeof item.operation_id!=="string"||typeof item.expected_revision!=="string")throw new Error("invalid_pending");
    return item;
  },save:value=>{if(value)localStorage.setItem(key,JSON.stringify(value));else localStorage.removeItem(key);}};
}
