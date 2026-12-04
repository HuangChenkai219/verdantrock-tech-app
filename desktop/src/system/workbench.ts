import {normalizeFault} from '../api/client.ts';
import type {ApiFault} from '../api/contracts.ts';
export interface ModuleSnapshot<T=unknown>{data:T|null;error:ApiFault|null}
type Snapshots<T extends Record<string,()=>Promise<unknown>>> = {[K in keyof T]:ModuleSnapshot<Awaited<ReturnType<T[K]>>>};
/** Each source is independent; missing permissions or a failed module never become zero counts. */
export async function loadIndependent<T extends Record<string,()=>Promise<unknown>>>(
    sources:T, update?:(snapshots:Partial<Snapshots<T>>)=>void,
):Promise<Snapshots<T>>{
    const snapshots:Record<string,ModuleSnapshot>={};
    await Promise.all(Object.entries(sources).map(async ([key,load])=>{
        try { snapshots[key]={data:await load(),error:null}; }
        catch (error) { snapshots[key]={data:null,error:normalizeFault(error)}; }
        update?.({...snapshots} as Partial<Snapshots<T>>);
    }));
    return snapshots as Snapshots<T>;
}
