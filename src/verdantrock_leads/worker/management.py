"""Reuse public M2 commands inside one transaction with a persistent replay receipt.

The transaction view delegates existing service methods to the owning connection.
No callbacks, arbitrary methods, SQL or authorization issuance are accepted.
"""
from contextlib import contextmanager
import copy
import json
import re

from ..lead_collection.contracts import fingerprint
from .contracts import TaskSpec, WorkerError
from .service import encoded, stamp


def management_revision(row: dict) -> str:
    """HTTP opaque precondition, separate from M2 integer definition revision."""
    keys = (('plan_id','revision','scope_hash','enabled','authorization_id') if 'execution_id' not in row
        else ('execution_id','status','cancel_requested','pause_requested','paused_at','checkpoint','receipt','error_code','source_version'))
    return fingerprint({k:row.get(k) for k in keys})


class _TransactionView:
    def __init__(self, store, connection):
        self.path, self.authority_id = store.path, store.authority_id
        self.connection = connection
        self.owner_store = store

    @contextmanager
    def connect(self, write=False):
        yield self.connection

    @contextmanager
    def queue_write(self,action):
        with self.queue_scope(self.connection,action):yield self.connection

    def queue_scope(self,connection,action):
        return self.owner_store.queue_scope(connection,action)


def execute(service, *, operation_id, actor, command, target_id=None, payload=None, expected_revision=None):
    if (not isinstance(operation_id,str) or not re.fullmatch(r'[a-zA-Z0-9_-]{1,100}',operation_id)
        or not isinstance(actor,str) or not re.fullmatch(r'[a-zA-Z0-9_-]{1,100}',actor)
        or command not in {'create','update','enable','pause','trigger','cancel','resume'}):
        raise WorkerError('invalid_input')
    payload = payload or {}
    digest = fingerprint(dict(actor=actor,command=command,target_id=target_id,payload=payload,
        expected_revision=expected_revision))
    with service.store.queue_write('control') as con:
        if con.execute('SELECT version_num FROM alembic_version').fetchone()[0] not in {'worker0002','worker0003','worker0004','worker0005'}:
            raise WorkerError('schema_version')  # No implicit migration of old M2 authorities.
        prior = con.execute('SELECT * FROM worker_commands WHERE operation_id=?',(operation_id,)).fetchone()
        if prior:
            if prior['payload_hash'] != digest:
                raise WorkerError('operation_conflict')
            return dict(result=json.loads(prior['result_json']),replayed=True)
        view = copy.copy(service)
        view.store = _TransactionView(service.store,con)
        if command != 'create':
            row = view.run(target_id) if command in {'cancel','resume'} else view.plan(target_id)
            if expected_revision != management_revision(row):
                raise WorkerError('revision_conflict')
        if command == 'create':
            result = view.create_plan(TaskSpec.model_validate(payload))
        elif command == 'update':
            result = view.update_plan(target_id,TaskSpec.model_validate(payload),expected_revision=row['revision'])
        elif command in {'enable','pause'}:
            result = view.set_enabled(target_id,command=='enable')
        elif command == 'trigger':
            result = view.trigger(target_id,operation_id)
        else:
            getattr(view,command)(target_id)
            result = view.run(target_id)
        con.execute('INSERT INTO worker_commands VALUES(?,?,?,?,?,?,?)',
            (operation_id,actor,command,target_id,digest,encoded(result),stamp(service.clock())))
        return dict(result=result,replayed=False)
