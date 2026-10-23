"""Saved configuration compilation, with no write or execution authority."""
from fastapi import Depends, Request
from uuid import UUID

from .auth import ApiError
from .contracts import Envelope
from ..lead_collection.router import CountrySourceRouter
from ..management.compilation import CompileRequest, ConfigurationCompiler


def install(app, *, require, ok):
    principal=Depends(require('approval_request'))

    @app.post('/v1/experience/compile',response_model=Envelope[dict])
    def compile_saved(body: CompileRequest,request: Request,actor=principal):
        if app.state.management is None:raise ApiError('management_unconfigured',503)
        router=CountrySourceRouter(app.state.settings.config_dir,app.state.settings.database)
        result=ConfigurationCompiler(app.state.management,router).compile(body,actor)
        return ok(request,result)

    @app.get('/v1/experience/compile-runs/{identity}',response_model=Envelope[dict])
    def compiled_run(identity:UUID,request:Request,actor=Depends(require('tasks_read'))):
        row=app.state.worker.run(str(identity))
        if row['spec']['scope']['country_code'] not in actor.countries:raise ApiError('scope_forbidden',403)
        return ok(request,app.state.worker.compiled_result(str(identity)))
