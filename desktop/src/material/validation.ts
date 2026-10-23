import {fault} from '../api/client.ts';
import type {Envelope} from '../api/contracts.ts';
import {isMaterialRecord,type MaterialRead,type MaterialWrite} from './flow.ts';
const object=(v:unknown):v is Record<string,unknown>=>!!v&&typeof v==='object'&&!Array.isArray(v);
export function validateMaterialResponse(request:MaterialRead|MaterialWrite,response:unknown){
 const r=response as Envelope<unknown>;
 if(!r||r.api_version!=='lead-http.v1'||typeof r.request_id!=='string'||!('data'in r))throw fault('invalid_api_response');
 if(['list','history','employees'].includes(request.operation)){
  const p=r.data;
  if(!object(p)||!Array.isArray(p.items)||typeof p.partial!=='boolean'||p.total!==null&&(!Number.isInteger(p.total)||Number(p.total)<0)||p.next_offset!==null&&(!Number.isInteger(p.next_offset)||Number(p.next_offset)<0||'offset'in request&&Number(p.next_offset)<=(request.offset||0)))throw fault('invalid_api_response');
  if(request.operation==='list'&&!p.items.every(v=>isMaterialRecord(v)&&v.kind===request.kind))throw fault('invalid_api_response');
  if(request.operation==='history'&&!p.items.every(v=>isMaterialRecord(v)&&v.id===request.id&&v.kind===request.kind&&object(v)&&typeof v.actor==='string'&&typeof v.action==='string'&&typeof v.at==='string'))throw fault('invalid_api_response');
  if(request.operation==='employees'&&!p.items.every(v=>object(v)&&typeof v.id==='string'&&typeof v.display_name==='string'&&typeof v.role==='string'))throw fault('invalid_api_response');
 }
 if(request.operation==='detail'&&(!isMaterialRecord(r.data)||r.data.id!==request.id||r.data.kind!==request.kind))throw fault('invalid_api_response');
 if(request.operation==='schema'&&(!object(r.data)||!object(r.data.models)||!['ProductWrite','ProjectWrite','TemplateWrite','FormulaWrite','TrialWrite','FolderWrite','PlanWrite','ResultWrite','FileMetadataWrite'].every(key=>object((r.data as {models:Record<string,unknown>}).models[key]))))throw fault('invalid_api_response');
 if(request.operation==='stats'){
  const d=r.data;
  if(!object(d)||!object(d.counts)||!Object.values(d.counts).every(v=>Number.isInteger(v)&&Number(v)>=0)||!['active_projects','open_plans','file_bytes'].every(k=>Number.isInteger(d[k])&&Number(d[k])>=0))throw fault('invalid_api_response');
 }
 if(request.operation==='preview_file'){
  const d=r.data;
  if(!object(d)||typeof d.mime_type!=='string'||typeof d.file_name!=='string'||typeof d.sha256!=='string'||!Number.isInteger(d.bytes)||!['image','metadata_only'].includes(String(d.preview_state))||d.preview_state==='image'&&(typeof d.data_url!=='string'||!/^data:image\/(png|jpeg);base64,[A-Za-z0-9+/=]+$/.test(d.data_url)))throw fault('invalid_api_response');
 }
 return r;
}
