"""Isolated Worker state; never upgrades any historical business database."""
from alembic import op

revision='worker0001'
down_revision=None
branch_labels=None
depends_on=None


def upgrade():
    statements=[
        'CREATE TABLE worker_meta (key TEXT PRIMARY KEY,value TEXT NOT NULL)',
        '''CREATE TABLE worker_plans (id TEXT PRIMARY KEY,spec_json TEXT NOT NULL,scope_hash TEXT NOT NULL,
            revision INTEGER NOT NULL,enabled INTEGER NOT NULL,next_run_at TEXT NOT NULL,authorization_id TEXT,
            last_attempt_at TEXT,last_success_at TEXT)''',
        '''CREATE TABLE worker_authorizations (id TEXT PRIMARY KEY,grant_json TEXT NOT NULL,revoked INTEGER NOT NULL DEFAULT 0)''',
        '''CREATE TABLE worker_sources (provider TEXT PRIMARY KEY,approved INTEGER NOT NULL,license_version TEXT NOT NULL)''',
        '''CREATE TABLE worker_runs (id TEXT PRIMARY KEY,plan_id TEXT NOT NULL REFERENCES worker_plans(id),
            occurrence_key TEXT NOT NULL,trigger_kind TEXT NOT NULL,spec_json TEXT NOT NULL,scope_hash TEXT NOT NULL,
            authorization_id TEXT,status TEXT NOT NULL,created_at TEXT NOT NULL,started_at TEXT,ended_at TEXT,
            heartbeat_at TEXT,lease_owner TEXT,lease_token TEXT,lease_until REAL,deadline REAL,
            cancel_requested INTEGER NOT NULL DEFAULT 0,checkpoint_json TEXT NOT NULL DEFAULT '{}',
            source_version TEXT,locked_hash TEXT,external_pending INTEGER NOT NULL DEFAULT 0,
            error_code TEXT,receipt_json TEXT,UNIQUE(plan_id,occurrence_key))''',
        'CREATE INDEX worker_claim ON worker_runs(status,created_at)',
        '''CREATE TABLE worker_steps (run_id TEXT NOT NULL REFERENCES worker_runs(id),step_key TEXT NOT NULL,
            checkpoint_json TEXT NOT NULL,result_count INTEGER NOT NULL,PRIMARY KEY(run_id,step_key))''',
        '''CREATE TABLE worker_events (id INTEGER PRIMARY KEY AUTOINCREMENT,run_id TEXT,code TEXT NOT NULL,created_at TEXT NOT NULL)''',
    ]
    for sql in statements:op.execute(sql)


def downgrade():
    for name in ('worker_events','worker_steps','worker_runs','worker_sources','worker_authorizations','worker_plans','worker_meta'):
        op.execute('DROP TABLE '+name)
