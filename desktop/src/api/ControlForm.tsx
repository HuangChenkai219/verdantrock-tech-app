import {defaultValue,type Schema} from './config-form';
import {controlFieldSchema} from './d5-planning';
type ObjectValue=Record<string,unknown>;
const labels:Record<string,string>={scope:'采集范围',country_code:'国家代码',region:'地区键',industries:'行业键列表',purposes:'用途列表',providers:'数据来源列表',provider:'数据来源',handler:'执行方式',schedule:'执行计划',timezone:'时区',local_time:'本地执行时间',anchor_date:'首次日期',every_days:'间隔天数',missed_policy:'错过执行策略',grace_seconds:'宽限秒数',limits:'单次上限',max_requests:'最大请求数',max_records:'最大记录数',max_bytes:'最大字节数',max_cost_usd:'最大费用 USD',timeout_seconds:'执行超时秒数',fixture_steps:'离线演练步骤数',step_delay_seconds:'演练每步等待秒数',acra_selection:'ACRA 精确筛选（直接计划不支持联网）',valid_from:'有效起始时间 UTC',valid_until:'有效结束时间 UTC',kind:'申请类型',maximum_requests:'总请求上限',maximum_daily_requests:'每日请求上限',maximum_cost_microusd:'总费用上限（微美元）',minimum_interval_seconds:'最小执行间隔秒数',source_version:'来源版本策略',license_reference:'来源许可依据（隔离测试不授予生产许可）',configurations:'配置引用与版本',authorization_request_id:'业务批准申请 ID',selection:'ACRA 精确筛选',shard:'数据集分片',dataset_id:'数据集 ID',side:'SSIC 主次',code:'SSIC 代码'};
/** Schema describes input only. All scope, permission and transition checks stay on the server. */
export function ControlForm({schema,value,onChange,disabled=false,lockedFields=[],choices={}}:{schema:Schema;value:ObjectValue;onChange:(v:ObjectValue)=>void;disabled?:boolean;lockedFields?:string[];choices?:Record<string,{value:string;label:string}[]>}){
 function fields(node:Schema,obj:ObjectValue,path:string[],change:(v:ObjectValue)=>void):React.ReactNode{
  return Object.entries(node.properties||{}).map(([key,original])=>{
   const {schema:field,nullable}=controlFieldSchema(original,schema);const v=obj[key];const label=labels[key]||key;const id=[...path,key].join('.');
   const locked=disabled||lockedFields.some(p=>id===p||id.startsWith(p+'.'));const attrs={'aria-label':id,disabled:locked,required:!!node.required?.includes(key)&&!nullable};
   const update=(next:unknown)=>change({...obj,[key]:next});const unset=nullable?<button type="button" className="btn btn--text btn--sm" disabled={locked||v===null} onClick={()=>update(null)}>未指定</button>:null;
   if(field.type==='object'&&field.properties)return <fieldset key={key} className="drawer-section" disabled={locked}><legend>{label}{unset}</legend>{v==null&&nullable?<button className="btn btn--sm" type="button" onClick={()=>update(defaultValue({...field,$defs:schema.$defs}))}>填写{label}</button>:fields(field,(v||{}) as ObjectValue,[...path,key],n=>update(n))}</fieldset>;
   const complex=field.type==='array'||typeof v==='object'&&v!==null;
   const options=choices[id]||field.enum?.map(v=>({value:v,label:v}))||(field.type==='array'&&field.items?.enum?.map(v=>({value:v,label:v})));
   let input;
   if(field.type==='boolean')input=<input type="checkbox" {...attrs} required={false} checked={v===true} onChange={e=>update(e.target.checked)}/>;
   else if(options)input=<select className="input" {...attrs} multiple={field.type==='array'} value={field.type==='array'?(Array.isArray(v)?v.map(String):[]):String(v??'')} onChange={e=>update(field.type==='array'?Array.from(e.target.selectedOptions,o=>o.value):e.target.value||null)}>{field.type!=='array'&&<option value="">{nullable?'未指定':'请选择'}</option>}{options.map(option=><option key={option.value} value={option.value}>{option.label}</option>)}</select>;
   else if(complex)input=<textarea className="input" {...attrs} rows={3} value={typeof v==='string'?v:JSON.stringify(v??(nullable?null:[]),null,2)} onChange={e=>{let parsed:unknown=e.target.value;try{parsed=JSON.parse(e.target.value);}catch{/* Keep invalid text visible until corrected; the server validates submission. */}update(parsed);}}/>;
   else input=<input className="input" {...attrs} type={['integer','number'].includes(field.type||'')?'number':field.format==='date'?'date':'text'} min={field.minimum} max={field.maximum} minLength={field.minLength} maxLength={field.maxLength} pattern={field.pattern} step={field.type==='integer'?1:'any'} value={String(v??'')} onChange={e=>update(e.target.value===''?(nullable?null:''):['integer','number'].includes(field.type||'')?Number(e.target.value):e.target.value)}/>;
   return <div key={key} className="form-field" style={{display:'block',marginBottom:12}}><label>{label}{input}</label>{unset}</div>;
  });
 }
 return <>{fields(schema,value,[],onChange)}</>;
}
