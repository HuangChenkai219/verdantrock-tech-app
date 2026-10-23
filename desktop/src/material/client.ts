import {useEffect,useState,useSyncExternalStore} from 'react';
import {validateMaterialResponse} from './validation';
import {fault,normalizeFault} from '../api/client';
import {useConnection} from '../api/connection';
import type {ApiFault,Envelope} from '../api/contracts';
import {materialFlow,type MaterialRead,type MaterialWrite} from './flow';
export type {MaterialKind,MaterialRead,MaterialWrite,MaterialRecord} from './flow';
export interface MaterialPage<T>{items:T[];total:number|null;next_offset:number|null;partial:boolean;offset:number;limit:number}
export const materialApi={async execute<T=unknown>(request:MaterialRead|MaterialWrite):Promise<Envelope<T>>{try{if(!window.__TAURI_INTERNALS__)throw fault('native_material_required');return validateMaterialResponse(request,await window.__TAURI_INTERNALS__.invoke('api_material',{request})) as Envelope<T>;}catch(e){const error=normalizeFault(e);if(error.status===401)window.dispatchEvent(new CustomEvent('d13:identity-invalid',{detail:error}));throw error;}}};
export function useMaterialRead<T>(request:MaterialRead|null){const c=useConnection(),key=JSON.stringify(request);const [tick,setTick]=useState(0);const [state,setState]=useState<{data:T|null;error:ApiFault|null;loading:boolean}>({data:null,error:null,loading:!!request});useEffect(()=>{let cancelled=false;setState({data:null,error:null,loading:!!request});if(!request)return;if(c.error){setState({data:null,error:c.error,loading:false});return;}if(!c.session)return;materialApi.execute<T>(request).then(r=>{if(!cancelled)setState({data:r.data,error:null,loading:false});}).catch(e=>{if(!cancelled)setState({data:null,error:normalizeFault(e),loading:false});});return()=>{cancelled=true;};
// Request and actor transitions discard earlier responses.
// eslint-disable-next-line react-hooks/exhaustive-deps
},[key,c.session?.employee_id,c.session?.role,c.generation,c.error?.code,tick]);return {...state,refresh:()=>setTick(n=>n+1)};}
export function useMaterialFlow(){const c=useConnection();const flow=materialFlow(c.session?.employee_id||'disconnected',materialApi);const state=useSyncExternalStore(flow.subscribe,()=>flow.state);const baseLocked=!c.session||!!c.error||state.busy||!!state.pending||state.error?.code==='material_storage_unavailable';return {flow,state,locked:baseLocked||!['admin','researcher'].includes(c.session?.role||''),saveLocked:baseLocked||!['admin','researcher','readonly'].includes(c.session?.role||'')};}
