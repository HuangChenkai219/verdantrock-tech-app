"""Inert identity integration endpoints; production mode remains fail-closed."""
from fastapi import Request
from pydantic import Field
from ..b2b_sources.models import SafeModel
from .auth import ApiError
from .contracts import EmptyBody,Envelope


class OidcCallback(SafeModel):
    state: str = Field(min_length=32,max_length=256,repr=False)
    code: str = Field(min_length=1,max_length=2048,repr=False)


def install(app,*,ok):
    def flow(request):
        if app.state.settings.mode!='development': raise ApiError('production_identity_unconfigured',503)
        if not request.client or request.client.host not in {'127.0.0.1','::1','testclient'}:
            raise ApiError('development_loopback_only',403)
        if app.state.identity_flow is None: raise ApiError('identity_adapter_unconfigured',503)
        return app.state.identity_flow
    @app.post('/v1/auth/oidc/start',response_model=Envelope[dict])
    def start(body:EmptyBody,request:Request):
        return ok(request,flow(request).start())
    @app.post('/v1/auth/oidc/callback',response_model=Envelope[dict])
    def callback(body:OidcCallback,request:Request):
        return ok(request,flow(request).complete(body.state,body.code))
