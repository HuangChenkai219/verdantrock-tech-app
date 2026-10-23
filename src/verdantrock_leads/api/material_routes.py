"""Concrete typed material HTTP routes; all authority and business rules remain in the domain."""
import json
from uuid import UUID
from urllib.parse import quote
from fastapi import Depends, Query, Request, Response
from verdantrock_material.models import MODELS, ProductWrite, ProjectWrite, TemplateWrite, FormulaWrite, TrialWrite, FolderWrite, PlanWrite, ResultWrite, FileMetadataWrite, FileUpload
from .auth import ApiError
from .contracts import Envelope


def install(app, *, require, ok, key_revision):
    current=Depends(require('read'))
    def invoke(name,*args,**kwargs):
        service=getattr(app.state,'material',None)
        if service is None:raise ApiError('material_unconfigured',503)
        try:
            result=getattr(service,name)(*args,**kwargs)
            if name!='download' and len(json.dumps(result,ensure_ascii=False,separators=(',',':')).encode('utf-8'))>448*1024:raise ValueError('response_scope_too_large')
            return result
        except ValueError as error:
            code=str(error)
            if code=='not_found':status=404
            elif code in {'revision_conflict','idempotency_conflict'}:status=409
            elif code.endswith('_unavailable'):status=503
            elif 'forbidden' in code:status=403
            else:status=422
            raise ApiError(code,status) from error

    def result(request,response,row):
        if row and 'revision' in row:response.headers['ETag']='"'+row['revision']+'"'
        return ok(request,row)

    @app.get('/v1/material/schema',response_model=Envelope[dict])
    def schema(request:Request,principal=current):
        invoke('_role',principal)
        return ok(request,dict(models={model.__name__:model.model_json_schema() for model in [*MODELS.values(),FileUpload]},kinds=list(MODELS),disabled=['delete','legacy_doc_xls','scientific_conclusions'],max_file_bytes=5*1024*1024))

    @app.get('/v1/material/employees',response_model=Envelope[dict])
    def employees(request:Request,principal=current):return ok(request,invoke('employees',principal))

    @app.get('/v1/material/stats',response_model=Envelope[dict])
    def stats(request:Request,principal=current):return ok(request,invoke('stats',principal))

    @app.get('/v1/material/operations/{operation_id}',response_model=Envelope[dict])
    def operation(operation_id:UUID,request:Request,principal=current):
        row=invoke('operation',principal,str(operation_id))
        if row is None:raise ApiError('not_found',404)
        return ok(request,row)

    @app.get('/v1/material/products',response_model=Envelope[dict])
    def product_list(request:Request,product_id:UUID|None=None,project_id:UUID|None=None,text:str=Query(default='',max_length=300),offset:int=Query(default=0,ge=0,le=10000),limit:int=Query(default=50,ge=1,le=100),principal=current):
        return ok(request,invoke('list',principal,'product',product_id=product_id,project_id=project_id,text=text,offset=offset,limit=limit))

    @app.post('/v1/material/products',response_model=Envelope[dict],status_code=201)
    def product_create(body:ProductWrite,request:Request,response:Response,principal=current):
        key,_=key_revision(request,needs_revision=False)
        return result(request,response,invoke('write',principal,key,'product',body))

    @app.get('/v1/material/products/{id}',response_model=Envelope[dict])
    def product_detail(id:UUID,request:Request,response:Response,principal=current):return result(request,response,invoke('get',principal,'product',str(id)))

    @app.put('/v1/material/products/{id}',response_model=Envelope[dict])
    def product_update(id:UUID,body:ProductWrite,request:Request,response:Response,principal=current):
        key,revision=key_revision(request)
        return result(request,response,invoke('write',principal,key,'product',body,str(id),revision))

    @app.get('/v1/material/products/{id}/history',response_model=Envelope[dict])
    def product_history(id:UUID,request:Request,offset:int=Query(default=0,ge=0,le=10000),limit:int=Query(default=50,ge=1,le=100),principal=current):
        return ok(request,invoke('history',principal,'product',str(id),offset,limit))

    @app.delete('/v1/material/products/{id}',response_model=Envelope[dict])
    def product_delete(id:UUID,request:Request,principal=current):
        invoke('_role',principal,True)
        raise ApiError('material_delete_disabled',403)

    @app.get('/v1/material/projects',response_model=Envelope[dict])
    def project_list(request:Request,product_id:UUID|None=None,project_id:UUID|None=None,text:str=Query(default='',max_length=300),offset:int=Query(default=0,ge=0,le=10000),limit:int=Query(default=50,ge=1,le=100),principal=current):
        return ok(request,invoke('list',principal,'project',product_id=product_id,project_id=project_id,text=text,offset=offset,limit=limit))

    @app.post('/v1/material/projects',response_model=Envelope[dict],status_code=201)
    def project_create(body:ProjectWrite,request:Request,response:Response,principal=current):
        key,_=key_revision(request,needs_revision=False)
        return result(request,response,invoke('write',principal,key,'project',body))

    @app.get('/v1/material/projects/{id}',response_model=Envelope[dict])
    def project_detail(id:UUID,request:Request,response:Response,principal=current):return result(request,response,invoke('get',principal,'project',str(id)))

    @app.put('/v1/material/projects/{id}',response_model=Envelope[dict])
    def project_update(id:UUID,body:ProjectWrite,request:Request,response:Response,principal=current):
        key,revision=key_revision(request)
        return result(request,response,invoke('write',principal,key,'project',body,str(id),revision))

    @app.get('/v1/material/projects/{id}/history',response_model=Envelope[dict])
    def project_history(id:UUID,request:Request,offset:int=Query(default=0,ge=0,le=10000),limit:int=Query(default=50,ge=1,le=100),principal=current):
        return ok(request,invoke('history',principal,'project',str(id),offset,limit))

    @app.delete('/v1/material/projects/{id}',response_model=Envelope[dict])
    def project_delete(id:UUID,request:Request,principal=current):
        invoke('_role',principal,True)
        raise ApiError('material_delete_disabled',403)

    @app.get('/v1/material/templates',response_model=Envelope[dict])
    def template_list(request:Request,product_id:UUID|None=None,project_id:UUID|None=None,text:str=Query(default='',max_length=300),offset:int=Query(default=0,ge=0,le=10000),limit:int=Query(default=50,ge=1,le=100),principal=current):
        return ok(request,invoke('list',principal,'template',product_id=product_id,project_id=project_id,text=text,offset=offset,limit=limit))

    @app.post('/v1/material/templates',response_model=Envelope[dict],status_code=201)
    def template_create(body:TemplateWrite,request:Request,response:Response,principal=current):
        key,_=key_revision(request,needs_revision=False)
        return result(request,response,invoke('write',principal,key,'template',body))

    @app.get('/v1/material/templates/{id}',response_model=Envelope[dict])
    def template_detail(id:UUID,request:Request,response:Response,principal=current):return result(request,response,invoke('get',principal,'template',str(id)))

    @app.put('/v1/material/templates/{id}',response_model=Envelope[dict])
    def template_update(id:UUID,body:TemplateWrite,request:Request,response:Response,principal=current):
        key,revision=key_revision(request)
        return result(request,response,invoke('write',principal,key,'template',body,str(id),revision))

    @app.get('/v1/material/templates/{id}/history',response_model=Envelope[dict])
    def template_history(id:UUID,request:Request,offset:int=Query(default=0,ge=0,le=10000),limit:int=Query(default=50,ge=1,le=100),principal=current):
        return ok(request,invoke('history',principal,'template',str(id),offset,limit))

    @app.delete('/v1/material/templates/{id}',response_model=Envelope[dict])
    def template_delete(id:UUID,request:Request,principal=current):
        invoke('_role',principal,True)
        raise ApiError('material_delete_disabled',403)

    @app.get('/v1/material/formulas',response_model=Envelope[dict])
    def formula_list(request:Request,product_id:UUID|None=None,project_id:UUID|None=None,text:str=Query(default='',max_length=300),offset:int=Query(default=0,ge=0,le=10000),limit:int=Query(default=50,ge=1,le=100),principal=current):
        return ok(request,invoke('list',principal,'formula',product_id=product_id,project_id=project_id,text=text,offset=offset,limit=limit))

    @app.post('/v1/material/formulas',response_model=Envelope[dict],status_code=201)
    def formula_create(body:FormulaWrite,request:Request,response:Response,principal=current):
        key,_=key_revision(request,needs_revision=False)
        return result(request,response,invoke('write',principal,key,'formula',body))

    @app.get('/v1/material/formulas/{id}',response_model=Envelope[dict])
    def formula_detail(id:UUID,request:Request,response:Response,principal=current):return result(request,response,invoke('get',principal,'formula',str(id)))

    @app.put('/v1/material/formulas/{id}',response_model=Envelope[dict])
    def formula_update(id:UUID,body:FormulaWrite,request:Request,response:Response,principal=current):
        key,revision=key_revision(request)
        return result(request,response,invoke('write',principal,key,'formula',body,str(id),revision))

    @app.get('/v1/material/formulas/{id}/history',response_model=Envelope[dict])
    def formula_history(id:UUID,request:Request,offset:int=Query(default=0,ge=0,le=10000),limit:int=Query(default=50,ge=1,le=100),principal=current):
        return ok(request,invoke('history',principal,'formula',str(id),offset,limit))

    @app.delete('/v1/material/formulas/{id}',response_model=Envelope[dict])
    def formula_delete(id:UUID,request:Request,principal=current):
        invoke('_role',principal,True)
        raise ApiError('material_delete_disabled',403)

    @app.get('/v1/material/trials',response_model=Envelope[dict])
    def trial_list(request:Request,product_id:UUID|None=None,project_id:UUID|None=None,text:str=Query(default='',max_length=300),offset:int=Query(default=0,ge=0,le=10000),limit:int=Query(default=50,ge=1,le=100),principal=current):
        return ok(request,invoke('list',principal,'trial',product_id=product_id,project_id=project_id,text=text,offset=offset,limit=limit))

    @app.post('/v1/material/trials',response_model=Envelope[dict],status_code=201)
    def trial_create(body:TrialWrite,request:Request,response:Response,principal=current):
        key,_=key_revision(request,needs_revision=False)
        return result(request,response,invoke('write',principal,key,'trial',body))

    @app.get('/v1/material/trials/{id}',response_model=Envelope[dict])
    def trial_detail(id:UUID,request:Request,response:Response,principal=current):return result(request,response,invoke('get',principal,'trial',str(id)))

    @app.put('/v1/material/trials/{id}',response_model=Envelope[dict])
    def trial_update(id:UUID,body:TrialWrite,request:Request,response:Response,principal=current):
        key,revision=key_revision(request)
        return result(request,response,invoke('write',principal,key,'trial',body,str(id),revision))

    @app.get('/v1/material/trials/{id}/history',response_model=Envelope[dict])
    def trial_history(id:UUID,request:Request,offset:int=Query(default=0,ge=0,le=10000),limit:int=Query(default=50,ge=1,le=100),principal=current):
        return ok(request,invoke('history',principal,'trial',str(id),offset,limit))

    @app.delete('/v1/material/trials/{id}',response_model=Envelope[dict])
    def trial_delete(id:UUID,request:Request,principal=current):
        invoke('_role',principal,True)
        raise ApiError('material_delete_disabled',403)

    @app.get('/v1/material/folders',response_model=Envelope[dict])
    def folder_list(request:Request,product_id:UUID|None=None,project_id:UUID|None=None,text:str=Query(default='',max_length=300),offset:int=Query(default=0,ge=0,le=10000),limit:int=Query(default=50,ge=1,le=100),principal=current):
        return ok(request,invoke('list',principal,'folder',product_id=product_id,project_id=project_id,text=text,offset=offset,limit=limit))

    @app.post('/v1/material/folders',response_model=Envelope[dict],status_code=201)
    def folder_create(body:FolderWrite,request:Request,response:Response,principal=current):
        key,_=key_revision(request,needs_revision=False)
        return result(request,response,invoke('write',principal,key,'folder',body))

    @app.get('/v1/material/folders/{id}',response_model=Envelope[dict])
    def folder_detail(id:UUID,request:Request,response:Response,principal=current):return result(request,response,invoke('get',principal,'folder',str(id)))

    @app.put('/v1/material/folders/{id}',response_model=Envelope[dict])
    def folder_update(id:UUID,body:FolderWrite,request:Request,response:Response,principal=current):
        key,revision=key_revision(request)
        return result(request,response,invoke('write',principal,key,'folder',body,str(id),revision))

    @app.get('/v1/material/folders/{id}/history',response_model=Envelope[dict])
    def folder_history(id:UUID,request:Request,offset:int=Query(default=0,ge=0,le=10000),limit:int=Query(default=50,ge=1,le=100),principal=current):
        return ok(request,invoke('history',principal,'folder',str(id),offset,limit))

    @app.delete('/v1/material/folders/{id}',response_model=Envelope[dict])
    def folder_delete(id:UUID,request:Request,principal=current):
        invoke('_role',principal,True)
        raise ApiError('material_delete_disabled',403)

    @app.get('/v1/material/plans',response_model=Envelope[dict])
    def plan_list(request:Request,product_id:UUID|None=None,project_id:UUID|None=None,text:str=Query(default='',max_length=300),offset:int=Query(default=0,ge=0,le=10000),limit:int=Query(default=50,ge=1,le=100),principal=current):
        return ok(request,invoke('list',principal,'plan',product_id=product_id,project_id=project_id,text=text,offset=offset,limit=limit))

    @app.post('/v1/material/plans',response_model=Envelope[dict],status_code=201)
    def plan_create(body:PlanWrite,request:Request,response:Response,principal=current):
        key,_=key_revision(request,needs_revision=False)
        return result(request,response,invoke('write',principal,key,'plan',body))

    @app.get('/v1/material/plans/{id}',response_model=Envelope[dict])
    def plan_detail(id:UUID,request:Request,response:Response,principal=current):return result(request,response,invoke('get',principal,'plan',str(id)))

    @app.put('/v1/material/plans/{id}',response_model=Envelope[dict])
    def plan_update(id:UUID,body:PlanWrite,request:Request,response:Response,principal=current):
        key,revision=key_revision(request)
        return result(request,response,invoke('write',principal,key,'plan',body,str(id),revision))

    @app.get('/v1/material/plans/{id}/history',response_model=Envelope[dict])
    def plan_history(id:UUID,request:Request,offset:int=Query(default=0,ge=0,le=10000),limit:int=Query(default=50,ge=1,le=100),principal=current):
        return ok(request,invoke('history',principal,'plan',str(id),offset,limit))

    @app.delete('/v1/material/plans/{id}',response_model=Envelope[dict])
    def plan_delete(id:UUID,request:Request,principal=current):
        invoke('_role',principal,True)
        raise ApiError('material_delete_disabled',403)

    @app.get('/v1/material/results',response_model=Envelope[dict])
    def result_list(request:Request,product_id:UUID|None=None,project_id:UUID|None=None,text:str=Query(default='',max_length=300),offset:int=Query(default=0,ge=0,le=10000),limit:int=Query(default=50,ge=1,le=100),principal=current):
        return ok(request,invoke('list',principal,'result',product_id=product_id,project_id=project_id,text=text,offset=offset,limit=limit))

    @app.post('/v1/material/results',response_model=Envelope[dict],status_code=201)
    def result_create(body:ResultWrite,request:Request,response:Response,principal=current):
        key,_=key_revision(request,needs_revision=False)
        return result(request,response,invoke('write',principal,key,'result',body))

    @app.get('/v1/material/results/{id}',response_model=Envelope[dict])
    def result_detail(id:UUID,request:Request,response:Response,principal=current):return result(request,response,invoke('get',principal,'result',str(id)))

    @app.put('/v1/material/results/{id}',response_model=Envelope[dict])
    def result_update(id:UUID,body:ResultWrite,request:Request,response:Response,principal=current):
        key,revision=key_revision(request)
        return result(request,response,invoke('write',principal,key,'result',body,str(id),revision))

    @app.get('/v1/material/results/{id}/history',response_model=Envelope[dict])
    def result_history(id:UUID,request:Request,offset:int=Query(default=0,ge=0,le=10000),limit:int=Query(default=50,ge=1,le=100),principal=current):
        return ok(request,invoke('history',principal,'result',str(id),offset,limit))

    @app.delete('/v1/material/results/{id}',response_model=Envelope[dict])
    def result_delete(id:UUID,request:Request,principal=current):
        invoke('_role',principal,True)
        raise ApiError('material_delete_disabled',403)

    @app.get('/v1/material/files',response_model=Envelope[dict])
    def file_list(request:Request,product_id:UUID|None=None,project_id:UUID|None=None,text:str=Query(default='',max_length=300),offset:int=Query(default=0,ge=0,le=10000),limit:int=Query(default=50,ge=1,le=100),principal=current):
        return ok(request,invoke('list',principal,'file',product_id=product_id,project_id=project_id,text=text,offset=offset,limit=limit))

    @app.post('/v1/material/files',response_model=Envelope[dict],status_code=201)
    def file_create(body:FileUpload,request:Request,response:Response,principal=current):
        key,_=key_revision(request,needs_revision=False)
        return result(request,response,invoke('write',principal,key,'file',body))

    @app.get('/v1/material/files/{id}',response_model=Envelope[dict])
    def file_detail(id:UUID,request:Request,response:Response,principal=current):return result(request,response,invoke('get',principal,'file',str(id)))

    @app.put('/v1/material/files/{id}',response_model=Envelope[dict])
    def file_update(id:UUID,body:FileMetadataWrite,request:Request,response:Response,principal=current):
        key,revision=key_revision(request)
        return result(request,response,invoke('write',principal,key,'file',body,str(id),revision))

    @app.get('/v1/material/files/{id}/history',response_model=Envelope[dict])
    def file_history(id:UUID,request:Request,offset:int=Query(default=0,ge=0,le=10000),limit:int=Query(default=50,ge=1,le=100),principal=current):
        return ok(request,invoke('history',principal,'file',str(id),offset,limit))

    @app.delete('/v1/material/files/{id}',response_model=Envelope[dict])
    def file_delete(id:UUID,request:Request,principal=current):
        invoke('_role',principal,True)
        raise ApiError('material_delete_disabled',403)

    @app.post('/v1/material/files/{id}/versions',response_model=Envelope[dict],status_code=201)
    def file_version(id:UUID,body:FileUpload,request:Request,response:Response,principal=current):
        key,revision=key_revision(request)
        return result(request,response,invoke('upload_version',principal,key,str(id),revision,body))

    @app.get('/v1/material/files/{id}/download')
    def file_download(id:UUID,request:Request,revision:UUID,principal=current):
        key,_=key_revision(request,needs_revision=False)
        row=invoke('download',principal,str(id),str(revision),key)
        extension=row['name'].rsplit('.',1)[1].lower()
        return Response(row['content'],media_type=row['media_type'],headers={
            'Content-Disposition':f'attachment; filename="material-{id}.{extension}"; filename*=UTF-8\'\''+quote(row['name'],safe=''),
            'X-Content-SHA256':row['sha256'],'X-Content-Revision':row['revision'],'X-File-Id':str(id),'X-Operation-Id':key,
            'ETag':'"'+row['revision']+'"','X-Content-Type-Options':'nosniff','Cache-Control':'no-store'})
