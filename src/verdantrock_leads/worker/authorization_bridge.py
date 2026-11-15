"""Atomic LOCAL authority commands. Only the inert M2.1 protocol is admitted.

This neither mints production grants nor claims atomicity with the management DB.
The existing worker_commands and StandingAuthorization/UsageLedger stay authoritative.
"""
import copy
import json
import re

from ..lead_collection.contracts import fingerprint
from .contracts import StandingAuthorization, TaskSpec, WorkerError
from .management import _TransactionView


def gate(service, spec):
    service._provider_gate(spec)
    version=service.provider_registry.adapter.permission_version
    with service.store.connect() as con:
        row=con.execute('SELECT * FROM worker_sources WHERE provider=?',(spec.provider,)).fetchone()
        if not row or not row['approved'] or row['license_version']!=version: raise WorkerError('source_rights')
    return version


def receipt(service, operation_id):
    with service.store.connect() as con:
        row=con.execute('SELECT result_json FROM worker_commands WHERE operation_id=?',(operation_id,)).fetchone()
        return json.loads(row[0]) if row else None


def command(service, *, operation_id, actor, action, plan_id, scope_hash, grant=None, authorization_id=None):
    if not re.fullmatch(r'[a-zA-Z0-9_-]{1,100}',operation_id) or action not in {'bind','revoke'}:
        raise WorkerError('invalid_input')
    plan=service.plan(plan_id);spec=TaskSpec.model_validate(plan['spec'])
    if grant is not None: grant=StandingAuthorization.model_validate(grant)
    if action=='bind':
        permission=gate(service,spec)
        if plan['scope_hash']!=scope_hash: raise WorkerError('authorization_scope')
    if action=='bind':
        grant=StandingAuthorization.model_validate(grant)
        if grant.scope_hash!=scope_hash or grant.authority_id!=service.authority_id or grant.license_version!=permission:
            raise WorkerError('authorization_scope')
        authorization_id=grant.authorization_id
    payload=dict(actor=actor,action=action,plan_id=plan_id,scope_hash=scope_hash,
        authorization_id=authorization_id,grant=grant.model_dump(mode='json') if grant else None)
    hashed=fingerprint(payload)
    with service.store.queue_write('configure') as con:
        old=con.execute('SELECT * FROM worker_commands WHERE operation_id=?',(operation_id,)).fetchone()
        if old:
            if old['payload_hash']!=hashed: raise WorkerError('operation_conflict')
            return json.loads(old['result_json'])
        view=copy.copy(service);view.store=_TransactionView(service.store,con)
        if action=='bind':
            previous=con.execute('SELECT revoked FROM worker_authorizations WHERE id=?',(authorization_id,)).fetchone()
            if previous and previous[0]: raise WorkerError('authorization_revoked')
            view.install_authorization(grant);view.bind_authorization(plan_id,authorization_id)
            view.set_enabled(plan_id,True)
        else:
            # Revocation remains allowed after source permission changes. No request
            # can start from this local operation; _checked handles in-flight work.
            if grant is not None:
                if grant.authorization_id!=authorization_id or grant.authority_id!=service.authority_id:
                    raise WorkerError('authorization_scope')
                view.install_authorization(grant)
            view.revoke_authorization(authorization_id)
        result=dict(plan_id=plan_id,authorization_id=authorization_id,synthetic=True,
            real_network_enabled=False,status='bound' if action=='bind' else 'revoked',
            authority_id=service.authority_id)
        con.execute('INSERT INTO worker_commands(operation_id,actor,command,target_id,payload_hash,result_json,created_at) VALUES(?,?,?,?,?,?,?)',
            (operation_id,actor,'m3_2_'+action,plan_id,hashed,json.dumps(result),service.clock().isoformat()))
        return result
