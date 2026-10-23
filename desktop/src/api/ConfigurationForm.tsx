import {changeCountry,immutableFields,regionOptions,resolveSchema,type Schema} from './config-form';
import type {Configuration,ConfigKind} from './config-flow';
const labels:Record<string,string>={code:'国家代码',name:'名称',enabled:'草稿启用期望值',country_code:'国家',key:'稳定业务键',level:'地区层级',parent_id:'父地区',bbox:'WGS84边界 [西,南,东,北]',priority:'优先级',industry:'行业',language:'语言代码',terms:'关键词（每行一个）',exclusions:'排除词（每行一个）',region:'地区',providers:'来源组合',provider:'Provider',purposes:'用途',schedule:'拟议采集时刻',timezone:'IANA时区',local_time:'本地时刻 HH:MM:SS',anchor_date:'起始日期',every_days:'每隔天数',missed_policy:'错过时刻策略',grace_seconds:'宽限秒数',daily_runs:'每日拟议执行次数',requests_per_run:'每次请求上限',requests_per_day:'每日请求上限',budget_microusd:'预算（microUSD）'};
export interface Directory {country:Configuration[];region:Configuration[];industry:Configuration[]}
interface Props {kind:ConfigKind;schema:Schema;value:Record<string,unknown>;onChange:(v:Record<string,unknown>)=>void;directory:Directory;editing:boolean;disabled:boolean;countries:string[];prefix:string;id?:string}
/** Render the current backend schema; this is input adaptation, not business validation. */
export function ConfigurationForm(p:Props){
 function fields(schema:Schema,value:Record<string,unknown>,change:(v:Record<string,unknown>)=>void,path=''){
  return Object.entries(schema.properties||{}).map(([key,original])=>{
   const s=resolveSchema(original,p.schema),v=value[key],name=path+key,label=labels[key]||key,required=schema.required?.includes(key),locked=p.disabled||(!path&&p.editing&&immutableFields[p.kind].includes(key));
   const update=(next:unknown)=>change(key==='country_code'&&!path?changeCountry(value,String(next)):{...value,[key]:next});
   const attrs={'aria-label':p.prefix+':'+name,'data-config-field':name,disabled:locked,required:!!required};
   let options:{value:string;label:string}[]|null=null;
   if(!path&&key==='code'&&p.kind==='country')options=p.countries.map(c=>({value:c,label:c}));
   if(!path&&key==='country_code')options=p.directory.country.map(r=>({value:String(r.value.code),label:`${r.value.name} (${r.value.code})`}));
   if(!path&&key==='industry')options=p.directory.industry.map(r=>({value:String(r.value.key),label:String(r.value.name)}));
   if(!path&&(key==='parent_id'||key==='region'))options=regionOptions(p.directory.region,String(p.value.country_code)).filter(r=>r.id!==p.id).map(r=>({value:key==='parent_id'?r.id:String(r.value.key),label:r.label}));
   if(!options&&s.enum)options=s.enum.map(v=>({value:v,label:v}));
   let input;
   if(s.type==='object')input=<fieldset style={{border:'1px solid var(--color-border)',borderRadius:8,padding:12}}>{fields(s,(v||{}) as Record<string,unknown>,next=>update(next),name+'.')}</fieldset>;
   else if(options){if(v&&!options.some(o=>o.value===v))options=[{value:String(v),label:`${v}（当前引用，未在已加载目录）`},...options];input=<select className="select" {...attrs} value={String(v??'')} onChange={e=>update(e.target.value||null)}><option value="">{required?'请选择':'未指定'}</option>{options.map(o=><option key={o.value} value={o.value}>{o.label}</option>)}</select>;}
   else if(s.type==='boolean')input=<input type="checkbox" {...attrs} checked={v===true} onChange={e=>update(e.target.checked)}/>;
   else if(s.type==='array'&&s.items?.enum)input=<select className="select" {...attrs} multiple style={{height:92}} value={Array.isArray(v)?v.map(String):[]} onChange={e=>update(Array.from(e.target.selectedOptions,o=>o.value))}>{s.items.enum.map(o=><option key={o} value={o}>{o}</option>)}</select>;
   else if(s.type==='array'&&key!=='bbox')input=<textarea className="input" {...attrs} style={{height:80,padding:8,resize:'vertical'}} value={Array.isArray(v)?v.join('\n'):''} onChange={e=>update(e.target.value.split('\n'))}/>;
   else input=<input className="input" {...attrs} type={s.type==='integer'||s.type==='number'?'number':s.format==='date'?'date':'text'} min={s.minimum} max={s.maximum} minLength={s.minLength} maxLength={s.maxLength} value={key==='bbox'&&Array.isArray(v)?JSON.stringify(v):String(v??'')} onChange={e=>update(s.type==='integer'||s.type==='number'?(e.target.value===''?'':Number(e.target.value)):e.target.value)}/>;
   return <div className="field" key={name}><label className="field__label">{required&&<b>*</b>}{label}</label>{input}</div>;
  });
 }
 return <>{fields(p.schema,p.value,p.onChange)}<p className="toolbar__meta">记录UUID由服务器生成；稳定业务键由你命名且创建后不可改。地区选项仅为已保存草稿，非官方行政区目录。</p></>;
}
