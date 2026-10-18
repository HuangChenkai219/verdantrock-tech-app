"""Isolated WeCom callback rehearsal. Production remains closed."""
from fastapi import Request,Response,Query
from pydantic import Field
from ..b2b_sources.models import SafeModel
from ..management.service import digest
from .auth import ApiError
from .contracts import EmptyBody,Envelope


class WecomCallback(SafeModel):
    state:str=Field(min_length=32,max_length=256,repr=False)
    code:str=Field(min_length=1,max_length=512,repr=False)


def install(app,*,ok):
    def ready(request):
        if app.state.settings.mode!='development':raise ApiError('production_identity_unconfigured',503)
        if not request.client or request.client.host not in {'127.0.0.1','::1','testclient'}:
            raise ApiError('development_loopback_only',403)
        if app.state.wecom_flow is None:raise ApiError('identity_adapter_unconfigured',503)
        return app.state.wecom_flow

    @app.post('/v1/auth/wecom/start',response_model=Envelope[dict])
    def start(body:EmptyBody,request:Request,response:Response):
        public,cookie,browser=ready(request).start()
        # Inert localhost only. A production callback requires Secure HTTPS.
        response.set_cookie(cookie,browser,max_age=300,httponly=True,secure=request.url.scheme=='https',
            samesite='lax',path='/v1/auth/wecom/callback')
        return ok(request,public)

    def finish(body,request,response):
        flow=ready(request);cookie='wecom_login_'+digest(body.state)[:16]
        if request.url.scheme=='https' and str(request.url).split('?',1)[0]!=flow.config.redirect_uri:
            raise ApiError('callback_origin_mismatch',403)
        result=flow.complete(body.state,body.code,request.cookies.get(cookie))
        response.delete_cookie(cookie,path='/v1/auth/wecom/callback',httponly=True,samesite='lax',secure=request.url.scheme=='https')
        return ok(request,result)

    @app.post('/v1/auth/wecom/callback',response_model=Envelope[dict])
    def callback(body:WecomCallback,request:Request,response:Response):
        return finish(body,request,response)

    @app.get('/v1/auth/wecom/callback',response_model=Envelope[dict])
    def browser_callback(request:Request,response:Response,state:str=Query(min_length=32,max_length=256),
            code:str=Query(min_length=1,max_length=512)):
        return finish(WecomCallback(state=state,code=code),request,response)
