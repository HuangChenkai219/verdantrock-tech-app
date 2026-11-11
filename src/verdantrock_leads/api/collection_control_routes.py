"""Fixed collection-control transport; server-resolved authority and identity only."""
import re

from fastapi import Depends, Request, Response

from ..worker.autonomy import CollectionControlService
from ..worker.autonomy_contracts import TaskDefinition, TaskAction, OfflineGrant, ReasonBody, EmergencyBody
from .auth import ApiError
from .contracts import Envelope
from .runtime_status import process_status


def install(app, *, require, ok):
    current=Depends(require('tasks_read')); admin=Depends(require('administration'))

    def context(principal):
        local = getattr(app.state, 'dev_local_collection', None)
        if local is not None:
            service, scope = local
            return service, scope(principal)
        if not app.state.worker or not app.state.management:
            raise ApiError('collection_control_unconfigured',503)
        # API startup never initializes another workspace or installs a binding.
        return CollectionControlService(app.state.worker,app.state.management,
            config_dir=app.state.settings.config_dir,bind=False), principal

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
        service, actor = context(principal)
        value = service.catalog(actor)
        value.update(execution_mode='synthetic_only', real_network_enabled=False)
        if getattr(app.state, 'dev_local_collection', None) is not None:
            health = process_status(app.state.settings)
            value['worker_process_state'] = health['state']
            value['worker_execution_available'] = health['state'] == 'healthy' and health['worker_alive'] is True
        return result(request,response,value)

    @app.get('/v1/collection-control/tasks',response_model=Envelope[dict])
    def tasks(request:Request,principal=current):
        service, actor = context(principal)
        return ok(request,service.tasks(actor))

    @app.get('/v1/collection-control/tasks/{id}',response_model=Envelope[dict])
    def task(id:str,request:Request,response:Response,principal=current):
        service, actor = context(principal)
        return result(request,response,service.task(actor,id))

    @app.get('/v1/collection-control/operations/{key}',response_model=Envelope[dict])
    def operation(key:str,request:Request,response:Response,principal=current):
        service, actor = context(principal)
        return result(request,response,service.operation(actor,key))

    @app.post('/v1/collection-control/tasks',response_model=Envelope[dict])
    def create(body:TaskDefinition,request:Request,response:Response,principal=current):
        key,_=headers(request)
        service, actor = context(principal)
        return result(request,response,service.create_task(actor,key,body))

    @app.post('/v1/collection-control/tasks/{id}/actions/{action}',response_model=Envelope[dict])
    def action(id:str,action:str,body:TaskAction,request:Request,response:Response,principal=current):
        key,revision=headers(request,change=True)
        service, actor = context(principal)
        return result(request,response,service.action(actor,key,id,revision,action,body))

    @app.post('/v1/collection-control/grants',response_model=Envelope[dict])
    def grant(body:OfflineGrant,request:Request,response:Response,principal=admin):
        key,_=headers(request)
        service, actor = context(principal)
        return result(request,response,service.issue_grant(actor,key,body))

    @app.post('/v1/collection-control/grants/{id}/revoke',response_model=Envelope[dict])
    def revoke(id:str,body:ReasonBody,request:Request,response:Response,principal=admin):
        key,revision=headers(request,change=True)
        service, actor = context(principal)
        return result(request,response,service.revoke_grant(actor,key,id,revision,body.reason))

    @app.post('/v1/collection-control/emergency',response_model=Envelope[dict])
    def emergency(body:EmergencyBody,request:Request,response:Response,principal=admin):
        key,revision=headers(request,change=True)
        service, actor = context(principal)
        return result(request,response,service.emergency(actor,key,body,revision))
