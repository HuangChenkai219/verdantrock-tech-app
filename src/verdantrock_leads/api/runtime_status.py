"""Fixed-path, read-only D4 process ownership and heartbeat projection.

API availability, process liveness, business task state and provider health are
independent. Nothing here launches, stops, signals or authorizes a process.
"""
from datetime import datetime, timezone
import json
import math
from pathlib import Path
from uuid import UUID

from fastapi import Depends, Request
from .contracts import Envelope
from ..worker.process_ownership import has_ancestor

ROOT=Path(__file__).resolve().parents[3]
KNOWN_SCRIPT=ROOT/'scripts/d4_workspaces.py'
HEARTBEAT_MAX_AGE=10


class _OwnershipInvalid(ValueError):pass


def _safe(path):
    path=Path(path).absolute()
    for part in (path,*path.parents):
        if part.is_symlink() or getattr(part,'is_junction',lambda:False)():raise _OwnershipInvalid()
    if path!=path.resolve():raise _OwnershipInvalid()
    if path.is_file() and path.stat().st_nlink!=1:raise _OwnershipInvalid()
    return path


def _uuid(value):
    if not isinstance(value,str) or str(UUID(value))!=value:raise _OwnershipInvalid()
    return value


def _pid(value):
    if type(value) is not int or not 0<value<2**32:raise _OwnershipInvalid()
    return value


def _matches(process,mode,identity,run_id):
    args=process.cmdline()
    if not isinstance(args,list) or not args:raise _OwnershipInvalid()
    prefix=2 if len(args)>1 and args[1]=='-B' else 1
    if len(args)!=prefix+6:raise _OwnershipInvalid()
    if (Path(args[prefix]).absolute()!=KNOWN_SCRIPT
        or args[prefix+1:]!=['--internal-'+mode,'--id',identity,'--run',run_id]
        or Path(process.cwd()).resolve()!=ROOT.resolve()):raise _OwnershipInvalid()


def process_status(settings):
    observed=datetime.now(timezone.utc)
    result=dict(state='unknown',reason='isolated_runtime_unconfigured',verified=False,run_id=None,
        observed_at=observed.isoformat(),heartbeat_age_seconds=None,heartbeat_fresh=False,
        supervisor_alive=None,api_alive=None,worker_alive=None,worker_mode='not_assessed',
        business_health='not_assessed',provider_health='not_checked',real_network_enabled=False)
    root=getattr(settings,'isolated_root',None)
    if getattr(settings,'mode',None)!='development' or root is None:return result
    try:
        root=_safe(root)
        if root.parent!=(ROOT/'data/test_tmp').absolute() or not root.name.startswith('d1_3_'):return result
        if not _safe(KNOWN_SCRIPT).is_file():return dict(result,reason='known_launcher_unavailable')
        identity=_uuid(root.name[5:]);path=_safe(root/'d4-run.json')
        if not path.is_file():return dict(result,reason='run_metadata_missing')
        if path.stat().st_size>65536:raise _OwnershipInvalid()
        run=json.loads(path.read_text(encoding='utf-8'))
        if not isinstance(run,dict):raise _OwnershipInvalid()
        run_id=_uuid(run['run_id']);pid=_pid(run['pid']);created=run['create_time']
        if type(created) not in (int,float) or not math.isfinite(created) or created<=0:raise _OwnershipInvalid()
        if run.get('state') not in {'starting','running','stopped'}:raise _OwnershipInvalid()
        result['run_id']=run_id
        try:import psutil
        except ImportError:return dict(result,reason='process_inspection_unavailable')
        supervisor=psutil.Process(pid)
        if not supervisor.is_running() or supervisor.status()==psutil.STATUS_ZOMBIE:
            return dict(result,reason='supervisor_not_running',supervisor_alive=False)
        if abs(supervisor.create_time()-created)>=.01:raise _OwnershipInvalid()
        _matches(supervisor,'supervise',identity,run_id)
        result['supervisor_alive']=True
        children=run.get('children')
        if run['state']=='starting' and (not isinstance(children,dict) or set(children)!={'api','worker'}):
            return dict(result,state='starting',reason='children_unverified')
        if not isinstance(children,dict) or set(children)!={'api','worker'}:raise _OwnershipInvalid()
        child_ids=[_pid(children[mode]) for mode in ('api','worker')]
        if len({pid,*child_ids})!=3:raise _OwnershipInvalid()
        for mode in ('api','worker'):
            child=psutil.Process(children[mode])
            if not child.is_running() or child.status()==psutil.STATUS_ZOMBIE:
                return dict(result,reason='child_not_running',**{mode+'_alive':False})
            if not created<=child.create_time()<=observed.timestamp()+2:raise _OwnershipInvalid()
            _matches(child,mode,identity,run_id)
            if not has_ancestor(child,pid,created):
                raise _OwnershipInvalid()
            result[mode+'_alive']=True
        if not supervisor.is_running() or abs(supervisor.create_time()-created)>=.01:raise _OwnershipInvalid()
        raw=run.get('heartbeat')
        if not isinstance(raw,str):return dict(result,reason='heartbeat_missing')
        heartbeat=datetime.fromisoformat(raw.replace('Z','+00:00'))
        if heartbeat.tzinfo is None:return dict(result,reason='heartbeat_invalid')
        age=(observed-heartbeat).total_seconds()
        if not math.isfinite(age) or age< -2:return dict(result,reason='heartbeat_invalid')
        result.update(verified=True,heartbeat_age_seconds=round(max(0,age),2),heartbeat_fresh=age<=HEARTBEAT_MAX_AGE)
        if run['state']!='running':return dict(result,state='unknown' if run['state']=='stopped' else 'starting',reason='recorded_'+run['state'])
        return dict(result,state='healthy' if result['heartbeat_fresh'] else 'stale',reason=None if result['heartbeat_fresh'] else 'heartbeat_stale')
    except _OwnershipInvalid:return dict(result,state='ownership_invalid',reason='process_ownership_invalid',verified=False)
    except (OSError,ValueError,TypeError,KeyError,AttributeError):return dict(result,state='unknown',reason='run_metadata_or_process_unavailable',verified=False)
    except Exception:return dict(result,state='unknown',reason='process_inspection_unavailable',verified=False)


def install(app,*,require,ok):
    @app.get('/v1/worker/process-status',response_model=Envelope[dict])
    def status(request:Request,principal=Depends(require('tasks_read'))):
        return ok(request,process_status(app.state.settings))
