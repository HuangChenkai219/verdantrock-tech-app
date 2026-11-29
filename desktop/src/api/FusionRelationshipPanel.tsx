import {useState} from 'react';
import {api,fault,normalizeFault} from './client';
import {ErrorNotice,useConnection,useRead} from './connection';
import type {ApiFault,Envelope,FusionRow} from './contracts';

type Choice={id:string;label:string};
type Action='confirm'|'reject'|'revoke';
type Relation={
  candidate_id:string;place_id:string;revision:string;status:string;place_name:string;conflicts:string[];
  can_confirm:boolean;can_reject:boolean;can_revoke:boolean;
};
type Receipt={candidate_id:string;place_id:string;operation_id:string;status:string;action_id:string};
const states:Record<string,string>={
  unreviewed:'待审阅', confirmed:'已确认', rejected:'已拒绝', revoked:'已解除', stale:'来源已变化，需重新审阅',
};
const conflicts:Record<string,string>={
  registration_identifier:'登记编号冲突',legal_suffix:'企业实体名称冲突',already_confirmed_operator:'当前地点已有其他已确认经营主体',
};

function RelationReview({candidateId,placeId,onChanged}:{candidateId:string;placeId:string;onChanged:()=>void}) {
  const {session}=useConnection();
  const refs={candidate_id:candidateId,place_id:placeId};
  const review=useRead<Relation>({operation:'fusion_relationship',...refs});
  const storageKey='fusion-relation:'+session?.employee_id+':'+candidateId+':'+placeId;
  const [pending,setPending]=useState<string|null>(()=>localStorage.getItem(storageKey));
  const [receipt,setReceipt]=useState<Receipt|null>(null);
  const [evidence,setEvidence]=useState('');
  const [attested,setAttested]=useState(false);
  const [busy,setBusy]=useState(false);
  const [error,setError]=useState<ApiFault|null>(null);

  const clear=()=>{
    localStorage.removeItem(storageKey);
    setPending(null);
    setEvidence('');
    setAttested(false);
  };
  const finish=(result:unknown,operation:string)=>{
    const envelope=result as Envelope<Receipt>;
    const data=envelope?.data;
    if(envelope?.api_version!=='lead-http.v1'||data?.candidate_id!==candidateId
        ||data?.place_id!==placeId||data?.operation_id!==operation
        ||typeof data?.action_id!=='string'||!['confirmed','rejected','revoked'].includes(data.status)){
      throw fault('review_result_query_required');
    }
    clear();setReceipt(data);review.refresh();onChanged();
  };
  const submit=async (action:Action)=>{
    const bridge=window.__TAURI_INTERNALS__;
    const revision=review.data?.revision;
    const allowed=action==='confirm'?review.data?.can_confirm:action==='reject'?review.data?.can_reject:review.data?.can_revoke;
    if(!bridge||pending||busy||!revision||!allowed||
        (action==='confirm'&&(!attested||!evidence.startsWith('https://'))))return;
    setBusy(true);setError(null);setReceipt(null);
    const id=crypto.randomUUID();
    try{
      localStorage.setItem(storageKey,id);setPending(id);
      finish(await bridge.invoke('api_review',{request:{operation:'fusion_relationship_review',...refs,
        operation_id:id,expected_revision:revision,action,
        ...(action==='confirm'?{evidence_url:evidence.trim(),attested:true}:{})}}),id);
    }catch(problem){
      const failure=normalizeFault(problem);
      if([401,403,404,409,422,428].includes(failure.status)){clear();review.refresh();}
      setError(failure);
    }finally{setBusy(false);}
  };
  const recover=async ()=>{
    if(!pending||busy)return;
    setBusy(true);setError(null);
    try{
      finish(await api.read<Receipt>({operation:'fusion_relationship_operation',...refs,id:pending}),pending);
    }catch(problem){setError(normalizeFault(problem));}
    finally{setBusy(false);}
  };

  return <>
    <ErrorNotice error={error||review.error}/>
    {receipt&&<p role="status">复核已提交 · {states[receipt.status]}</p>}
    {pending&&<button type="button" className="btn" disabled={busy} onClick={()=>void recover()}>查询原地点复核回执</button>}
    {!pending&&review.data&&<>
      <p>{review.data.place_name} · {states[review.data.status]||review.data.status}</p>
      {review.data.conflicts.length>0&&<p role="status">{review.data.conflicts.map(code=>conflicts[code]||code).join('、')}</p>}
      {review.data.can_confirm&&<>
        <label>已核实的独立公开证据网址<input className="input" type="url" maxLength={1000} value={evidence}
          onChange={event=>setEvidence(event.target.value)}/></label>
        <label><input type="checkbox" checked={attested} onChange={event=>setAttested(event.target.checked)}/>
          我已核实该证据支持当前登记企业经营该地点，并允许在本次内部审阅引用。</label>
        <button type="button" className="btn btn--primary" disabled={busy||!attested||!evidence.startsWith('https://')}
          onClick={()=>void submit('confirm')}>确认关联</button>
      </>}
      {review.data.can_reject&&<button type="button" className="btn" disabled={busy} onClick={()=>void submit('reject')}>拒绝关联</button>}
      {review.data.can_revoke&&<button type="button" className="btn" disabled={busy} onClick={()=>void submit('revoke')}>解除关联</button>}
    </>}
  </>;
}

export function FusionRelationshipPanel({candidateId,choices,onChanged}:{
  candidateId:string;choices:Choice[];onChanged:()=>void;
}) {
  const {session}=useConnection();
  const [selected,setSelected]=useState('');
  const distinct=[...new Map(choices.map(place=>[place.id,place])).values()];
  if(session?.role!=='admin'||!distinct.length)return null;
  const place=distinct.find(value=>value.id===selected);
  return <section aria-label="经营场所关联复核">
    <h3>经营场所关联复核</h3>
    <label>地点<select className="select" value={place?.id||''} onChange={event=>setSelected(event.target.value)}>
      <option value="">选择待核验地点</option>
      {distinct.map(value=><option key={value.id} value={value.id}>{value.label}</option>)}
    </select></label>
    {place&&<RelationReview key={place.id} candidateId={candidateId} placeId={place.id} onChanged={onChanged}/>}
  </section>;
}

export function FusionPlaceRelationshipPanel({placeId,suggestions,onChanged}:{placeId:string;
  suggestions:NonNullable<FusionRow['registry_suggestions']>;onChanged:()=>void;
}) {
  const {session}=useConnection();
  const [selected,setSelected]=useState('');
  const owner=session?.role==='admin';
  const candidate=suggestions.find(value=>value.candidate_id===selected&&value.can_review);
  return <section aria-label="场所对应的登记企业">
    <h3>登记企业建议</h3>
    {suggestions.length===0?<p>当前没有符合匹配条件的获准登记记录。</p>:<ul>
      {suggestions.map(value=><li key={value.candidate_id}>
        <span>{value.name} · {value.level==='conflict'?'存在冲突':value.level==='high_confidence_candidate'?'高置信待复核':'待核验'}</span>
        {owner&&value.can_review&&<button type="button" className="btn btn--sm" onClick={()=>setSelected(value.candidate_id)}>复核关联</button>}
      </li>)}
    </ul>}
    {owner&&candidate&&<RelationReview key={candidate.candidate_id} candidateId={candidate.candidate_id} placeId={placeId} onChanged={onChanged}/>}
  </section>;
}
