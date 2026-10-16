"""Add fixed authorizations, immutable version bindings and shared call attribution."""
from alembic import op

revision = 'acra_batch0002'
down_revision = 'acra_batch0001'
branch_labels = None
depends_on = None


def upgrade():
    op.execute('''CREATE TABLE version_batches (
        authorization_id TEXT PRIMARY KEY REFERENCES grants(id), execution_id TEXT UNIQUE NOT NULL,
        fixed_hash TEXT NOT NULL, authorization_json TEXT NOT NULL, synthetic INTEGER NOT NULL,
        phase TEXT NOT NULL, locked_hash TEXT, plan_json TEXT, locked_at TEXT, error_code TEXT)''')
    op.execute('''CREATE TABLE version_selections (
        authorization_id TEXT NOT NULL REFERENCES version_batches(authorization_id),
        selection_index INTEGER NOT NULL, fixed_json TEXT NOT NULL,
        initial_schema_json TEXT, initial_call_id TEXT REFERENCES calls(id),
        job_id TEXT REFERENCES jobs(id), checked_at TEXT, recheck_schema_json TEXT,
        PRIMARY KEY(authorization_id,selection_index), UNIQUE(initial_call_id))''')
    op.execute('''CREATE TABLE version_calls (
        call_id TEXT PRIMARY KEY REFERENCES calls(id),
        authorization_id TEXT NOT NULL REFERENCES version_batches(authorization_id),
        selection_index INTEGER NOT NULL, phase TEXT NOT NULL,
        FOREIGN KEY(authorization_id,selection_index)
            REFERENCES version_selections(authorization_id,selection_index))''')
    op.execute('CREATE INDEX version_calls_selection ON version_calls(authorization_id,selection_index)')


def downgrade():
    for table in ('version_calls', 'version_selections', 'version_batches'):
        op.execute('DROP TABLE ' + table)
