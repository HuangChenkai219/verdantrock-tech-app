"""Authenticated transport for fixed-source, country-attributed stored reads."""
from typing import Annotated
from fastapi import Depends,Query,Request
from .auth import ApiError
from .contracts import Envelope
from .source_diagnostics import Provider,SourceDiagnostics


def install(app,*,require,ok):
    def scoped(principal,country):
        if country not in principal.countries:raise ApiError('scope_forbidden',403)

    @app.get('/v1/experience/source-runs',response_model=Envelope[dict])
    def runs(request:Request,country_code:Annotated[str,Query(pattern='^[A-Z]{2}$')],provider:Provider,
             limit:Annotated[int,Query(ge=1,le=100)]=50,offset:Annotated[int,Query(ge=0,le=10000)]=0,
             principal=Depends(require('tasks_read'))):
        scoped(principal,country_code)
        return ok(request,SourceDiagnostics(app.state.settings).runs(country_code,provider,limit=limit,offset=offset))

    @app.get('/v1/experience/source-usage',response_model=Envelope[dict])
    def usage(request:Request,country_code:Annotated[str,Query(pattern='^[A-Z]{2}$')],provider:Provider,
              limit:Annotated[int,Query(ge=1,le=100)]=50,offset:Annotated[int,Query(ge=0,le=10000)]=0,
              principal=Depends(require('budget'))):
        scoped(principal,country_code)
        return ok(request,SourceDiagnostics(app.state.settings).usage(country_code,provider,limit=limit,offset=offset))
