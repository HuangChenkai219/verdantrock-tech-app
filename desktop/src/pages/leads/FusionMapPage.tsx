import {useState, useMemo} from 'react';
import {Link} from 'react-router-dom';
import {ConnectionBar, ErrorNotice, useConnection, useRead} from '../../api/connection';
import type {BcaDirectoryHistory, FusionFilters, FusionPage, FusionRow, FusionScore, FusionStatus} from '../../api/contracts';
import {fusionStatusLabels, locationCoordinates, precisionLabels} from '../../api/fusion-view';
import {PlaceMap, type DisplayPlace} from '../../api/PlaceMap';
import {singaporeBounds, type MapBounds} from '../../api/place-map';
import {Drawer} from '../../components/ui/Drawer';
import {Tag} from '../../components/ui/Tag';
import {FormalAdmissionPanel} from '../../api/FormalLeadPanel';
import {WebsiteEnrichmentPanel} from '../../api/WebsiteEnrichmentPanel';
import {FusionPlaceRelationshipPanel, FusionRelationshipPanel} from '../../api/FusionRelationshipPanel';
import './fusion-map.css';

type FilterForm = {mode:FusionFilters['mode']; text:string; region:string; industry:string;
  status:FusionStatus|''; minValue:string; precision:string};

const defaults: FilterForm = {mode:'registry_first', text:'', region:'', industry:'', status:'', minValue:'', precision:''};
const pageSize = 30;
const scoreLabels: Record<string, string> = {
  industry: '行业相关性', industry_relevance: '行业相关性', product: '产品匹配度', product_fit: '产品匹配度',
  products: '产品匹配度', information: '可用商业信息', recency: '信息时效',
  registration: '官方登记身份', consistency: '多来源一致性', current: '证据时效',
  operations: '经营活动', operation_evidence: '经营活动', commercial_fields: '商业信息',
  completeness: '资料完整度', location: '经营场所', freshness: '信息时效',
  official_identity: '官方身份', multi_source: '多来源一致性', website: '官网核实', provenance: '字段证据',
};
const scoreStateLabels: Record<string, string> = {
  verified: '已核实', source_claim: '来源声明', unknown: '尚无信息', restricted: '受许可限制',
  conflict: '资料冲突', not_relevant: '不符合',
};
const providerLabels: Record<string,string> = {
  available:'有当前可用证据', no_current_observations:'当前无可用登记观察',
  no_current_authorized_places:'当前无获准显示的地点', no_current_verified_site:'当前无可核验的获准官网',
  unavailable:'来源存储暂不可读取',
};

function ScoreCard({label, value}: {label:string; value:FusionScore}) {
  return <section className="card fusion-score">
    <h3>{label}</h3><p><strong>{value.score}</strong> / {value.maximum}</p>
    <ul>{value.dimensions.map(dimension => <li key={dimension.key}>
      <span>{scoreLabels[dimension.key] || dimension.key}</span>
      <span>{dimension.points === null ? '—' : `${dimension.points}/${dimension.maximum}`} · {scoreStateLabels[dimension.state] || dimension.state}</span>
    </li>)}</ul>
    <small>规则版本 {value.ruleset}</small>
  </section>;
}

type ScoreHistoryPage = {items:{recorded_at:string;scores:{value:FusionScore;confidence:FusionScore}}[];partial:boolean};

function ScoreHistory({id}: {id:string}) {
  const history=useRead<ScoreHistoryPage>({operation:'fusion_score_history',id},10000);
  return <>
    <ErrorNotice error={history.error?.status===404?null:history.error}/>
    {history.loading&&<p role="status">正在读取评分记录…</p>}
    {(history.error?.status===404||history.data?.items.length===0)&&<p>当前没有可显示的历史评分。</p>}
    {history.data?.items.length ? <ul>{history.data.items.map((entry,index)=><li key={`${entry.recorded_at}:${index}`}>
      <time dateTime={entry.recorded_at}>{new Date(entry.recorded_at).toLocaleString('zh-CN')}</time>
      {' · '}商业价值 {entry.scores.value.score} · 数据可信度 {entry.scores.confidence.score} · {entry.scores.value.ruleset}
    </li>)}</ul>:null}
    {history.data?.partial&&<p>当前显示最近 20 份评分记录。</p>}
  </>;
}

function BcaHistory({history}: {history: BcaDirectoryHistory}) {
  return <section>
    <h3>新加坡建设局（BCA）历史登记观察</h3>
    <p>用于企业身份复核。现行资质、当前经营活动及实际生产能力仍待独立核实。</p>
    <p>目录标示截至 <time dateTime={history.catalogue_through}>{history.catalogue_through}</time>，未固定发布版本。</p>
    {history.observations.map(observation => <details key={observation.id}>
      <summary>读取于 <time dateTime={observation.accessed_at}>{observation.accessed_at.slice(0,10)} UTC</time> · {observation.entries.length} 条登记</summary>
      {observation.entries.length > 0 && <dl className="kv">
        {observation.entries.map(entry => <div key={`${entry.workhead}:${entry.grade}:${entry.expiry_date}`} style={{display:'contents'}}>
          <dt>工作类别 {entry.workhead}</dt><dd>等级 {entry.grade} · 目录记载到期日 <time dateTime={entry.expiry_date}>{entry.expiry_date}</time></dd>
        </div>)}
      </dl>}
      {!observation.descriptor_projection_verified && <p>响应的列描述符未通过独立验证。</p>}
      {observation.possibly_truncated && <p>此查询可能只覆盖部分登记。</p>}
    </details>)}
    {history.partial && <p>当前显示最近 20 次查询范围内的获准观察。</p>}
    <details><summary>目录出处和许可</summary>
      <p>Listing of Registered Contractors · {history.source_url}</p>
      <p>Singapore Open Data Licence · {history.licence_url}</p>
    </details>
  </section>;
}

function FusionDetail({id, onClose,onChanged}: {id: string; onClose: () => void;onChanged:()=>void}) {
  const detail = useRead<FusionRow>({operation:'lead_fusion_detail', id}, 10000);
  const row = detail.data;
  const [commit,setCommit]=useState(0);
  const [showScoreHistory,setShowScoreHistory]=useState(false);
  return <Drawer open title={row?.name || '企业详情'} onClose={onClose} width={620}>
    <ErrorNotice error={detail.error}/>
    {detail.loading && <p role="status">正在读取企业证据…</p>}
    {row && <div className="fusion-detail">
      <div className="toolbar">
        <Tag tone={row.status === 'conflict' ? 'danger' : 'neutral'}>{fusionStatusLabels[row.status]}</Tag>
        {row.synthetic && <Tag tone="warning">隔离测试记录</Tag>}
        <button className="btn btn--sm" onClick={detail.refresh}>刷新权限与证据</button>
      </div>
      <dl className="kv">
        <dt>国家和地区</dt><dd>{row.country_code} · {row.region || '地区未知'}</dd>
        <dt>登记或已核实行业</dt><dd>{row.industries.join('、') || '待补充'}</dd>
        <dt>潜在适用产品</dt><dd>{row.products.join('、') || '待评估'}</dd>
        <dt>企业官网</dt><dd>{row.website || '未取得获准官网'}</dd>
      </dl>
      <div className="fusion-detail__scores">
        <ScoreCard label="商业价值" value={row.value}/>
        <ScoreCard label="数据可信度" value={row.confidence}/>
      </div>
      {row.enterprise_id&&!row.synthetic&&<details onToggle={event=>setShowScoreHistory(event.currentTarget.open)}>
        <summary>历史评分</summary>
        {showScoreHistory&&<ScoreHistory id={row.enterprise_id}/>}
      </details>}
      <section><h3>经营场所</h3>
        {row.locations.length ? <ul className="fusion-detail__locations">{row.locations.map(location => <li key={location.id}>
          <strong>{location.name}</strong>
          <p>{precisionLabels[location.precision] || location.precision}{location.region && ` · ${location.region}`}</p>
          {locationCoordinates(location) && <p>经度 {location.longitude} · 纬度 {location.latitude}</p>}
          <p>{location.attribution || location.provider}</p>
        </li>)}</ul> : <p>尚未取得获准经营场所。</p>}
      </section>
      <section><h3>来源观察</h3>
        {row.source_observations.length ? <ul className="fusion-detail__locations">{row.source_observations.map(observation => <li key={observation.provider + ':' + observation.id}>
          <strong>{observation.attribution || observation.provider}</strong>
          {observation.coincident_unreviewed && <p>同址来源 · 经营关系待核实</p>}
          {observation.version && <p>观察版本 {observation.version}</p>}
        </li>)}</ul> : <p>未返回可显示来源观察。</p>}
      </section>
      {row.bca_history && <BcaHistory history={row.bca_history}/>}
      {row.candidate_id && !row.synthetic && <FusionRelationshipPanel key={row.candidate_id} candidateId={row.candidate_id}
        choices={[...(row.matches||[]).filter(place=>place.place_provider==='osm').map(place=>({
          id:place.place_id,label:place.place_name||'经营场所建议',
        })),...row.locations.filter(place=>place.provider==='osm').map(place=>({id:place.id,label:place.name}))]}
        onChanged={()=>{detail.refresh();onChanged();setCommit(value=>value+1);}}/>}
      {!row.enterprise_id&&!row.synthetic&&row.registry_suggestions&&<FusionPlaceRelationshipPanel placeId={row.id}
        suggestions={row.registry_suggestions} onChanged={()=>{detail.refresh();onChanged();}}/>}
      {row.enterprise_id && !row.synthetic && <WebsiteEnrichmentPanel key={row.enterprise_id} enterpriseId={row.enterprise_id}
        onChanged={()=>{detail.refresh();onChanged();}}/>}
      {row.enterprise_id && <FormalAdmissionPanel key={row.enterprise_id+':'+commit} enterpriseId={row.enterprise_id}/>}
      {row.lead_id && <Link className="btn" to={`/leads/database?lead=${encodeURIComponent(row.lead_id)}`}>查看线索及复核</Link>}
    </div>}
  </Drawer>;
}

function MapSession() {
  const connection = useConnection();
  const [filters, setFilters] = useState(defaults);
  const [applied, setApplied] = useState(defaults);
  const [bounds, setBounds] = useState<MapBounds | null>(null);
  const [offset, setOffset] = useState(0);
  const [selected, setSelected] = useState<string|null>(null);
  const allowed = !!connection.session?.countries.includes('SG') && !connection.error;
  const request: FusionFilters = {
    country_code:'SG', mode:applied.mode, text:applied.text.trim() || undefined,
    region:applied.region.trim() || undefined, industry:applied.industry.trim() || undefined,
    status:applied.status || undefined, min_value:applied.minValue === '' ? undefined : Number(applied.minValue),
    location_precision:applied.precision || undefined, bbox:bounds?.map(value => value.toFixed(6)).join(','),
    limit:pageSize, offset,
  };
  const page = useRead<FusionPage>(allowed ? {operation:'lead_fusion', ...request} : null, 15000);
  const locations = useMemo(() => (page.data?.items || []).flatMap(row => row.locations.flatMap((location): DisplayPlace[] => {
    const coordinates = locationCoordinates(location);
    return coordinates ? [{id:row.id + ':' + location.id, ownerId:row.id, name:location.name,
      coordinates, attribution:location.attribution || location.provider,
      precision:precisionLabels[location.precision] || location.precision}] : [];
  })), [page.data]);

  return <div className="page" data-live-page="lead-fusion">
    <header className="page__header">
      <div><h1 className="page__title">企业地图</h1><p className="page__subtitle">对照登记与经营场所，查看来源证据和企业评分</p></div>
      <Link className="btn" to="/leads/database?scope=formal">正式线索</Link>
    </header>
    <ConnectionBar/>
    <ErrorNotice error={page.error}/>
    {!connection.checking && !allowed && <p role="status">当前会话不可读取新加坡企业资料。</p>}
    <form className="fusion-filters" aria-label="企业地图筛选" onSubmit={event => {
      event.preventDefault();
      setApplied(filters);
      setOffset(0);
      setSelected(null);
      page.refresh();
    }}>
      <label>国家<select className="select" value="SG" onChange={() => undefined}><option value="SG">新加坡</option></select></label>
      <label>查看顺序<select className="select" value={filters.mode} onChange={event => setFilters({...filters, mode:event.target.value as FilterForm['mode']})}><option value="registry_first">登记优先</option><option value="map_first">地图优先</option></select></label>
      <label>企业名称<input className="input" maxLength={100} value={filters.text} onChange={event => setFilters({...filters, text:event.target.value})}/></label>
      <label>地区<input className="input" maxLength={70} value={filters.region} onChange={event => setFilters({...filters, region:event.target.value})}/></label>
      <label>行业<input className="input" maxLength={80} value={filters.industry} onChange={event => setFilters({...filters, industry:event.target.value})}/></label>
      <label>匹配状态<select className="select" value={filters.status} onChange={event => setFilters({...filters, status:event.target.value as FilterForm['status']})}><option value="">全部</option>{Object.entries(fusionStatusLabels).map(([key, label]) => <option key={key} value={key}>{label}</option>)}</select></label>
      <label>最低商业价值<input className="input" type="number" min={0} max={100} step={1} value={filters.minValue} onChange={event => setFilters({...filters, minValue:event.target.value})}/></label>
      <label>位置可信度<select className="select" value={filters.precision} onChange={event => setFilters({...filters, precision:event.target.value})}><option value="">全部</option>{Object.entries(precisionLabels).map(([key, label]) => <option key={key} value={key}>{label}</option>)}</select></label>
      <button className="btn btn--primary" type="submit" disabled={!allowed}>筛选企业</button>
    </form>
    {bounds && <div className="toolbar">
      <span>已按所选视野筛选，未定位企业保留在全区域列表。</span>
      <button className="btn btn--sm" onClick={() => {setBounds(null); setOffset(0);}}>查看全区域</button>
    </div>}
    <div className="fusion-workspace">
      <PlaceMap locations={allowed ? locations : []} initialBounds={singaporeBounds} basemap="SG" onOpen={setSelected}
        onSearchArea={allowed ? newBounds => {setBounds(newBounds); setOffset(0); setSelected(null);} : undefined}/>
      <section className="card fusion-results" aria-label="企业列表">
        <div className="fusion-results__heading"><h3>企业列表</h3><span>{page.data?.total == null ? '总量未知' : `共 ${page.data.total} 家`}</span></div>
        {page.data?.partial && <p className="fusion-results__note">结果可能不全，来源状态可在下方查看。</p>}
        {page.loading && allowed && <p role="status">正在读取企业资料…</p>}
        {page.data?.items.length === 0 && <p>当前筛选暂无可显示企业。</p>}
        <ul>{allowed && page.data?.items.map(row => <li key={row.id}>
          <button className="fusion-result" onClick={() => setSelected(row.id)}>
            <strong>{row.name}</strong>
            <span>{fusionStatusLabels[row.status]}{row.synthetic && ' · 隔离测试记录'} · {row.locations.length ? `${row.locations.length} 个场所` : '尚未定位'}</span>
            <span>商业价值 {row.value.score} · 数据可信度 {row.confidence.score}</span>
          </button>
        </li>)}</ul>
        <div className="toolbar">
          <button className="btn btn--sm" disabled={!offset || page.loading} onClick={() => setOffset(Math.max(0, offset - pageSize))}>上一页</button>
          <button className="btn btn--sm" disabled={page.data?.next_offset == null || page.loading} onClick={() => setOffset(page.data!.next_offset!)}>下一页</button>
        </div>
        {page.data && <details><summary>查看来源状态</summary><dl className="kv">
          <dt>企业登记</dt><dd>{providerLabels[page.data.providers.registry]||'待核验'}</dd>
          <dt>地图</dt><dd>{providerLabels[page.data.providers.map]||'待核验'}</dd>
          <dt>官网</dt><dd>{providerLabels[page.data.providers.website]||'待核验'}</dd>
        </dl></details>}
      </section>
    </div>
    {allowed && selected && <FusionDetail key={selected} id={selected} onClose={() => setSelected(null)} onChanged={page.refresh}/>}
  </div>;
}

export default function FusionMapPage() {
  const {session, generation, error} = useConnection();
  return <MapSession key={JSON.stringify([session?.employee_id, session?.countries, generation, error?.code])}/>;
}
