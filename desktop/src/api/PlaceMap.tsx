import {useState} from 'react';
import type {LeadDto} from './contracts';
import {point} from './place-map';
export function PlaceMap({rows}:{rows:LeadDto[]}){
 const [selected,setSelected]=useState<string|null>(null);const points=rows.flatMap(row=>{const xy=point(row);return xy?[{row,xy}]:[];});
 const chosen=points.find(p=>p.row.id===selected);const xs=points.map(p=>p.xy[0]),ys=points.map(p=>p.xy[1]);
 const west=Math.min(...xs),east=Math.max(...xs),south=Math.min(...ys),north=Math.max(...ys);
 return <section className="card" data-place-map><h3>许可坐标示意图</h3><p>仅显示本批后端允许的坐标，无外部底图或网络请求；地点不等于工厂、法人或销售资格。</p>{points.length?<><svg viewBox="0 0 600 270" role="img" aria-label="本批许可地点坐标图" style={{width:'100%',background:'var(--color-bg-page)',border:'1px solid var(--color-border)',borderRadius:8}}><path d="M25 15V245H580" fill="none" stroke="currentColor" opacity=".3"/>{points.map(({row,xy})=><g key={row.id} role="button" tabIndex={0} aria-label={'选择地点 '+(row.fields.company_name||row.id)} onClick={()=>setSelected(row.id)} onKeyDown={e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();setSelected(row.id);}}}><title>{row.fields.company_name||row.id} · {row.provider} · {xy.join(', ')}</title><circle cx={40+(xy[0]-west)/(east-west||1)*520} cy={230-(xy[1]-south)/(north-south||1)*200} r={selected===row.id?8:6} fill="var(--color-primary)" stroke="currentColor"/></g>)}</svg><p>{chosen?`${chosen.row.fields.company_name||chosen.row.id} · ${chosen.xy.join(', ')} · ${chosen.row.synthetic?'合成隔离数据':'来源记录'} · 坐标精度及地址类型未知`:'选择圆点查看来源位置。相同坐标不会自动合并企业。'}</p><p>{[...new Set(points.map(p=>p.row.attribution))].join('；')}</p></>:<p>本批没有合法可显示坐标，保持空状态，不地理编码推测位置。</p>}</section>;
}
