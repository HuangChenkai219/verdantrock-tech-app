"""Small scoped adapters for desktop discovery. No new collector or issuer."""
from typing import Annotated
from uuid import UUID
from fastapi import Depends,Request,Query
from pydantic import Field
from .auth import ApiError,PERMISSIONS
from .contracts import Envelope
from ..b2b_sources.models import SafeModel
from ..lead_collection.contracts import CollectionScope,PlanLimits,LeadQuery
from ..lead_collection.router import CountrySourceRouter
from ..lead_collection.bridges import session_at

class Preview(SafeModel):
    scope:CollectionScope
    limits:PlanLimits=Field(default_factory=PlanLimits)
    configuration_ids:list[UUID]=Field(default_factory=list,max_length=20)

class Proposal(SafeModel):
    candidate_id:UUID
    place_id:UUID
    permission_relationship_id:UUID
    reason:str=Field(min_length=10,max_length=1000)


def install(app,*,require,ok,view,registry,relationship,key_revision):
    read=Depends(require('read'));review=Depends(require('review'))
    def scoped(actor,code):
        if code not in actor.countries:raise ApiError('scope_forbidden',403)
    def rows(actor,code):
        scoped(actor,code);items=[];partial=False
        for offset in range(0,1000,100):
            page=app.state.leads.query(LeadQuery(country_code=code,provider='sg_acra',limit=100,offset=offset))
            items.extend(page.items);partial=partial or page.partial
            if page.next_offset is None:break
        else:partial=True
        return items,partial
    def router():return CountrySourceRouter(app.state.settings.config_dir,app.state.settings.database)

    @app.get('/v1/experience/acra-reception',response_model=Envelope[dict])
    def acra_reception(request:Request,principal=Depends(require('tasks_read'))):
        from ..worker.received_acra_provider import ReceivedAcraRegistry
        from ..lead_collection.acra_datastore import request_plan
        from ..lead_collection.acra_capture_host import status as capture_status
        scoped(principal,'SG');worker=app.state.worker
        try:execution_host=capture_status()
        except (ValueError,OSError):raise ApiError('acra_capture_evidence_unavailable',503) from None
        result=dict(status='NO_SEALED_OBSERVATION',can_execute=False,external_authorization_installed=False,
            execution_host=execution_host,
            protocol_semantics='Datastore: documented GET query parameters, actual schema/filter pending independently approved response; Filtered Download: documented GET JSON body',
            datastore=request_plan(),
            bbbike=dict(status='READY_PENDING_ASSET_AND_OWNER_APPROVAL',directory='https://download.bbbike.org/osm/bbbike/Singapore/',
                custom_extract='https://extract.bbbike.org/',directory_reviewed_on='2026-10-23',listed_pbf_size='37 MB (rounded directory display)',
                maximum_file_bytes=33554432,exact_file_bytes=None,file_updated_at=None,file_sha256=None,qualified_local_asset=False,
                parser_bridge='implemented_file_provenance_not_overpass_wire',can_download=False,can_submit_extract=False),
            proposed_limits=request_plan(),
            seal=None,runs=[],production_authorized=False,new_external_requests=0)
        if type(worker.provider_registry) is ReceivedAcraRegistry:
            try:
                result.update(status='SYNTHETIC_SEAL_VERIFIED' if worker.provider_registry.adapter.source.synthetic else 'REVIEWED_SEAL_PRESENT',
                    seal=worker.provider_registry.adapter.source.summary())
                for run in worker.history(limit=10):
                    if run['spec']['scope']['country_code']=='SG' and run['spec']['provider']=='sg_acra' and run['spec']['handler']=='provider':
                        result['runs'].append(dict(execution_id=run['execution_id'],plan_id=run['plan_id'],status=run['status'],error_code=run['error_code'],
                            result=worker.compiled_result(run['execution_id'])))
            except (ValueError,OSError):raise ApiError('acra_reception_unavailable',503) from None
        return ok(request,result)

    @app.get('/v1/experience/osm-trial',response_model=Envelope[dict])
    def osm_trial(request:Request,principal=Depends(require('tasks_read'))):
        from ..lead_collection.trial_status import trial_status
        scoped(principal,'SG')
        try:state=trial_status()
        except ValueError:raise ApiError('trial_evidence_unavailable',503) from None
        return ok(request,state)

    @app.get('/v1/experience/retained-sources',response_model=Envelope[dict])
    def retained_sources(request:Request,country_code:Annotated[str,Query(pattern='^[A-Z]{2}$')],principal=Depends(require('tasks_read'))):
        from ..lead_collection.retained_places import RetainedPlaces
        from ..lead_collection.collection_readiness import readiness
        scoped(principal,country_code)
        result=RetainedPlaces(app.state.settings.database,app.state.settings.osm_database).summary(country_code=country_code)
        return ok(request,dict(result,readiness=readiness(country_code)))

    @app.get('/v1/experience/cross-source/{id}',response_model=Envelope[dict])
    def cross_source(id:UUID,request:Request,principal=read):
        from ..lead_collection.cross_source import assess
        row=view(id,principal)
        if not row.candidate_id:raise ApiError('registry_candidate_required',422)
        return ok(request,assess(app.state.leads,row.candidate_id))

    @app.get('/v1/experience/retained-source',response_model=Envelope[dict])
    def retained_source(request:Request,principal=Depends(require('tasks_read'))):
        from ..worker.retained_provider import RetainedRegistry
        scoped(principal,'SG')
        provider=app.state.worker.provider_registry
        if type(provider) is not RetainedRegistry:raise ApiError('retained_source_unconfigured',503)
        try:return ok(request,provider.adapter.source.summary())
        except ValueError:raise ApiError('retained_source_invalid',503) from None

    @app.get('/v1/experience/summary',response_model=Envelope[dict])
    def summary(request:Request,country_code:Annotated[str,Query(pattern='^[A-Z]{2}$')],principal=read):
        items,partial=rows(principal,country_code);plans=[];runs=[];worker_partial=False
        if 'tasks_read' in PERMISSIONS[principal.role]:
            for fetch,dest in [(app.state.worker.plans,plans),(app.state.worker.history,runs)]:
                for offset in range(0,1000,100):
                    batch=fetch(limit=100,offset=offset);dest.extend(r for r in batch if r['spec']['scope']['country_code']==country_code)
                    if len(batch)<100:break
                else:worker_partial=True
        else:worker_partial=True
        pending=[r for r in items if any(r.confirmations.get(k,'unknown') in {'unknown','deferred','pending'} for k in ('industry','production','factory'))]
        return ok(request,dict(country_code=country_code,candidate_count=None if partial else len(items),observed_candidates=len(items),partial=partial,
            pending_review=None if partial else len(pending),today_added=None,today_reason='creation_time_metric_not_connected',
            active_runs=None if worker_partial else sum(r['status']=='running' for r in runs),worker_partial=worker_partial,
            alerts=[dict(execution_id=r['execution_id'],plan_id=r['plan_id'],status=r['status'],error_code=r['error_code']) for r in runs if r['status'] in {'failed','blocked','needs_reconciliation'}][:50],
            recent_runs=[{k:r.get(k) for k in ('execution_id','plan_id','status','created_at','error_code')} for r in runs[:10]],
            review_items=[dict(id=r.id,candidate_id=r.candidate_id,status=r.review_status,confirmations=r.confirmations) for r in pending[:50]],
            synthetic_candidates=sum(r.synthetic for r in items),network_requests=0,real_network_enabled=False))

    @app.get('/v1/experience/providers',response_model=Envelope[dict])
    def providers(request:Request,country_code:Annotated[str,Query(pattern='^[A-Z]{2}$')],principal=read):
        from .source_diagnostics import SourceDiagnostics
        scoped(principal,country_code);r=router()
        items=SourceDiagnostics(app.state.settings).metadata(country_code,r)
        return ok(request,dict(items=items,real_network_enabled=False,budget=app.state.worker.budget() if 'budget' in PERMISSIONS[principal.role] else None,
            budget_authority='isolated_worker_ledger',budget_blocked_reason=None if 'budget' in PERMISSIONS[principal.role] else 'forbidden',
            regions=[dict(key=k,**v.model_dump(mode='json')) for k,v in r.config.regions.items() if v.country_code==country_code]))

    @app.post('/v1/experience/preview',response_model=Envelope[dict])
    def preview(body:Preview,request:Request,principal=read):
        scoped(principal,body.scope.country_code);configs=[]
        if body.configuration_ids:
            if 'administration' not in PERMISSIONS[principal.role]:raise ApiError('forbidden',403)
            if app.state.management is None:raise ApiError('management_unconfigured',503)
            for identity in body.configuration_ids:
                row=app.state.management.get(str(identity))
                if not row['kind'].startswith('configuration:'):raise ApiError('invalid_input',422)
                code=row['value'].get('country_code',row['value'].get('code') if row['kind']=='configuration:country' else None)
                if code is not None:scoped(principal,code)
                if code is not None and code!=body.scope.country_code:raise ApiError('configuration_scope',422)
                configs.append(dict(id=row['id'],kind=row['kind'],revision=row['revision'],enabled=row['value']['enabled'],effective=False))
        plan=router().plan(body.scope,limits=body.limits)
        present={r['kind'].split(':')[1] for r in configs}
        return ok(request,dict(plan=plan.model_dump(mode='json'),configurations=configs,
            missing_configuration_kinds=sorted({'country','region','industry','search_rule','provider','execution_policy'}-present),
            configuration_effect='draft_reference_only',keywords_effect='ACRA uses exact SSIC, no keyword network query',
            published=False,worker_started=False))

    @app.get('/v1/experience/quality/{id}',response_model=Envelope[dict])
    def quality(id:UUID,request:Request,principal=read):
        from .source_diagnostics import stored_quality
        from sqlalchemy.exc import SQLAlchemyError
        from .app import _lead
        row=view(id,principal);projection=_lead(row)
        result=dict(id=row.id,confirmations=projection.confirmations,review_status=projection.review_status,
            synthetic=row.synthetic,source_version=projection.source_version,field_evidence={k:v for k,v in row.field_evidence.items() if k in projection.fields},
            quality_metrics=None,enrichment=None,blocked_reason='independent_company_license_required',duplicate_decision=None,
            stored_classifications=[],field_permissions=[])
        with session_at(app.state.settings.database) as session:
            try:result.update(stored_quality(session,row,principal))
            except SQLAlchemyError:result['blocked_reason']='stored_results_unavailable'
        return ok(request,result)

    @app.get('/v1/experience/relationship-operations/{operation_id}',response_model=Envelope[dict])
    def relation_receipt(operation_id:UUID,request:Request,principal=review):
        result=app.state.leads.relationship_operation(str(operation_id),principal.employee_id)
        if result['receipt']:registry(result['receipt']['candidate_id'],principal)
        return ok(request,result)

    @app.post('/v1/experience/relationship-proposals',response_model=Envelope[dict])
    def propose(body:Proposal,request:Request,principal=review):
        from ..lead_collection.contracts import RelationshipPermission
        registry(body.candidate_id,principal);view(body.place_id,principal)
        prior=relationship(body.permission_relationship_id,principal)
        if prior['place_id']!=str(body.place_id):raise ApiError('rights_denied',403)
        key,revision=key_revision(request)
        row=app.state.leads.propose_relationship(str(body.candidate_id),str(body.place_id),
            RelationshipPermission.model_validate(prior['permission']),command=dict(operation_id=key,expected_revision=revision,actor=principal.employee_id,reason=body.reason))
        return ok(request,row)
