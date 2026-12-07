"""Formal lead reads and explicit admission. CRM keeps its own application API."""
import re
from uuid import UUID

from fastapi import Depends, Query, Request, Response
from pydantic import ValidationError

from ..b2b_sources.acra.isolated_candidates import CandidateError
from ..b2b_sources.models import SafeModel
from ..lead_collection.errors import LeadError
from ..lead_collection.formal_leads import EXPORT_BLOCKED_REASON, FollowUpCommand, FollowUpPriority, FollowUpSort, FollowUpStage
from .auth import ApiError
from .contracts import Envelope
from .preconditions import operation_preconditions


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

    def versioned(request, response, data):
        result = ok(request,data)
        (result if isinstance(result,Response) else response).headers['ETag'] = '"' + data['revision'] + '"'
        return result

    def committed(request, response, receipt):
        result = ok(request,receipt)
        actual = result if isinstance(result,Response) else response
        actual.headers['X-Operation-Id'] = receipt['operation_id']
        actual.status_code = 201
        return result

    def run_batch(action):
        try:
            return action()
        except CandidateError as error:
            raise ApiError(error.code,error.status) from None
        except LeadError as error:
            if error.code == 'resource_limit':
                raise ApiError('formal_admission_batch_limit',409) from None
            raise ApiError('formal_admission_batch_unavailable',503) from None

    @app.get('/v1/formal-leads', response_model=Envelope[dict])
    def formal_leads(request: Request, text: str = Query('', max_length=300),
                     stage: FollowUpStage | None = None, priority: FollowUpPriority | None = None,
                     sort: FollowUpSort = 'newest',
                     offset: int = Query(0, ge=0, le=10000), limit: int = Query(50, ge=1, le=100), principal=read):
        page = binding().list(principal,text=text,stage=stage,priority=priority,sort=sort,offset=offset,limit=limit)
        return ok(request,dict(page,export_blocked_reason=EXPORT_BLOCKED_REASON))

    @app.get('/v1/formal-leads/destinations', response_model=Envelope[dict])
    def destination_status(request: Request, principal=write):
        if destinations is None or 'SG' not in principal.countries or principal.role!='admin':
            raise ApiError('destination_review_unavailable',403)
        return ok(request,destinations())

    @app.get('/v1/formal-leads/batch-admission', response_model=Envelope[dict])
    def formal_batch_admission_preview(request: Request, response: Response, principal=write):
        preview = run_batch(lambda:binding().batch_preview(principal))
        return versioned(request,response,dict(preview,writable=allow_admission))

    @app.post('/v1/formal-leads/batch-admission', status_code=201, response_model=Envelope[dict])
    def formal_batch_admit(body: FormalAdmissionCommand, request: Request, response: Response, principal=write):
        if not allow_admission:
            raise ApiError('formal_admission_write_disabled',403)
        operation,revision = operation_preconditions(request,revision_pattern=r'[a-f0-9]{64}')
        receipt = run_batch(lambda:binding().admit_batch(principal,operation,revision,confirmed=body.confirmed))
        return committed(request,response,receipt)

    @app.get('/v1/formal-leads/batch-admission/operations/{operation_id}', response_model=Envelope[dict])
    def formal_batch_admission_operation(operation_id: UUID, request: Request, principal=write):
        return ok(request,binding().batch_operation(principal,str(operation_id)))

    @app.get('/v1/formal-leads/operations/{operation_id}', response_model=Envelope[dict])
    def formal_admission_operation(operation_id: UUID, request: Request, principal=write):
        return ok(request,binding().operation(principal,str(operation_id)))

    @app.get('/v1/formal-leads/followup-operations/{operation_id}', response_model=Envelope[dict])
    def formal_followup_operation(operation_id: UUID, request: Request, principal=write):
        return ok(request,binding().followup_operation(principal,str(operation_id)))

    @app.get('/v1/formal-leads/{id}/followups', response_model=Envelope[dict])
    def formal_followups(id: UUID, request: Request, response: Response,
                         offset: int = Query(0, ge=0, le=10000), limit: int = Query(30, ge=1, le=100), principal=write):
        history = binding().followups(principal,str(id),offset=offset,limit=limit)
        return versioned(request,response,dict(history,writable=allow_admission))

    @app.post('/v1/formal-leads/{id}/followups', status_code=201, response_model=Envelope[dict],
              openapi_extra={'requestBody': {'content': {'application/json': {'schema': FollowUpCommand.model_json_schema()}}}})
    def formal_follow_up(id: UUID, body: dict, request: Request, response: Response, principal=write):
        try:
            command = FollowUpCommand.model_validate(body)
        except ValidationError as error:
            raise ApiError('invalid_input',422) from error
        if not allow_admission:
            raise ApiError('formal_followup_write_disabled',403)
        operation,revision = operation_preconditions(request,revision_pattern=r'[a-f0-9]{64}')
        receipt = binding().follow_up(principal,str(id),operation,revision,command)
        return committed(request,response,receipt)

    @app.get('/v1/formal-leads/{enterprise_id}/admission', response_model=Envelope[dict])
    def formal_admission_preview(enterprise_id: UUID, request: Request, response: Response, principal=read):
        preview = binding().preview(principal,str(enterprise_id))
        return versioned(request,response,preview)

    @app.get('/v1/formal-leads/{id}', response_model=Envelope[dict])
    def formal_lead(id: UUID, request: Request, response: Response, principal=read):
        row = binding().get(principal,str(id))
        return versioned(request,response,row)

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
        return committed(request,response,receipt)
