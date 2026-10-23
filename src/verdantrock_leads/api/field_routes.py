"""Closed field-review routes; no CLI execution, permission issuer or network."""
from datetime import datetime
import re
from typing import Literal
from uuid import UUID

from fastapi import Depends, Request, Response
from pydantic import Field
from sqlalchemy.exc import SQLAlchemyError

from .auth import ApiError, PERMISSIONS
from .contracts import Envelope
from ..b2b_sources.models import SafeModel
from ..enrichment.review_api import FieldReview
from ..lead_collection.bridges import session_at


class FieldProposal(SafeModel):
    field_name: Literal['company_name','website','country_code','region','city','address','phone','email',
        'industry_category','products','business_role','factory_evidence']
    field_value: str = Field(min_length=1,max_length=1000)
    source_provider: Literal['official_website','overture','sg_acra','manual']
    source_url: str = Field(max_length=1000)
    observed_at: datetime | None = None
    permission_id: UUID | None = None
    business_location_id: UUID | None = None
    license_status: Literal['permitted','unknown','denied'] = 'unknown'
    rights_basis: str = Field(min_length=1,max_length=1000)
    confidence: float = Field(ge=0,le=1)
    notes: str = Field(default='',max_length=1000)
    reason: str = Field(min_length=1,max_length=1000)


class FieldDecision(SafeModel):
    action: Literal['accept','reject']
    reason: str = Field(min_length=1,max_length=1000)
    resolve_conflict: bool = False


class FieldUndo(SafeModel):
    reason: str = Field(min_length=1,max_length=1000)


def install(app,*,require,ok,view):
    read=Depends(require('read'));review=Depends(require('review'))

    def enabled():
        settings=app.state.settings
        return (settings.mode=='development' and bool(getattr(settings,'review_writes',False))
            and settings.isolated_root is not None and settings.database is not None
            and settings.database.resolve().is_relative_to(settings.isolated_root.resolve()))

    def service(session,row,principal):
        return FieldReview(session,row,principal,app.state.leads.overture.permission)

    def key(request,revision_required=True):
        operation=request.headers.get('idempotency-key','')
        revision=request.headers.get('if-match','')
        if not operation or revision_required and not revision:raise ApiError('precondition_required',428)
        if not re.fullmatch('[a-zA-Z0-9_-]{1,100}',operation):raise ApiError('invalid_input',422)
        if revision_required and not re.fullmatch('"[a-f0-9]{64}"',revision):raise ApiError('invalid_input',422)
        return operation,revision[1:-1]

    def execute(id,request,principal,operation,body):
        if not enabled():raise ApiError('review_writes_disabled',403)
        operation_id,revision=key(request)
        row=view(id,principal)
        try:
            with session_at(app.state.settings.database,write=True) as session:
                review_service=service(session,row,principal)
                if operation=='propose':
                    body['proposal']['company_id']=review_service.company().internal_id
                    body['proposal']['reviewer']=principal.employee_id
                result=review_service.command(operation,body,key=operation_id,revision=revision)
        except SQLAlchemyError:raise ApiError('stored_results_unavailable',503) from None
        return ok(request,result)

    @app.get('/v1/experience/fields/{id}',response_model=Envelope[dict])
    def fields(id:UUID,request:Request,response:Response,principal=read):
        row=view(id,principal)
        try:
            with session_at(app.state.settings.database) as session:
                result=service(session,row,principal).read()
        except SQLAlchemyError:raise ApiError('stored_results_unavailable',503) from None
        authorized='review' in PERMISSIONS[principal.role]
        permitted=bool(result['available_fields'] or result['items'])
        result['write_enabled']=enabled() and authorized and permitted
        result['blocked_reason']=(None if result['write_enabled'] else 'review_writes_disabled' if not enabled()
            else 'forbidden' if not authorized else 'field_permission_required')
        response.headers['ETag']='"'+result['revision']+'"'
        return ok(request,result)

    @app.get('/v1/experience/fields/{id}/operations/{operation_id}',response_model=Envelope[dict])
    def receipt(id:UUID,operation_id:str,request:Request,principal=review):
        if not re.fullmatch('[a-zA-Z0-9_-]{1,100}',operation_id):raise ApiError('invalid_input',422)
        row=view(id,principal)
        try:
            with session_at(app.state.settings.database) as session:
                result=service(session,row,principal).receipt(operation_id)
        except SQLAlchemyError:raise ApiError('stored_results_unavailable',503) from None
        return ok(request,result)

    @app.post('/v1/experience/fields/{id}/proposals',response_model=Envelope[dict])
    def propose(id:UUID,body:FieldProposal,request:Request,principal=review):
        values=body.model_dump(mode='json',exclude_unset=True,exclude={'reason'})
        if values.get('observed_at') is None:values.pop('observed_at',None)
        return execute(id,request,principal,'propose',dict(proposal=values,reason=body.reason))

    @app.post('/v1/experience/fields/{id}/{evidence_id}/decisions',response_model=Envelope[dict])
    def decide(id:UUID,evidence_id:UUID,body:FieldDecision,request:Request,principal=review):
        return execute(id,request,principal,body.action,dict(evidence_id=str(evidence_id),reason=body.reason,resolve_conflict=body.resolve_conflict))

    @app.post('/v1/experience/fields/{id}/actions/{action_id}/undo',response_model=Envelope[dict])
    def undo(id:UUID,action_id:UUID,body:FieldUndo,request:Request,principal=review):
        return execute(id,request,principal,'undo',dict(action_id=str(action_id),reason=body.reason))
