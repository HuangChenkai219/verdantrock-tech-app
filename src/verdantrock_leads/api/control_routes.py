"""Read-only discovery and actor-scoped receipts for the existing commands.

No execution endpoint or alternative state machine lives here.
"""
import json
from typing import Annotated
from uuid import UUID
from fastapi import Request, Query, Depends
from .auth import ApiError, PERMISSIONS
from .contracts import Envelope, PlanBody
from ..management.contracts import AuthorizationRequest, ApprovalDecision
from ..management.publication import PublicationDraft, PublicationDecision


def install(app, *, require, ok, plan_view, run_view, restrict_plan, restrict_run):
    read=Depends(require('tasks_read'));research=Depends(require('approval_request'))

    @app.get('/v1/control-schema',response_model=Envelope[dict])
    def schema(request:Request,principal=read):
        return ok(request,dict(plan=PlanBody.model_json_schema(),authorization=AuthorizationRequest.model_json_schema(),
            decision=ApprovalDecision.model_json_schema(),publication=PublicationDraft.model_json_schema(),
            publication_decision=PublicationDecision.model_json_schema(),capabilities=dict(
                administration='administration' in PERMISSIONS[principal.role],
                task_write=getattr(app.state,'dev_local_collection',None) is None and 'tasks_write' in PERMISSIONS[principal.role])))

    @app.get('/v1/worker/operations/{operation_id}',response_model=Envelope[dict])
    def worker_receipt(operation_id:UUID,request:Request,principal=read):
        with app.state.worker.store.connect() as con:
            row=con.execute('SELECT * FROM worker_commands WHERE actor=? AND operation_id=?',
                (principal.employee_id,str(operation_id))).fetchone()
        if not row:return ok(request,dict(state='not_found',operation_id=str(operation_id),receipt=None))
        value=json.loads(row['result_json'])
        value=run_view(restrict_run(value,principal)) if row['command'] in {'cancel','resume','trigger'} else plan_view(restrict_plan(value,principal))
        return ok(request,dict(state='persisted',operation_id=str(operation_id),receipt=value))

    @app.get('/v1/control-operations/{operation_id}',response_model=Envelope[dict])
    def receipt(operation_id:UUID,request:Request,revocation_request_id:UUID|None=None,principal=research):
        m=app.state.management
        if m is None:raise ApiError('management_unconfigured',503)
        with m.connect() as con:
            m._actor(con,principal)
            row=con.execute('SELECT result FROM commands WHERE actor=? AND operation_id=?',
                (principal.employee_id,str(operation_id))).fetchone()
        if not row:
            if revocation_request_id is not None:
                if principal.role!='admin':raise ApiError('forbidden',403)
                value=m.get(str(revocation_request_id))
                if value['kind']!='authorization_request':raise ApiError('not_found',404)
                if value['value']['request']['scope']['country_code'] not in principal.countries:raise ApiError('scope_forbidden',403)
                root=app.state.worker.application_receipt('m32-revoke-'+value['id'])
                if root and root.get('status')=='revoked':
                    # This attests the resource's canonical revocation, NOT that
                    # an absent management operation key has committed. An explicit
                    # existing revoke action can now repair metadata safely.
                    value=dict(value,execution_gate=dict(state='revoked_needs_metadata_confirmation',authority_receipt=root))
                    return ok(request,dict(state='authority_persisted',operation_id=str(operation_id),receipt=value))
            return ok(request,dict(state='not_found',operation_id=str(operation_id),receipt=None))
        original=json.loads(row['result'])
        if original.get('kind')=='publication':
            if app.state.publication is None:raise ApiError('publication_unconfigured',503)
            value=app.state.publication.read(principal,original['id'])
        elif original.get('kind')=='authorization_request':
            value=m.get(original['id'])
            if value['kind']!='authorization_request' or principal.role!='admin' and value['owner']!=principal.employee_id:raise ApiError('not_found',404)
            if value['value']['request']['scope']['country_code'] not in principal.countries:raise ApiError('scope_forbidden',403)
        else:raise ApiError('forbidden',403)
        # Persisted means the original command committed. Publishing/handoff state
        # may still require explicit local reconciliation, never a resend.
        return ok(request,dict(state='persisted',operation_id=str(operation_id),receipt=value))

    @app.get('/v1/publications',response_model=Envelope[dict])
    def publications(request:Request,principal=research,limit:Annotated[int,Query(ge=1,le=100)]=50,
                     offset:Annotated[int,Query(ge=0,le=10000)]=0):
        service=app.state.publication
        if service is None:raise ApiError('publication_unconfigured',503)
        page=service.management.list('publication',owner=None if principal.role=='admin' else principal.employee_id,limit=limit,offset=offset)
        items=[]
        for row in page['items']:
            try:items.append(service.read(principal,row['id']))
            except ApiError as exc:
                if exc.status!=403:raise
        if len(items)!=len(page['items']):page.update(total=None,partial=True)
        return ok(request,dict(page,items=items))
