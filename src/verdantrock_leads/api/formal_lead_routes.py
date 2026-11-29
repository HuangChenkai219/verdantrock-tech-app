"""Formal lead reads and explicit admission. CRM keeps its own application API."""
import re
from uuid import UUID

from fastapi import Depends, Query, Request, Response

from ..b2b_sources.models import SafeModel
from .auth import ApiError
from .contracts import Envelope


class FormalAdmissionCommand(SafeModel):
    confirmed: bool


def install(app, *, require, ok, service=None, allow_admission=False, destinations=None):
    """Seat the service only after the hosting workspace has verified its bindings."""
    read = Depends(require('read'))
    write = Depends(require('sales_review'))

    def binding():
        if service is None:
            raise ApiError('formal_lead_authority_unavailable', 503)
        return service

    @app.get('/v1/formal-leads', response_model=Envelope[dict])
    def formal_leads(request: Request, text: str = Query('', max_length=300),
                     offset: int = Query(0, ge=0, le=10000), limit: int = Query(50, ge=1, le=100), principal=read):
        return ok(request,binding().list(principal,text=text,offset=offset,limit=limit))

    @app.get('/v1/formal-leads/destinations', response_model=Envelope[dict])
    def destination_status(request: Request, principal=write):
        if destinations is None or 'SG' not in principal.countries or principal.role!='admin':
            raise ApiError('destination_review_unavailable',403)
        return ok(request,destinations())

    @app.get('/v1/formal-leads/operations/{operation_id}', response_model=Envelope[dict])
    def formal_admission_operation(operation_id: UUID, request: Request, principal=write):
        return ok(request,binding().operation(principal,str(operation_id)))

    @app.get('/v1/formal-leads/{enterprise_id}/admission', response_model=Envelope[dict])
    def formal_admission_preview(enterprise_id: UUID, request: Request, response: Response, principal=read):
        preview = binding().preview(principal,str(enterprise_id))
        response.headers['ETag'] = '"' + preview['revision'] + '"'
        return ok(request,preview)

    @app.get('/v1/formal-leads/{id}', response_model=Envelope[dict])
    def formal_lead(id: UUID, request: Request, response: Response, principal=read):
        row = binding().get(principal,str(id))
        response.headers['ETag'] = '"' + row['revision'] + '"'
        return ok(request,row)

    @app.post('/v1/formal-leads/{enterprise_id}/admit', status_code=201, response_model=Envelope[dict])
    def formal_admit(enterprise_id: UUID, body: FormalAdmissionCommand, request: Request, response: Response, principal=write):
        if not allow_admission:
            raise ApiError('formal_admission_write_disabled',403)
        operation, revision = request.headers.get('idempotency-key'), request.headers.get('if-match')
        if not operation or not revision:
            raise ApiError('precondition_required',428)
        try:
            operation = str(UUID(operation))
        except ValueError:
            raise ApiError('invalid_input',422) from None
        if not re.fullmatch(r'"[a-f0-9]{64}"',revision):
            raise ApiError('invalid_input',422)
        receipt = binding().admit(principal,str(enterprise_id),operation,revision[1:-1],confirmed=body.confirmed)
        response.headers['X-Operation-Id'] = operation
        return ok(request,receipt)
