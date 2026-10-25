"""Fixed collection-control transport; server-resolved authority and identity only."""
import re

from fastapi import Depends, Request, Response

from ..worker.autonomy import CollectionControlService
from ..worker.autonomy_contracts import TaskDefinition, TaskAction, OfflineGrant, ReasonBody, EmergencyBody
from .auth import ApiError
from .contracts import Envelope


def install(app, *, require, ok):
    current=Depends(require('tasks_read')); admin=Depends(require('administration'))

    def service():
        if not app.state.worker or not app.state.management:
            raise ApiError('collection_control_unconfigured',503)
        # API startup never initializes another workspace or installs a binding.
        return CollectionControlService(app.state.worker,app.state.management,
            config_dir=app.state.settings.config_dir,bind=False)

    def headers(request, *, change=False):
        key=request.headers.get('idempotency-key','')
        if not re.fullmatch(r'[a-zA-Z0-9_-]{1,100}',key): raise ApiError('idempotency_key_required',428)
        value=request.headers.get('if-match')
        if change and value is None: raise ApiError('precondition_required',428)
        if value is not None and not re.fullmatch(r'"\d+"',value): raise ApiError('invalid_input',422)
        return key,value[1:-1] if value else None

    def result(request,response,value):
        if 'revision' in value: response.headers['ETag']='"'+str(value['revision'])+'"'
        return ok(request,value)

    @app.get('/v1/collection-control/catalog',response_model=Envelope[dict])
    def catalog(request:Request,response:Response,principal=current):
        return result(request,response,service().catalog(principal))

    @app.get('/v1/collection-control/tasks',response_model=Envelope[dict])
    def tasks(request:Request,principal=current):
        return ok(request,service().tasks(principal))

    @app.get('/v1/collection-control/tasks/{id}',response_model=Envelope[dict])
    def task(id:str,request:Request,response:Response,principal=current):
        return result(request,response,service().task(principal,id))

    @app.get('/v1/collection-control/operations/{key}',response_model=Envelope[dict])
    def operation(key:str,request:Request,response:Response,principal=current):
        return result(request,response,service().operation(principal,key))

    @app.post('/v1/collection-control/tasks',response_model=Envelope[dict])
    def create(body:TaskDefinition,request:Request,response:Response,principal=current):
        key,_=headers(request)
        return result(request,response,service().create_task(principal,key,body))

    @app.post('/v1/collection-control/tasks/{id}/actions/{action}',response_model=Envelope[dict])
    def action(id:str,action:str,body:TaskAction,request:Request,response:Response,principal=current):
        key,revision=headers(request,change=True)
        return result(request,response,service().action(principal,key,id,revision,action,body))

    @app.post('/v1/collection-control/grants',response_model=Envelope[dict])
    def grant(body:OfflineGrant,request:Request,response:Response,principal=admin):
        key,_=headers(request)
        return result(request,response,service().issue_grant(principal,key,body))

    @app.post('/v1/collection-control/grants/{id}/revoke',response_model=Envelope[dict])
    def revoke(id:str,body:ReasonBody,request:Request,response:Response,principal=admin):
        key,revision=headers(request,change=True)
        return result(request,response,service().revoke_grant(principal,key,id,revision,body.reason))

    @app.post('/v1/collection-control/emergency',response_model=Envelope[dict])
    def emergency(body:EmergencyBody,request:Request,response:Response,principal=admin):
        key,revision=headers(request,change=True)
        return result(request,response,service().emergency(principal,key,body,revision))
