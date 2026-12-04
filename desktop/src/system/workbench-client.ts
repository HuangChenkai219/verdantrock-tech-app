import {useEffect,useState} from 'react';
import {useConnection} from '../api/connection';
import {controlApi} from '../api/control-client';
import type {Summary} from '../api/ExperiencePanels';
import type {ApiPage,ApiFault} from '../api/contracts';
import {crmApi} from '../crm/client';
import type {Followup,Opportunity,Statistics} from '../crm/components';
import {materialApi,type MaterialRecord} from '../material/client';
import {connectionIdentity,systemApi} from './client';
import {validateSystemResponse,type Notification} from './flow';
import {loadIndependent,type ModuleSnapshot} from './workbench';
export interface MaterialStats {counts:Record<string,number>;active_projects:number;open_plans:number;file_bytes:number}
interface Data {leads:ModuleSnapshot<Summary>;crm:ModuleSnapshot<Statistics>;followups:ModuleSnapshot<ApiPage<Followup>>;opportunities:ModuleSnapshot<ApiPage<Opportunity>>;material:ModuleSnapshot<MaterialStats>;plans:ModuleSnapshot<ApiPage<MaterialRecord>>;projects:ModuleSnapshot<ApiPage<MaterialRecord>>;notifications:ModuleSnapshot<ApiPage<Notification>>}
export function useWorkbench(){
    const connection=useConnection(), identity=connectionIdentity(connection);
    const country=connection.session?.countries[0]||null;
    const [tick,setTick]=useState(0);
    const token=JSON.stringify([identity,tick]);
    const [state,setState]=useState<{token:string;data:Partial<Data>|null;loading:boolean}>({token:'',data:null,loading:true});
    useEffect(()=>{
        let closed=false;
        const canLoad=!!connection.session&&!connection.error&&!!country;
        setState({token,data:null,loading:canLoad});
        if(!connection.session||connection.error||!country)return;
        const actor=connection.session.employee_id;
        const data=<T,>(p:Promise<{data:T}>)=>p.then(r=>r.data);
        void loadIndependent({
            leads:()=>data(controlApi.execute<Summary>({operation:'summary',country_code:country})),
            crm:()=>data(crmApi.execute<Statistics>({operation:'stats',country_code:country})),
            followups:()=>data(crmApi.execute<ApiPage<Followup>>({operation:'followups',country_code:country})),
            opportunities:()=>data(crmApi.execute<ApiPage<Opportunity>>({operation:'opportunities',country_code:country})),
            material:()=>data(materialApi.execute<MaterialStats>({operation:'stats'})),
            plans:()=>data(materialApi.execute<ApiPage<MaterialRecord>>({operation:'list',kind:'plan'})),
            projects:()=>data(materialApi.execute<ApiPage<MaterialRecord>>({operation:'list',kind:'project'})),
            notifications:async()=>{
                const request={operation:'notifications'} as const;
                return validateSystemResponse(request,await systemApi.execute(request),actor).data as ApiPage<Notification>;
            },
        },results=>{
            if(!closed)setState({token,data:results,loading:true});
        }).then(results=>{
            if(!closed)setState({token,data:results,loading:false});
        });
        return()=>{closed=true;};
        // Principal, role, scope, connection and explicit refresh isolate each snapshot.
        // eslint-disable-next-line react-hooks/exhaustive-deps
    },[token]);
    return {data:state.token===token?state.data:null,loading:state.token===token?state.loading:true,
        country,error:connection.error as ApiFault|null,refresh:()=>setTick(n=>n+1)};
}
