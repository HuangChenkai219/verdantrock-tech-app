"""Independent cooperative worker. Built-in handlers never invoke real Providers."""
from dataclasses import dataclass
from datetime import datetime,timezone
from pathlib import Path
import threading
import time
from uuid import uuid4

from ..lead_collection.contracts import LeadQuery,fingerprint
from ..lead_collection.service import LeadCollectionService
from ..lead_collection.router import CountrySourceRouter
from .contracts import TaskSpec,WorkerError


@dataclass
class ResultEnvelope:
    status:str
    processed_records:int
    synthetic:bool=True
    error_code:str|None=None


class ExecutionContext:
    def __init__(self,service,run,stop_event=None):
        self.service=service;self.run=run;self.execution_id=run['execution_id'];self.token=run['lease_token']
        self.stop=stop_event or threading.Event()

    def check(self):
        self.service.check(self.execution_id,self.token)
        if self.stop.is_set():raise WorkerError('interrupted')

    def delay(self,seconds):
        until=time.monotonic()+seconds
        while time.monotonic()<until:
            self.check();self.stop.wait(min(.1,max(0,until-time.monotonic())))
        self.check()

    def lock_version(self,version):
        self.check();self.service.lock_version(self.execution_id,self.token,version)

    def reserve_request(self,operation,cost):
        self.check()
        ledger=self.service.ledger(self.execution_id,self.token)
        return ledger.reserve(self.run['spec']['provider'],self.execution_id,operation,'offline_simulation',cost,
            self.service.request_limits(self.execution_id))


class Worker:
    def __init__(self,service,*,worker_id=None,lease_seconds=15,heartbeat_seconds=2,stop_event=None,before_poll=None):
        if not 0<heartbeat_seconds<lease_seconds:raise WorkerError('invalid_input')
        self.service=service;self.worker_id=worker_id or str(uuid4());self.lease_seconds=lease_seconds
        self.heartbeat_seconds=heartbeat_seconds;self.stop=stop_event or threading.Event()
        self.before_poll=before_poll

    def run_once(self, *, execution_id=None, resume_observed=False):
        from .acra_pilot import FilteredDownloadTransport
        adapter=getattr(getattr(self.service,'provider_registry',None),'adapter',None)
        transport=getattr(adapter,'transport',None)
        if (type(transport) is FilteredDownloadTransport or getattr(adapter,'observed_pilot',None)
                or getattr(adapter, 'requires_directed_execution', False)
                or resume_observed) and execution_id is None:
            raise WorkerError('real_network_disabled')
        if execution_id is None:
            self.service.recover()
            run=self.service.claim(self.worker_id,lease_seconds=self.lease_seconds)
        else:
            if self.stop.is_set():return False
            options={'resume_observed':True} if resume_observed else {}
            run=self.service.claim(self.worker_id,lease_seconds=self.lease_seconds,execution_id=execution_id,**options)
        if not run:return False
        context=ExecutionContext(self.service,run,self.stop);done=threading.Event()
        context.resume_observed=resume_observed
        def beat():
            while not done.wait(self.heartbeat_seconds):
                try:self.service.heartbeat(run['execution_id'],run['lease_token'],lease_seconds=self.lease_seconds)
                except Exception:return  # Control-plane failure stops renewal; never print raw DB errors.
        heartbeat=threading.Thread(target=beat,daemon=True);heartbeat.start()
        try:
            result=self.execute(context)
            self.service.finish(run['execution_id'],run['lease_token'],result.status,result.error_code or 'completed')
        except WorkerError as e:
            try:
                if e.code=='interrupted':self.service.release(run['execution_id'],run['lease_token'])
                else:self.service.finish(run['execution_id'],run['lease_token'],
                    'needs_reconciliation' if e.code=='unsafe_resume' else 'paused' if e.code=='run_paused' else 'cancelled' if e.code=='cancelled' else 'waiting' if e.code in {'plan_paused','emergency_stopped','authorization_paused','rate_limit_busy'} else 'blocked' if e.code in {'source_rights','source_version_changed','scope_changed','authorization_expired','authorization_revoked','authorization_scope','configuration_changed','price_unapproved','request_budget','cost_budget','concurrency_budget'} else 'failed',e.code)
            except WorkerError:pass  # A fenced/expired owner cannot finalize another worker's run.
        except Exception:
            try:self.service.finish(run['execution_id'],run['lease_token'],'failed','handler_failed')
            except WorkerError:pass
        finally:
            done.set();heartbeat.join(timeout=self.heartbeat_seconds+1)
        return True

    def execute(self,context):
        spec=TaskSpec.model_validate(context.run['spec']);context.check()
        if self.service.execution_fence is not None:
            outcome=self.service.execution_fence.execute(context)
            return ResultEnvelope('completed',0) if outcome=='success' else ResultEnvelope('failed',0,error_code='provider_error')
        if spec.handler in {'provider','offline_compiled'}:
            self.service._provider_gate(spec)
            return self.service.provider_registry.adapter.execute(context)
        if spec.handler=='local_query':
            # Read-only existing application facade; no Provider, exports or review writes.
            app=LeadCollectionService(Path(spec.source_database),Path(spec.osm_database))
            preview=CountrySourceRouter('config',Path(spec.source_database)).plan(spec.scope,limits=spec.limits)
            if not any(t.provider=='sg_acra' and t.local_read_ready for t in preview.tasks):raise WorkerError('source_rights')
            old=context.run['checkpoint'] or {}; offset=old.get('offset',0);count=old.get('observed_count',0)
            if old.get('step')==1:return ResultEnvelope('completed',count)
            pages=[app.query(LeadQuery(country_code=spec.scope.country_code,provider='sg_acra',industry=industry,
                limit=min(100,spec.limits.max_records))) for industry in spec.scope.industries]
            selected=sorted({r.id:r for p in pages for r in p.items}.values(),key=lambda r:r.id)
            partial=any(p.partial or p.next_offset is not None for p in pages) or len(selected)>spec.limits.max_records
            selected=selected[:spec.limits.max_records]
            version=fingerprint({'objects':[(r.id,r.revision,r.source_version) for r in selected]})
            context.lock_version(version);context.check()
            if not partial and self.service.prior_version(context.run['plan_id'],context.run['scope_hash'],context.execution_id)==version:
                return ResultEnvelope('skip_unchanged',0,synthetic=False)
            self.service.commit_step(context.execution_id,context.token,'local-observation',
                {'step':1,'offset':len(selected),'observed_count':len(selected)},len(selected))
            return ResultEnvelope('partial' if partial else 'completed',len(selected),synthetic=False)
        context.lock_version('fixture-v1')
        first=(context.run['checkpoint'] or {}).get('step',0)
        for step in range(first+1,spec.fixture_steps+1):
            context.delay(spec.step_delay_seconds)
            self.service.commit_step(context.execution_id,context.token,'one' if step==1 else 'step:'+str(step),{'step':step},1)
        return ResultEnvelope('completed',spec.fixture_steps)

    def serve(self,*,poll_seconds=.5,max_seconds=None):
        from .acra_pilot import FilteredDownloadTransport
        registry=getattr(self.service,'provider_registry',None)
        adapter=getattr(registry,'adapter',None)
        if (type(getattr(adapter,'transport',None)) is FilteredDownloadTransport
                or getattr(adapter,'requires_directed_execution',False)):
            raise WorkerError('real_network_disabled')
        if not .05<=poll_seconds<=60 or max_seconds is not None and max_seconds<=0:raise WorkerError('invalid_input')
        start=time.monotonic();executed=0
        while not self.stop.is_set() and (max_seconds is None or time.monotonic()-start<max_seconds):
            if self.before_poll is not None:self.before_poll()
            self.service.tick()
            if self.run_once():executed+=1
            else:self.stop.wait(poll_seconds)
        return {'worker_id':self.worker_id,'executed_runs':executed,'graceful_stop':True,
            'real_network_enabled':False,'elapsed_seconds':round(time.monotonic()-start,3)}
