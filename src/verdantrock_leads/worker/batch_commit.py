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
            with context.service.store.connect(True) as authority:
                def guard():context.service._checked(authority,context.execution_id,context.token)
                receipt=target.persist(batch,execution_id=context.execution_id,plan_id=context.run['plan_id'],
                    actor='worker:'+context.run['authorization_id'],countries=[context.run['spec']['scope']['country_code']],guard=guard)
        except ValueError as exc:
            raise WorkerError('source_rights' if any(k in str(exc) for k in ['rights','country','real_retained']) else 'unsafe_resume') from None
        except Exception:raise WorkerError('unsafe_resume') from None
    if (not receipt['committed'] or receipt['plan_id']!=context.run['plan_id'] or receipt['content_hash']!=fingerprint(batch.model_dump(mode='json'))):raise WorkerError('unsafe_resume')
    context.check()
    context.service.commit_step(context.execution_id,context.token,prefix+'-complete',dict(step=1,observed_count=len(batch.records),offset=batch.scanned),len(batch.records))
    return receipt
