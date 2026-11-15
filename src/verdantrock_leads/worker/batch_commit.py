"""Shared D7/D8 cross-store sequencing. No blind write after an old intent."""
from ..lead_collection.contracts import fingerprint
from .contracts import WorkerError


def commit_batch(context,batch,target,*,prefix):
    receipt=target.receipt(batch.provider,context.execution_id)
    if receipt is None:
        checkpoint=context.run.get('checkpoint') or {}
        if checkpoint and checkpoint.get('step')==0:raise WorkerError('unsafe_resume')
        context.service.commit_step(context.execution_id,context.token,prefix+'-intent',dict(step=0,offset=batch.scanned,observed_count=0),0)
        try:
            with context.service.store.queue_write('finish') as authority:
                def guard():context.service._checked(authority,context.execution_id,context.token)
                receipt=target.persist(batch,execution_id=context.execution_id,plan_id=context.run['plan_id'],
                    actor='worker:'+context.run['authorization_id'],countries=[context.run['spec']['scope']['country_code']],guard=guard)
        except ValueError as exc:
            raise WorkerError('source_rights' if any(k in str(exc) for k in ['rights','country','real_retained']) else 'unsafe_resume') from None
        except Exception:raise WorkerError('unsafe_resume') from None
    from ..lead_collection.business_ingress import BusinessIngress
    if type(target) is BusinessIngress:
        return recover_committed_batch(context,batch,target,prefix=prefix)
    if (not receipt['committed'] or receipt['plan_id']!=context.run['plan_id'] or receipt['content_hash']!=fingerprint(batch.model_dump(mode='json'))):raise WorkerError('unsafe_resume')
    context.check()
    context.service.commit_step(context.execution_id,context.token,prefix+'-complete',dict(step=1,observed_count=len(batch.records),offset=batch.scanned),len(batch.records))
    return receipt


def verify_committed_receipt(receipt,batch,*,execution_id,plan_id,source,source_version):
    version=getattr(source,'observation_id',source.snapshot_id)
    if (not receipt or receipt.get('committed') is not True
        or receipt.get('execution_id')!=execution_id or receipt.get('plan_id')!=plan_id
        or receipt.get('content_hash')!=fingerprint(batch.model_dump(mode='json'))
        or receipt.get('snapshot_id')!=source.snapshot_id or source_version!=version):
        raise WorkerError('unsafe_resume')
    for record in batch.records:source.verify(record)
    return receipt


def recover_committed_batch(context,batch,target,*,prefix):
    """Internal leased Worker operation, never target.persist or a new run/request."""
    from .management import _TransactionView
    import copy
    from contextlib import nullcontext
    service=context.service
    if prefix not in {'received-ingress','retained-ingress','test-ingress'}:raise WorkerError('invalid_input')
    with service.store.queue_write('checkpoint') as con:
        run=service._checked(con,context.execution_id,context.token)
        if run['external_pending']:raise WorkerError('unsafe_resume')
        admission=getattr(target.source,'admission_guard',None)
        with admission() if admission else nullcontext():
            receipt=verify_committed_receipt(target.receipt(batch.provider,context.execution_id),batch,
                execution_id=context.execution_id,plan_id=run['plan_id'],source=target.source,
                source_version=run['source_version'])
            view=copy.copy(service);view.store=_TransactionView(service.store,con)
            # A restored instance-bound method must use this transaction view too.
            method=view.commit_step
            if getattr(method,'__self__',None) is service:
                view.commit_step=method.__func__.__get__(view,type(view))
            view.commit_step(context.execution_id,context.token,prefix+'-complete',
                dict(step=1,observed_count=len(batch.records),offset=batch.scanned),len(batch.records))
    return receipt
