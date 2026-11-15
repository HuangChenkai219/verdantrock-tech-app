"""Versioned compatibility fence, not protection against malicious file owners."""
from contextlib import contextmanager
from datetime import datetime, timezone
import hashlib
import json
import re
import sqlite3
from .contracts import WorkerError

VERSION='queue_guard.v1'
REGISTRY_SQL='CREATE TABLE worker_queue_guard(version TEXT PRIMARY KEY,definition_sha256 TEXT NOT NULL)'
TABLES=frozenset(('alembic_version worker_meta worker_plans worker_runs worker_events worker_steps '
 'worker_authorizations worker_sources worker_commands worker_control_audit worker_emergency '
 'worker_collection_grants worker_collection_tasks worker_collection_children worker_collection_commands '
 'worker_collection_audit worker_collection_reservations worker_provider_runs worker_provider_calls '
 'worker_execution_plans worker_execution_refs worker_execution_price_holds worker_queue_guard').split())
SCOPES={
 'install':{'worker_meta','worker_queue_guard','worker_events'},
 'configure':{'worker_meta','worker_sources','worker_authorizations','worker_plans','worker_events',
              'worker_execution_plans','worker_execution_price_holds','worker_commands'},
 'dispatch':{'worker_meta','worker_plans','worker_runs','worker_events','worker_collection_audit'},
 'claim':{'worker_runs','worker_plans','worker_events'},
 'checkpoint':{'worker_runs','worker_steps','worker_events'},
 'finish':{'worker_execution_refs','worker_runs','worker_plans','worker_steps','worker_events'},
 'control':{'worker_runs','worker_plans','worker_events','worker_emergency','worker_control_audit',
            'worker_commands','worker_collection_commands','worker_collection_audit'},
 'recover':{'worker_execution_refs','worker_plans','worker_runs','worker_events'},
 'collection':{'worker_meta','worker_plans','worker_runs','worker_authorizations','worker_events',
               'worker_steps','worker_emergency','worker_control_audit','worker_commands',
               'worker_collection_grants','worker_collection_tasks','worker_collection_children',
               'worker_collection_commands','worker_collection_audit','worker_collection_reservations'},
 'request':{'worker_meta','worker_plans','worker_execution_price_holds','worker_runs','worker_steps','worker_events','worker_execution_refs',
            'worker_provider_runs','worker_provider_calls'},
}

class QueueConnection(sqlite3.Connection):
    def commit(self):
        self.queue_scopes.clear()
        return super().commit()

    def rollback(self):
        self.queue_scopes.clear()
        return super().rollback()


def transaction_authorizer(con,code,first,second,database,origin):
    if code in {sqlite3.SQLITE_TRANSACTION,sqlite3.SQLITE_SAVEPOINT} and first=='BEGIN' and not con.in_transaction:
        con.queue_scopes.clear()  # includes a transaction ended by OR ROLLBACK
    if code==sqlite3.SQLITE_TRANSACTION and first in {'COMMIT','ROLLBACK'} and con.queue_scopes:
        return sqlite3.SQLITE_DENY
    return sqlite3.SQLITE_OK


def permission(con,table,verb):
    if not con.in_transaction or verb=='DELETE':return 0
    # Append-only evidence and receipts are never updated through queue scopes.
    if table in {'worker_events','worker_control_audit','worker_collection_audit','worker_queue_guard'} and verb!='INSERT':return 0
    return int(any(table in SCOPES[action] for action,_ in con.queue_scopes))


@contextmanager
def scope(con,owner,action):
    if action not in SCOPES or not isinstance(con,QueueConnection) or con.queue_owner!=str(owner) or not con.in_transaction:
        raise WorkerError('queue_write_scope_required')
    token=object()
    con.set_authorizer(con.queue_authorizer)  # invalidate cached transaction-control SQL
    con.queue_scopes.append((action,token))
    try:yield con
    finally:
        con.queue_scopes[:]=[item for item in con.queue_scopes if item[1] is not token]
        con.set_authorizer(con.queue_authorizer)


def definition(table,verb):
    return (f'CREATE TRIGGER queue_v1_{table}_{verb.lower()} BEFORE {verb} ON {table} '
            f"WHEN d2662_queue_write('{table}','{verb}') IS NOT 1 "
            "BEGIN SELECT RAISE(ABORT,'queue_write_scope_required'); END")


def canonical(sql):
    return re.sub(r'\s+',' ',sql).strip().rstrip(';')


def manifest_digest():
    return hashlib.sha256(json.dumps({'version':VERSION,'tables':sorted(TABLES),
        'scopes':{k:sorted(v) for k,v in SCOPES.items()}},sort_keys=True).encode()).hexdigest()


def install(con):
    """Caller owns BEGIN IMMEDIATE and install scope. No activation/path edits."""
    tables={r[0] for r in con.execute("SELECT name FROM sqlite_schema WHERE type='table'")}
    definitions=[definition(t,v) for t in sorted(TABLES & (tables|{'worker_queue_guard'})) for v in ('INSERT','UPDATE','DELETE')]
    digest=manifest_digest()
    if 'worker_queue_guard' in tables:
        stored=con.execute("SELECT sql FROM sqlite_schema WHERE name='worker_queue_guard'").fetchone()[0]
        if canonical(stored)!=canonical(REGISTRY_SQL):raise WorkerError('queue_guard_definition_conflict')
        rows=con.execute('SELECT version,definition_sha256 FROM worker_queue_guard').fetchall()
        if len(rows)!=1 or tuple(rows[0])!=(VERSION,digest):raise WorkerError('queue_guard_definition_conflict')
    for sql in definitions:
        name=sql.split()[2]
        old=con.execute('SELECT sql FROM sqlite_schema WHERE name=?',(name,)).fetchone()
        if old and canonical(old[0])!=canonical(sql):raise WorkerError('queue_guard_definition_conflict')
    expected_names={sql.split()[2] for sql in definitions}
    registered={r[0] for r in con.execute("SELECT name FROM sqlite_schema WHERE type='trigger' AND name LIKE 'queue_v1_%'")}
    if registered-expected_names:raise WorkerError('queue_guard_definition_conflict')
    if 'worker_queue_guard' not in tables:con.execute(REGISTRY_SQL)
    for sql in definitions:
        if not con.execute('SELECT 1 FROM sqlite_schema WHERE name=?',(sql.split()[2],)).fetchone():con.execute(sql)
    if 'worker_queue_guard' not in tables:
        con.execute('INSERT INTO worker_queue_guard VALUES(?,?)',(VERSION,digest))
        con.execute("INSERT INTO worker_events(run_id,code,created_at) VALUES(NULL,?,?)",(VERSION,datetime.now(timezone.utc).isoformat()))


def require_installed(con):
    from .usage_governance_schema import MODE_KEY, INACTIVE
    mode=con.execute('SELECT value FROM worker_meta WHERE key=?',(MODE_KEY,)).fetchone()
    if not mode or mode[0]==INACTIVE:return
    tables={r[0] for r in con.execute("SELECT name FROM sqlite_schema WHERE type='table'")}
    if 'worker_queue_guard' not in tables:raise WorkerError('queue_guard_upgrade_required')
    stored=con.execute("SELECT sql FROM sqlite_schema WHERE name='worker_queue_guard'").fetchone()[0]
    if canonical(stored)!=canonical(REGISTRY_SQL):raise WorkerError('queue_guard_definition_conflict')
    expected=[definition(t,v) for t in sorted(TABLES & tables) for v in ('INSERT','UPDATE','DELETE')]
    actual=dict(con.execute("SELECT name,sql FROM sqlite_schema WHERE type='trigger' AND name LIKE 'queue_v1_%'"))
    if set(actual)!={sql.split()[2] for sql in expected}:raise WorkerError('queue_guard_definition_conflict')
    if any(canonical(actual.get(sql.split()[2],''))!=canonical(sql) for sql in expected):
        raise WorkerError('queue_guard_definition_conflict')
    row=con.execute('SELECT version,definition_sha256 FROM worker_queue_guard').fetchall()
    if len(row)!=1 or row[0][0]!=VERSION:raise WorkerError('queue_guard_upgrade_required')
    if row[0][1]!=manifest_digest():raise WorkerError('queue_guard_definition_conflict')
