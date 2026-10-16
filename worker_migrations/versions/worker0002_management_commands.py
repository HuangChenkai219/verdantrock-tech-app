"""Atomic application management journal, only for explicitly created isolated stores."""
from alembic import op

revision = 'worker0002'
down_revision = 'worker0001'
branch_labels = None
depends_on = None


def upgrade():
    op.execute('''CREATE TABLE worker_commands (
        operation_id TEXT PRIMARY KEY, actor TEXT NOT NULL, command TEXT NOT NULL,
        target_id TEXT, payload_hash TEXT NOT NULL, result_json TEXT NOT NULL,
        created_at TEXT NOT NULL)''')


def downgrade():
    op.execute('DROP TABLE worker_commands')
