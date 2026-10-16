"""Versioned additive planning, budgets, relations and immutable change evidence."""
from alembic import op

revision='acra_batch0001'
down_revision=None
branch_labels=None
depends_on=None


def upgrade():
    op.execute('''CREATE TABLE datasets (
        dataset_id TEXT PRIMARY KEY, shard TEXT NOT NULL, name TEXT NOT NULL,
        source_version TEXT, last_modified TEXT, status TEXT NOT NULL,
        enabled INTEGER NOT NULL DEFAULT 0, priority INTEGER NOT NULL DEFAULT 10,
        schema_json TEXT, schema_hash TEXT, last_checked_at TEXT,
        last_attempted_sync TEXT, last_successful_sync TEXT, origin TEXT NOT NULL,
        synthetic INTEGER NOT NULL DEFAULT 0)''')
    op.execute('CREATE INDEX datasets_shard ON datasets(shard)')
    op.execute('''CREATE TABLE schema_history (
        id TEXT PRIMARY KEY, dataset_id TEXT NOT NULL, source_version TEXT,
        schema_hash TEXT NOT NULL, schema_json TEXT NOT NULL, checked_at TEXT NOT NULL,
        UNIQUE(dataset_id,schema_hash))''')
    op.execute('''CREATE TABLE jobs (
        id TEXT PRIMARY KEY, scope_key TEXT UNIQUE NOT NULL, dataset_id TEXT NOT NULL REFERENCES datasets(dataset_id),
        plan_json TEXT NOT NULL, status TEXT NOT NULL, resolved_version TEXT,
        schema_json TEXT, statistics_json TEXT NOT NULL DEFAULT '{}',
        generation_status TEXT, initiated_at TEXT, last_attempt_at TEXT,
        last_success_at TEXT, error_code TEXT, grant_id TEXT,
        lease_token TEXT, lease_expires_at TEXT)''')
    op.execute('''CREATE TABLE grants (
        id TEXT PRIMARY KEY, scope_hash TEXT NOT NULL, tasks_json TEXT NOT NULL,
        maximum_requests INTEGER NOT NULL, maximum_polls INTEGER NOT NULL,
        issued_at TEXT NOT NULL, actor TEXT NOT NULL, reference TEXT NOT NULL)''')
    op.execute('''CREATE TABLE calls (
        id TEXT PRIMARY KEY, grant_id TEXT NOT NULL REFERENCES grants(id),
        job_id TEXT REFERENCES jobs(id), operation TEXT NOT NULL,
        started_at TEXT NOT NULL, ended_at TEXT, status TEXT NOT NULL,
        http_status INTEGER, response_bytes INTEGER NOT NULL DEFAULT 0,
        elapsed_seconds REAL, diagnostic_json TEXT)''')
    op.execute('CREATE INDEX calls_grant ON calls(grant_id)')
    op.execute('CREATE INDEX calls_job ON calls(job_id)')
    op.execute('''CREATE TABLE industry_links (
        id TEXT PRIMARY KEY, uen TEXT NOT NULL, candidate_id TEXT,
        dataset_id TEXT NOT NULL, side TEXT NOT NULL, code TEXT NOT NULL,
        source_version TEXT NOT NULL, rule_version TEXT NOT NULL, job_id TEXT NOT NULL,
        assessment_json TEXT NOT NULL, observed_at TEXT NOT NULL,
        UNIQUE(uen,dataset_id,side,code,source_version,rule_version))''')
    op.execute('CREATE INDEX links_uen ON industry_links(uen)')
    op.execute('''CREATE TABLE record_states (
        uen TEXT PRIMARY KEY, source_version TEXT, observed_at TEXT NOT NULL,
        dto_json TEXT NOT NULL, verification_status TEXT NOT NULL)''')
    op.execute('''CREATE TABLE changes (
        id TEXT PRIMARY KEY, fingerprint TEXT UNIQUE NOT NULL, uen TEXT NOT NULL,
        job_id TEXT NOT NULL, dataset_id TEXT NOT NULL, source_version TEXT,
        observed_at TEXT NOT NULL, changed_fields_json TEXT NOT NULL,
        dto_json TEXT NOT NULL, synthetic INTEGER NOT NULL DEFAULT 0)''')


def downgrade():
    # Explicit downgrade only; no runtime resets or deletion paths are exposed.
    for name in ('changes','record_states','industry_links','calls','grants','jobs','schema_history','datasets'):
        op.execute('DROP TABLE '+name)
