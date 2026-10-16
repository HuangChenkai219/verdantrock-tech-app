"""Configuration publication uses application services, never raw authority tables."""
from uuid import UUID
from fastapi import Depends, Request, Response

from ..management.publication import PublicationDraft, PublicationDecision
from .auth import ApiError
from .contracts import EmptyBody, Envelope


def install(app,*,require,ok,key_revision):
    admin=Depends(require('administration'));research=Depends(require('approval_request'))
    def service():
        if app.state.publication is None: raise ApiError('publication_unconfigured',503)
        return app.state.publication
    def result(request,response,row):
        response.headers['ETag']='"'+row['revision']+'"'
        return ok(request,row)

    @app.post('/v1/publications',response_model=Envelope[dict],status_code=201)
    def draft(body:PublicationDraft,request:Request,response:Response,principal=research):
        key,_=key_revision(request,needs_revision=False)
        return result(request,response,service().draft(principal,key,body))

    @app.get('/v1/publications/{id}',response_model=Envelope[dict])
    def detail(id:UUID,request:Request,response:Response,principal=research):
        return result(request,response,service().read(principal,str(id)))

    @app.get('/v1/publications/{id}/diff',response_model=Envelope[dict])
    def diff(id:UUID,request:Request,principal=research):
        s=service();row=s.read(principal,str(id));changes=[]
        for ref in row['value']['draft']['configurations']:
            current=s.management.get(ref['id'])
            if current['revision']!=ref['revision']:
                changes.append(dict(id=current['id'],snapshot_revision=ref['revision'],current_revision=current['revision']))
        return ok(request,dict(items=changes,snapshot_unchanged=True,real_network_enabled=False))

    @app.get('/v1/publications/{id}/history',response_model=Envelope[dict])
    def history(id:UUID,request:Request,principal=research):
        s=service();s.read(principal,str(id))
        return ok(request,s.management.audit(target=str(id)))

    @app.post('/v1/publications/{id}/validate',response_model=Envelope[dict])
    def validate(id:UUID,body:EmptyBody,request:Request,response:Response,principal=research):
        key,revision=key_revision(request)
        return result(request,response,service().validate(principal,key,str(id),revision))

    @app.post('/v1/publications/{id}/decision',response_model=Envelope[dict])
    def decision(id:UUID,body:PublicationDecision,request:Request,response:Response,principal=admin):
        key,revision=key_revision(request)
        return result(request,response,service().decide(principal,key,str(id),revision,body.action,body.reason))

    def action(command):
        def endpoint(id:UUID,body:EmptyBody,request:Request,response:Response,principal=admin):
            key,revision=key_revision(request);s=service()
            method=s.handoff if command=='handoff' else s.publish
            if command=='reconcile':
                value=s.read(principal,str(id))['value']
                if value['status']=='publishing':method=s.publish
                elif value['status']=='published' and value.get('authority_link_id') and not value.get('handoff'):
                    method=s.handoff
                else:raise ApiError('invalid_transition',409)
            return result(request,response,method(principal,key,str(id),revision))
        app.post('/v1/publications/{id}/'+command,response_model=Envelope[dict],name='publication_'+command)(endpoint)
    for name in ('publish','reconcile','handoff'): action(name)
