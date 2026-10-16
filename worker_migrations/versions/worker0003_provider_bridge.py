"""Worker-owned delegation references, not another spendable budget."""
from alembic import op
revision='worker0003'
down_revision='worker0002'
branch_labels=None
depends_on=None


def upgrade():
    op.execute('''CREATE TABLE worker_provider_runs (
        run_id TEXT PRIMARY KEY REFERENCES worker_runs(id), child_authorization_id TEXT NOT NULL UNIQUE,
        binding_hash TEXT NOT NULL, result_json TEXT, last_error TEXT)''')
    op.execute('''CREATE TABLE worker_provider_calls (
        usage_id INTEGER PRIMARY KEY, run_id TEXT NOT NULL REFERENCES worker_runs(id),
        acra_call_id TEXT NOT NULL UNIQUE, child_authorization_id TEXT NOT NULL,
        operation TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'reserved',
        http_status INTEGER, response_bytes INTEGER NOT NULL DEFAULT 0, acknowledged INTEGER NOT NULL DEFAULT 0)''')


def downgrade():
    op.execute('DROP TABLE worker_provider_calls')
    op.execute('DROP TABLE worker_provider_runs')
