"""D26.6.3.3 subprocess probe. Only fresh .pytest-tmp synthetic authorities.

This is acceptance tooling, not a business recovery command. It never opens an
original workspace, creates an authority, modifies identity, or permits sockets.
"""
import json
import os
from pathlib import Path
import socket
import sys
import time
from contextlib import contextmanager
from datetime import datetime, timedelta

PROJECT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(PROJECT/'tests'))


def offline(*a,**kw):
    raise AssertionError('d26633_network_forbidden')


socket.socket.connect=offline
socket.socket.connect_ex=offline
socket.create_connection=offline


def emit(path,point,**facts):
    with path.open('a',encoding='utf-8') as stream:
        stream.write(json.dumps(dict(pid=os.getpid(),point=point,**facts))+'\n')
        stream.flush();os.fsync(stream.fileno())


def main(request_path):
    request_path=Path(request_path).resolve()
    assert request_path.is_relative_to(PROJECT/'.pytest-tmp')
    q=json.loads(request_path.read_text(encoding='utf-8'))
    assert q['safety']=='synthetic-only-d26633'
    root=Path(q['root']).resolve()
    assert root.is_relative_to(PROJECT/'.pytest-tmp')
    trace=request_path.with_suffix('.trace.jsonl')
    from verdantrock_leads.management.service import ManagementService
    from verdantrock_leads.worker.service import WorkerService
    from verdantrock_leads.worker.runtime import ExecutionContext
    from verdantrock_leads.worker.contracts import TaskSpec
    from verdantrock_leads.management.owner_runtime import OwnerRuntime,HostBinding
    now=[datetime.fromisoformat(q['clock'])]
    def clock():return now[0]
    def crash(point,**facts):
        emit(trace,point,exit_code=73,**facts)
        os._exit(73)  # deliberately skips finally/rollback/Worker finish
    if q['kind']=='owner':
        from verdantrock_leads.management.owner_business import OwnerBusiness
        from verdantrock_leads.api.auth import Principal
        m=ManagementService(root/'management.sqlite3',isolated_root=root)
        business=OwnerBusiness(m,config_dir=PROJECT/'config',pending_id=q['pending_id'])
        runtime=OwnerRuntime(m,HostBinding(b'z'*32,root,'a'*64,'b'*64),business,
            policy_document_sha256='c'*64,code_sha256='d'*64)
        business.runtime=runtime
        assert business._original()[1]['synthetic'] is True
        actor=Principal.model_validate(q['actor'])
        with m.connect() as con:m._actor(con,actor,admin=True)
        mode=q['mode']
        if mode=='management-before-commit':
            original=runtime._record
            def record(*args,**kwargs):
                result=original(*args,**kwargs)
                if args[4]=='worker_execution':crash('owner_runtime._record/before_m3_commit',operation_id=q['operation_id'])
                return result
            runtime._record=record
            runtime._apply(dict(action='worker_execution',operation_id=q['operation_id'],payload=q['payload']),actor)
        elif mode in {'before-worker','after-worker','after-bind','owner-journal'}:
            if mode in {'before-worker','after-worker'}:
                original=WorkerService.management_command
                def command(self,**kwargs):
                    if mode=='before-worker':crash('publication.reconcile/before_worker_command',operation_id=kwargs['operation_id'])
                    result=original(self,**kwargs)
                    crash('publication.reconcile/after_worker_command',operation_id=kwargs['operation_id'],plan_id=result['result']['plan_id'])
                WorkerService.management_command=command
            elif mode=='after-bind':
                original=WorkerService.publication_authority_command
                def authority(self,**kwargs):
                    result=original(self,**kwargs)
                    if kwargs['action']=='bind':crash('publication/after_worker_bind',operation_id=kwargs['operation_id'])
                    return result
                WorkerService.publication_authority_command=authority
            else:
                original=runtime._record
                def record(*args,**kwargs):
                    if args[4]=='execute_worker':crash('owner_runtime/before_final_journal',operation_id=q['operation_id'])
                    return original(*args,**kwargs)
                runtime._record=record
            runtime._apply(dict(action='execute_worker',operation_id=q['operation_id'],payload=q['payload']),actor)
        else:
            from verdantrock_leads.worker import batch_commit
            worker=WorkerService(root/'worker.sqlite3',provider_registry=business.worker_registry(),clock=clock)
            if mode=='claim':
                until=time.monotonic()+40
                while not request_path.with_suffix('.go').exists():
                    if time.monotonic()>until:raise AssertionError('claim_barrier_timeout')
                    time.sleep(.01)
                run=worker.claim('probe-'+str(os.getpid()),lease_seconds=30)
                emit(trace,'claim',run_id=run['execution_id'] if run else None)
                return
            if mode.startswith('target-'):
                run=worker.claim('crash-probe',lease_seconds=5)
                assert run and run['execution_id']==q['run_id']
                context=ExecutionContext(worker,run);adapter=worker.provider_registry.adapter
                spec=TaskSpec.model_validate(run['spec']);batch=adapter.batch(spec)
                context.lock_version(adapter.source.observation_id)
                original=adapter.ingress.persist
                def persist(*args,**kwargs):
                    if mode in {'target-after-record','target-before-commit'}:
                        wanted='after_record' if mode=='target-after-record' else 'before_commit'
                        kwargs['failpoint']=lambda point:crash('business_ingress/'+point,run_id=context.execution_id) if point==wanted else None
                    return original(*args,**kwargs)
                adapter.ingress.persist=persist
                if mode=='target-after-commit':
                    batch_commit.recover_committed_batch=lambda *a,**kw:crash('batch_commit/target_committed_before_worker_step',run_id=context.execution_id)
                elif mode=='target-step-uncommitted':
                    original_event=worker._event
                    def event(con,identity,code):
                        original_event(con,identity,code)
                        if code=='checkpoint' and con.execute("SELECT 1 FROM worker_steps WHERE run_id=? AND step_key='received-ingress-complete'",(identity,)).fetchone():
                            crash('worker.commit_step/before_worker_commit',run_id=identity)
                    worker._event=event
                batch_commit.commit_batch(context,batch,adapter.ingress,prefix='received-ingress')
                crash('batch_commit/after_worker_step_before_finish',run_id=context.execution_id)
            if mode in {'repair','repair-barrier'}:
                run=json.loads(sys.stdin.read())
                assert run['execution_id']==q['run_id']
                context=ExecutionContext(worker,run);adapter=worker.provider_registry.adapter
                batch=adapter.batch(TaskSpec.model_validate(run['spec']))
                def no_persist(*a,**kw):raise AssertionError('repeat_target_persist_forbidden')
                adapter.ingress.persist=no_persist
                if mode=='repair-barrier':
                    admission=adapter.source.admission_guard
                    @contextmanager
                    def barrier():
                        emit(trace,'worker_locked_before_management_admission',run_id=context.execution_id)
                        gate=request_path.with_suffix('.go')
                        until=time.monotonic()+40
                        while not gate.exists():
                            if time.monotonic()>until:raise AssertionError('barrier_timeout')
                            time.sleep(.01)
                        change=json.loads(gate.read_text())
                        now[0]+=timedelta(seconds=change.get('advance_seconds',0))
                        with admission():yield
                    adapter.source.admission_guard=barrier
                try:
                    receipt=batch_commit.recover_committed_batch(context,batch,adapter.ingress,prefix='received-ingress')
                except Exception as error:
                    emit(trace,'repair_blocked',code=getattr(error,'code',type(error).__name__),run_id=context.execution_id)
                    if not q.get('expect_block'):raise
                else:
                    assert not q.get('expect_block')
                    emit(trace,'repaired_original_step',run_id=receipt['execution_id'],plan_id=receipt['plan_id'],content_hash=receipt['content_hash'])
                return
    else:
        assert q['kind']=='fence'
        assert q['manifest']['synthetic'] is True
        # Reopen the existing synthetic harness; never call Harness.__init__.
        from test_d26_2_standing import Harness
        from verdantrock_leads.worker.execution_fence import ExecutionFence,FixtureRoute,SyntheticTransport
        harness=Harness.__new__(Harness);harness.path=root/'management';harness.now=now[0]
        harness.host=HostBinding(b'x'*32,harness.path,'a'*64,'b'*64)
        harness.manifest=q['manifest']
        harness.service=ManagementService(harness.path/'management.db',isolated_root=harness.path)
        harness.runtime=harness.open_runtime()
        worker=WorkerService(root/'worker.sqlite3',clock=clock)
        transport=SyntheticTransport();fence=ExecutionFence(worker,harness.runtime,FixtureRoute(**q['route']),transport)
        original_claim=json.loads(sys.stdin.read())
        assert original_claim['execution_id']==q['run_id']
        context=ExecutionContext(worker,original_claim)
        if q['mode']=='reserved':
            original=fence.ledger.transition
            def transition(*args,**kwargs):
                crash('fence.prepare/reserved_commit_before_send_intent',usage_id=args[0],operation_id=kwargs['operation_id'])
            fence.ledger.transition=transition
        ticket=fence.prepare(context)
        if q['mode']=='intent':crash('fence.prepare/send_intent_committed',usage_id=ticket.usage_id,operation_id=ticket.operation_id)
        if q['mode']=='handoff-uncommitted':
            original=transport.handoff
            def handoff(ticket):
                handle=original(ticket)
                crash('synthetic_transport/after_handoff_before_worker_commit',usage_id=ticket.usage_id,operation_id=ticket.operation_id,handoffs=transport.count)
            transport.handoff=handoff
        handle=fence.handoff(context,ticket)
        if q['mode']=='handed-off':crash('fence.handoff/committed_before_response',usage_id=ticket.usage_id,operation_id=ticket.operation_id,handoffs=transport.count)
        fence.complete(context.execution_id,handle)
        crash('fence.complete/confirmed_before_worker_finish',usage_id=ticket.usage_id,operation_id=ticket.operation_id,handoffs=transport.count)
    raise AssertionError('fault_probe_did_not_reach_boundary')


if __name__=='__main__':main(sys.argv[1])
