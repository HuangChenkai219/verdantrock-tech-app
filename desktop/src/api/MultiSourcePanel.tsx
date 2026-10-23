import {useState} from 'react';
import {Link} from 'react-router-dom';
import {Table} from '../components/ui/Table';
import {ErrorNotice,useConnection} from './connection';
import {useControlRead} from './control-client';

type SourceAdmission={provider:string;status:string;allowed_fields:string[];worker_executable:boolean;retained_count:number|null;reasons:string[]};
interface Admission {country_code:string;business_admission:boolean;providers:SourceAdmission[];readiness:{routes:{provider:string;rank:number;route:string;reason:string;max_requests:number;max_bytes:number;max_cost_microusd:number;can_execute:boolean}[];scope_requirement:string}}
export function MultiSourceReadiness(){
 const c=useConnection();const [selected,setSelected]=useState('');const country=c.session?.countries.includes(selected)?selected:c.session?.countries[0];
 const data=useControlRead<Admission>(country?{operation:'retained_sources',country_code:country}:null);
 return <section className="card" data-multisource-readiness><h3>真实多来源适配与准入准备</h3><div className="toolbar"><select className="select" aria-label="真实来源准备国家" value={country||''} onChange={e=>setSelected(e.target.value)}>{c.session?.countries.map(code=><option key={code}>{code}</option>)}</select><button className="btn" disabled={!country||data.loading} onClick={data.refresh}>刷新真实来源准备</button></div><ErrorNotice error={data.error}/>
 <p>历史资料技术适配与业务准入分别记录。未获字段显示许可时不返回名称、地点、数量或匹配信号；不自动联网。</p>
 <Table columns={[{key:'provider',title:'来源'},{key:'status',title:'当前准入'},{key:'allowed_fields',title:'可用字段',render:r=>r.allowed_fields.join('、')||'未授权'},{key:'reasons',title:'阻断原因',render:r=>r.reasons.join('；')}]} data={data.data?.providers||[]} rowKey={r=>r.provider}/>
 <h3>最小真实联调批准提案</h3><p>{data.data?.readiness.scope_requirement||'尚未取得准备方案'}</p><Table columns={[{key:'rank',title:'建议顺序'},{key:'provider',title:'来源'},{key:'route',title:'技术路线'},{key:'max_requests',title:'提案请求上限'},{key:'reason',title:'依据与前提'}]} data={data.data?.readiness.routes||[]} rowKey={r=>r.provider}/><p>均不可执行。费用是现有代码口径，尚未核实实时价格/项目额度；完整预算、字段和停止条件如下。</p><details><summary>查看许可与预算准备详情</summary><pre style={{whiteSpace:'pre-wrap',overflowWrap:'anywhere'}}>{JSON.stringify(data.data?.readiness,null,2)}</pre></details><button className="btn" disabled title="需负责人独立批准、有效来源许可、服务端发布及预算门禁">真实采集 · 尚未授权</button>
 {country==='SG'&&<OsmTrialPanel/>}</section>;
}

interface Trial {status:string;endpoint:string;method:string;maximum_requests:number;maximum_response_bytes:number;maximum_records:number;query_sha256:string;scope:{bbox:number[];boundary_version:string;boundary_sha256:string};ingested_count:number|null;duplicate_count:number|null;pending_review_count:number|null}
function OsmTrialPanel(){
 const data=useControlRead<Trial>({operation:'osm_trial'});
 return <section className="drawer-section" data-osm-trial><h3>新加坡 OSM 真实试运行</h3><button className="btn btn--sm" onClick={data.refresh} disabled={data.loading}>刷新试运行准备</button><ErrorNotice error={data.error}/>{data.data&&<><p>等待负责人单独批准 · {data.data.status}</p><p>已校验缓存国家边界中的小范围：{data.data.scope.bbox.join(', ')}。边界版本 {data.data.scope.boundary_version}；地点标签不代表工厂或法人资格。</p><p>{data.data.method} {data.data.endpoint} · 最多 {data.data.maximum_requests} 次请求、{data.data.maximum_response_bytes} 字节、{data.data.maximum_records} 条代表样本。当前未执行新采集。</p><p>真实入库：{data.data.ingested_count===null?'尚未验证':data.data.ingested_count}；重复：{data.data.duplicate_count===null?'未知':data.data.duplicate_count}；待复核：{data.data.pending_review_count===null?'未知':data.data.pending_review_count}。</p><p>ACRA 登记与 OSM 地点独立保存；尚未确认关联。Sales、CRM 导入和正式写入继续关闭。</p><details><summary>查看有界请求、许可与停止条件</summary><pre style={{whiteSpace:'pre-wrap',overflowWrap:'anywhere'}}>{JSON.stringify(data.data,null,2)}</pre></details><button className="btn" disabled title="D10.5 要求独立明确批准；当前没有有效真实请求授权">真实 OSM 请求 · 等待批准</button></>}</section>;
}

interface Assessment {status:string;partial:boolean;suggestions:{place_id:string;place_provider:string;status:string;reasons:string[];identity_confirmed:boolean;synthetic:boolean;source_origin:string}[];persisted_relationships:{relationship_id:string;place_id:string;status:string}[];providers:Record<string,{status:string;reason:string|null}>}
const assessmentLabels:Record<string,string>={not_confirmed:'尚未确认关联',reviewed_relationships_present:'已有当前许可支持的人工确认记录',isolated_reviewed_relationships_present:'仅有隔离合成/混合来源审核记录',requires_recheck:'既有关系需要重新核验许可或版本'};
export function CrossSourcePanel({leadId}:{leadId:string}){
 const data=useControlRead<Assessment>({operation:'cross_source',id:leadId});
 return <section className="drawer-section" data-cross-source-assessment><h3>多来源交叉核验</h3><ErrorNotice error={data.error}/><button className="btn btn--sm" disabled={data.loading} onClick={data.refresh}>刷新交叉核验</button>{data.data&&<><p>{assessmentLabels[data.data.status]||'状态未知'}；下列建议不代表同一法人、工厂或客户。当前仅评估有字段显示和关联许可的有界记录{data.data.partial?'，结果不完整':''}。</p>{Object.entries(data.data.providers).map(([provider,row])=><p key={provider}>{provider}：{row.status} · {row.reason||'可用许可投影'}</p>)}<Table columns={[{key:'place_provider',title:'来源'},{key:'status',title:'核验状态'},{key:'origin',title:'资料范围',render:r=>r.synthetic?'隔离合成/混合建议 · 不是真实交叉核验':'真实保留资料建议 · 待独立核验'},{key:'reasons',title:'证据与冲突',render:r=>r.reasons.join('；')},{key:'open',title:'地点',render:r=><Link className="link" to={'/leads/database?lead='+encodeURIComponent(r.place_id)}>查看许可地点与证据</Link>}]} data={data.data.suggestions} rowKey={r=>r.place_id} emptyTitle="暂无具备使用权的匹配建议"/><p>已有受控关系（是否已确认以原审核状态为准）：</p><Table columns={[{key:'relationship_id',title:'关系ID'},{key:'status',title:'后台状态'}]} data={data.data.persisted_relationships} rowKey={r=>r.relationship_id}/><p>建立关系请使用下方既有申请/复核入口；无既有许可引用或独立证据时保持拒绝。</p></>}</section>;
}
