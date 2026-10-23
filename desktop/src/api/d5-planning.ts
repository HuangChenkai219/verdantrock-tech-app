import {resolveSchema,type Schema} from './config-form.ts';
interface PlanningSession {employee_id:string;role:string;countries:string[]}
export interface ScopedValue<T> {key:string;value:T}
export function planningContextKey(session:PlanningSession|null,generation:number,country=''):string{
 return JSON.stringify([session?.employee_id,session?.role,session?.countries||[],generation,country]);
}
export function scopedValue<T>(snapshot:ScopedValue<T>|null,key:string):T|null{return snapshot?.key===key?snapshot.value:null;}
const PURPOSES=['registry_identity','place_discovery','facility_discovery','contact_evidence'];
export function providerPurposes(provider:{capabilities:string[]}|undefined):string[]{return [...new Set(provider?.capabilities.filter(p=>PURPOSES.includes(p))||[])];}
export interface PlanningRegion {key:string;industries:string[]}
/** Only seeds the existing offline fixture contract; never chooses a live handler. */
export function offlinePlan(country:string,regions:PlanningRegion[],date:string):Record<string,unknown>|null{
 const region=regions.find(r=>r.key&&r.industries.length);
 if(!country||!region)return null;
 return {scope:{country_code:country,region:region.key,industries:[region.industries[0]],purposes:['registry_identity'],providers:['fixture']},provider:'fixture',handler:'offline_fixture',
  schedule:{timezone:'UTC',local_time:'09:00:00',anchor_date:date,every_days:1,missed_policy:'skip',grace_seconds:60},
  limits:{max_requests:0,max_records:20,max_bytes:2097152,max_cost_usd:'0'},timeout_seconds:60,fixture_steps:3,step_delay_seconds:0,acra_selection:null};
}
const CONFIG_TABS=['country','region','industry','keyword','search_rule','provider','execution_policy'];
export function configurationTarget(query:URLSearchParams):{tab:string;provider:string}{
 const value=query.get('tab')||'';const tab=CONFIG_TABS.includes(value)?value:'country';
 return {tab,provider:tab==='provider'?query.get('provider')||'':''};
}
/** Resolve input shape using the existing configuration adapter, including a ref inside anyOf. */
export function controlFieldSchema(original:Schema,root:Schema):{schema:Schema;nullable:boolean}{
 const first=resolveSchema(original,root);const schema=resolveSchema(first,root);
 return {schema,nullable:original.anyOf?.some(s=>s.type==='null')===true||first.anyOf?.some(s=>s.type==='null')===true};
}
