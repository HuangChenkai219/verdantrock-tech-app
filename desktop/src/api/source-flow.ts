import type {ApiPage} from './contracts';
export type Provider='sg_acra'|'osm'|'overture'|'google_places';
export interface ProviderInfo {provider:Provider;capabilities:string[];mode:string;terms_review:string;blocked_reasons:string[];enabled_in_routing:boolean;quota:null;metadata:{name:string;implemented_capabilities:string[];configured_countries:string[];configured_regions:string[];configured_scope_applicable:boolean;configuration_version:string;storage_policy:string;source_version:string|null;license_status:string;license_expires_at:string|null;limits:Record<string,unknown>;health:string;runtime_scope_available:boolean}}
export interface ProviderDirectory {items:ProviderInfo[];budget:Record<string,unknown>|null;budget_blocked_reason:string|null}
export interface SourceRow {run_id:string|null;provider:Provider;country_code:string;status:string;started_at?:string|null;ended_at?:string|null;source_version?:string|null;counts?:Record<string,number|null>;error_code?:string|null;usage_id?:string|number|null;created_at?:string|null;operation?:string;sku?:string;cost_microusd?:number|null;estimated_usd?:string|number|null;cost_basis?:string}
export interface SourcePage extends ApiPage<SourceRow> {country_code:string;provider:Provider;authority:string;blocked_reason:string|null;real_network_enabled:false}
// Bind every ledger response to the requested scope. A previous country's data
// or a malformed successful envelope must never become a successful diagnosis.
export function sourcePage(value:unknown,country:string,provider:Provider):SourcePage {
 const p=value as SourcePage;
 if(!p||p.country_code!==country||p.provider!==provider||p.real_network_enabled!==false||p.total!==null||p.partial!==true||!Array.isArray(p.items)||!Number.isInteger(p.limit)||!Number.isInteger(p.offset)||(p.next_offset!==null&&!Number.isInteger(p.next_offset))||p.items.some(r=>r.country_code!==country||r.provider!==provider))throw {code:'invalid_source_response',status:0,fields:[],request_id:''};
 return p;
}
export const observed=(value:unknown):string=>value==null?'未知 / 未返回':typeof value==='object'?JSON.stringify(value):String(value);
