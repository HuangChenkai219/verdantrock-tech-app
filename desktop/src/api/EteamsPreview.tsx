import {useState} from 'react';
import {ErrorNotice} from './connection';
import {useControlRead} from './control-client';
export function EteamsPreview({id}:{id:string}){const [open,setOpen]=useState(false);const data=useControlRead<Record<string,unknown>>(open?{operation:'eteams_preview',id}:null);return <section data-eteams-preview><button className="btn" onClick={()=>{setOpen(true);data.refresh();}}>E-teams 字段映射与准入预览</button>{open&&<><ErrorNotice error={data.error}/><p>仅检查固定草案映射和当前许可；目标连接、正式schema及用途许可未批准，不能发送。没有投递申请或成功回执。</p><pre style={{whiteSpace:'pre-wrap',overflowWrap:'anywhere'}}>{JSON.stringify(data.data,null,2)}</pre></>}</section>;}
