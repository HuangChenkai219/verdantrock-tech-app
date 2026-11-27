"""Add isolated ACRA C observation proofs without rewriting historic records."""
from alembic import op

revision = 'acra_batch0003'
down_revision = 'acra_batch0002'
branch_labels = None
depends_on = None


def upgrade():
    op.execute('''CREATE TABLE observed_c_runs (
        execution_id TEXT PRIMARY KEY, grant_id TEXT NOT NULL UNIQUE REFERENCES version_batches(authorization_id),
        scope_json TEXT NOT NULL)''')
    op.execute('''CREATE TABLE observed_c_metadata (
        execution_id TEXT NOT NULL REFERENCES observed_c_runs(execution_id),
        phase TEXT NOT NULL CHECK(phase IN ('observe_before','observe_after')),
        call_id TEXT NOT NULL UNIQUE REFERENCES calls(id),
        raw BLOB NOT NULL, proof_json TEXT NOT NULL, received_at TEXT NOT NULL,
        PRIMARY KEY(execution_id,phase))''')
    op.execute('''CREATE TABLE observed_c_files (
        execution_id TEXT PRIMARY KEY REFERENCES observed_c_runs(execution_id),
        call_id TEXT NOT NULL UNIQUE REFERENCES calls(id), usage_id INTEGER NOT NULL,
        proof_json TEXT NOT NULL, created_at TEXT NOT NULL)''')
    op.execute('''CREATE TABLE observed_c_snapshots (
        execution_id TEXT PRIMARY KEY REFERENCES observed_c_runs(execution_id),
        file_call_id TEXT NOT NULL UNIQUE REFERENCES observed_c_files(call_id),
        snapshot_id TEXT NOT NULL UNIQUE, binding_sha256 TEXT NOT NULL,
        receipt_json TEXT NOT NULL)''')
    op.execute("""CREATE TRIGGER observed_c_snapshot_no_update BEFORE UPDATE ON observed_c_snapshots
        BEGIN SELECT RAISE(ABORT,'immutable observed snapshot'); END""")
    op.execute("""CREATE TRIGGER observed_c_snapshot_no_delete BEFORE DELETE ON observed_c_snapshots
        BEGIN SELECT RAISE(ABORT,'immutable observed snapshot'); END""")


def downgrade():
    # Dropping the mode's audit chain is not a supported rollback.
    raise RuntimeError('Disable observed mode and preserve evidence; downgrade would destroy audit data.')
