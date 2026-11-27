"""Fixed, local candidate review surface, separate from source and CRM commands."""
from datetime import date, datetime, timezone
from typing import Annotated, Literal
from uuid import UUID

from fastapi import Depends, Header, Query, Request
from fastapi.security import HTTPAuthorizationCredentials
from pydantic import Field

from ..b2b_sources.acra.isolated_candidates import CandidateError, CandidateStore, FILENAME
from ..b2b_sources.acra.rights_revisions import RightsError
from ..b2b_sources.models import SafeModel
from .auth import ApiError, PERMISSIONS
from ..b2b_sources.acra.batch import BatchStore


class CandidateReview(SafeModel):
    decision: Literal['evidence_usable','rejected','needs_supplement','undo']
    reason: str = Field(min_length=1,max_length=1000)


def install(app, *, require, ok, bearer, verified_owner_session=False, candidate_stores=None):
    read=Depends(require('read'))

    @app.middleware('http')
    async def acra_no_cache(request, call_next):
        response = await call_next(request)
        if request.url.path.startswith('/v1/acra-candidates'):
            response.headers['Cache-Control'] = 'no-store'
        return response

    def store_for(principal, *, content=True, maintenance=False):
        if 'SG' not in principal.countries:raise ApiError('scope_forbidden',403)
        if principal.role=='sales':raise ApiError('acra_candidate_purpose_forbidden',403)
        root=app.state.settings.isolated_root
        if root is None:raise ApiError('candidate_store_unavailable',503)
        registry=candidate_stores.get('rights_registry') if candidate_stores else None
        options={}
        if registry:
            def require_revision(revision):
                return registry.require(revision).revision_id
            if not maintenance:
                try:
                    require_revision(None)
                except RightsError:
                    if content:raise ApiError('acra_candidate_rights_unverified',403) from None
                    return None
            options['require_revision']=require_revision
        if candidate_stores and registry and candidate_stores.get('provisioned_hashes'):
            from ..worker.observed_live import approved_store_seal
            try:
                options['observed_seal']=approved_store_seal(registry,candidate_stores['provisioned_hashes'])
            except (ValueError,OSError):
                raise ApiError('candidate_store_unavailable',503) from None
        store=CandidateStore(candidate_stores['candidate'] if candidate_stores else root.resolve()/FILENAME,**options)
        if not store.installed():raise ApiError('candidate_store_unavailable',503)
        if candidate_stores and not candidate_stores['content_enabled'] and not registry:
            if content:raise ApiError('acra_candidate_rights_unverified',403)
            return None
        return store

    def owner(principal, credentials, *, required=False):
        if verified_owner_session and credentials and 'acra_candidate_review' in PERMISSIONS[principal.role]:
            return True  # SAFE_START's read dependency validates the same Owner session.
        runtime=app.state.owner_runtime
        if runtime is not None and credentials and 'acra_candidate_review' in PERMISSIONS[principal.role]:
            try:actor=runtime._actor(credentials.credentials)
            except ApiError:
                if required:raise
            else:
                if actor.employee_id==principal.employee_id and 'SG' in actor.countries:
                    return True
        if required:raise ApiError('acra_review_forbidden',403)
        return False

    def perform(request, command):
        try:return ok(request,command())
        except CandidateError as e:raise ApiError(e.code,e.status) from None

    @app.get('/v1/acra-candidates')
    def acra_candidate_list(request:Request, principal=read,
            status:Literal['pending','evidence_usable','rejected','needs_supplement']|None=None,
            since:date|None=None, shard:Literal['C']='C', offset:Annotated[int,Query(ge=0,le=10000)]=0):
        since_at=datetime.combine(since,datetime.min.time(),tzinfo=timezone.utc) if since else None
        def list_visible():
            store=store_for(principal,content=False)
            if store is None:return dict(items=[],next_offset=None)
            return store.list(status=status,since=since_at,shard=shard,offset=offset)
        return perform(request,list_visible)

    @app.get('/v1/acra-candidates/{id}')
    def acra_candidate_detail(id:UUID, request:Request,
            credentials:Annotated[HTTPAuthorizationCredentials|None,Depends(bearer)],principal=read):
        return perform(request,lambda:store_for(principal).detail(str(id),can_review=owner(principal,credentials)))

    @app.post('/v1/acra-candidates/{id}/review')
    def acra_candidate_review(id:UUID, body:CandidateReview, request:Request,
            credentials:Annotated[HTTPAuthorizationCredentials|None,Depends(bearer)],
            operation:Annotated[UUID,Header(alias='Idempotency-Key')],
            revision:Annotated[str,Header(alias='If-Match',pattern=r'^"(?:0|[a-f0-9-]{36})"$')], principal=read):
        return perform(request,lambda:store_for(principal).review(str(id),principal.employee_id,str(operation),
            revision[1:-1],body.decision,body.reason,authorized=owner(principal,credentials,required=True)))

    @app.get('/v1/acra-candidates/{id}/review/{operation}')
    def acra_candidate_review_receipt(id:UUID, operation:UUID, request:Request,
            credentials:Annotated[HTTPAuthorizationCredentials|None,Depends(bearer)],principal=read):
        owner(principal,credentials,required=True)
        return perform(request,lambda:store_for(principal).review_receipt(str(id),principal.employee_id,str(operation)))

    @app.post('/v1/acra-candidates/retention/cleanup')
    def acra_candidate_cleanup(request:Request,
            credentials:Annotated[HTTPAuthorizationCredentials|None,Depends(bearer)],
            operation:Annotated[UUID,Header(alias='Idempotency-Key')],principal=read):
        owner(principal,credentials,required=True)
        return perform(request,lambda:store_for(principal,maintenance=True).cleanup(
            BatchStore(candidate_stores['protocol'] if candidate_stores else
                       app.state.settings.isolated_root.resolve()/'acra-c-pilot-protocol.sqlite3'),
            operation_id=str(operation)))
