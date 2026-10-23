import type {Configuration,ConfigKind} from './config-flow.ts';
export interface Schema {type?:string;title?:string;$ref?:string;$defs?:Record<string,Schema>;anyOf?:Schema[];enum?:string[];default?:unknown;properties?:Record<string,Schema>;required?:string[];items?:Schema;minimum?:number;maximum?:number;minLength?:number;maxLength?:number;pattern?:string;format?:string}
export function resolveSchema(schema:Schema,root:Schema):Schema {
 if(schema.$ref)return root.$defs?.[schema.$ref.split('/').pop()||'']||{};
 if(schema.anyOf)return schema.anyOf.find(s=>s.type!=='null')||{};return schema;
}
export function defaultValue(root:Schema):Record<string,unknown>{
 const make=(s:Schema):unknown=>{
  if('default' in s)return structuredClone(s.default);const v=resolveSchema(s,root);
  if(v.enum)return v.enum[0];if(v.type==='object')return Object.fromEntries(Object.entries(v.properties||{}).map(([key,schema])=>[key,make(schema)]));
  return v.type==='boolean'?true:v.type==='array'?[]:v.type==='integer'||v.type==='number'?'':'';
 };
 return Object.fromEntries(Object.entries(root.properties||{}).map(([key,schema])=>[key,make(schema)]));
}
export function changeCountry(value:Record<string,unknown>,country:string){return {...value,country_code:country,...('parent_id' in value?{parent_id:null}:{}),...('bbox' in value?{bbox:null}:{}),...('region' in value?{region:''}:{})};}
export function regionOptions(rows:Configuration[],country:string){
 const eligible=rows.filter(r=>r.value.country_code===country);const byId=new Map(eligible.map(r=>[r.id,r]));
 const label=(r:Configuration,seen=new Set<string>()):string=>{if(seen.has(r.id))return '[层级异常]';seen.add(r.id);const p=byId.get(String(r.value.parent_id));return (p?label(p,seen)+' › ':'')+String(r.value.name);};
 return eligible.map(r=>({...r,label:label(r)})).sort((a,b)=>a.label.localeCompare(b.label));
}
export const immutableFields:Record<ConfigKind,string[]>={country:['code'],region:['country_code','key','parent_id'],industry:['key'],keyword:['country_code','industry','language'],search_rule:['country_code','region','industry'],provider:['provider','country_code','region','industry'],execution_policy:['country_code','region','industry']};
export function prepareValue(value:Record<string,unknown>){const result=structuredClone(value);if(typeof result.bbox==='string')result.bbox=result.bbox.trim()?JSON.parse(result.bbox):null;for(const field of ['terms','exclusions'])if(Array.isArray(result[field]))result[field]=(result[field] as string[]).filter(s=>s.trim().length);return result;}
