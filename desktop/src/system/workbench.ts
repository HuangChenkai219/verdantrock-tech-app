import {normalizeFault} from '../api/client.ts';
import type {ApiFault} from '../api/contracts.ts';
export interface ModuleSnapshot<T=unknown>{data:T|null;error:ApiFault|null}
/** Each source is independent; missing permissions or a failed module never become zero counts. */
export async function loadIndependent<T extends Record<string,()=>Promise<unknown>>>(sources:T):Promise<{[K in keyof T]:ModuleSnapshot<Awaited<ReturnType<T[K]>>>}>{const keys=Object.keys(sources);const rows=await Promise.allSettled(keys.map(k=>Promise.resolve().then(()=>sources[k]())));return Object.fromEntries(rows.map((r,i)=>[keys[i],r.status==='fulfilled'?{data:r.value,error:null}:{data:null,error:normalizeFault(r.reason)}])) as {[K in keyof T]:ModuleSnapshot<Awaited<ReturnType<T[K]>>>};}
