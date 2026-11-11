"""Fixed native-signed Owner transport. Renderer receives no signing/session key."""
import json

from fastapi import Request
from starlette.concurrency import run_in_threadpool

from .auth import ApiError
from .contracts import Envelope


def install(app, *, ok):
    @app.post('/v1/owner/control',response_model=Envelope[dict])
    async def owner_control(request: Request):
        runtime=app.state.owner_runtime
        if runtime is None: raise ApiError('owner_runtime_unconfigured',503)
        if request.headers.get('content-type','').split(';',1)[0].strip().lower()!='application/json':
            raise ApiError('invalid_input',422)
        parts=[];size=0
        async for chunk in request.stream():
            size+=len(chunk)
            if size>65536: raise ApiError('request_too_large',413)
            parts.append(chunk)
        raw=b''.join(parts)
        def pairs(items):
            result={}
            for key,value in items:
                if key in result: raise ValueError()
                result[key]=value
            return result
        try: body=json.loads(raw,object_pairs_hook=pairs)
        except (ValueError,UnicodeError): raise ApiError('invalid_input',422) from None
        authorization=request.headers.get('authorization','')
        bearer=authorization[7:] if authorization.startswith('Bearer ') else None
        signature=request.headers.get('x-owner-host-signature','')
        result=await run_in_threadpool(runtime.control,body,signature,raw,bearer)
        return ok(request,result)
