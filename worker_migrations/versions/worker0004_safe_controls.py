"""Durable cooperative run controls and emergency audit in the original authority."""
from alembic import op

revision='worker0004'
down_revision='worker0003'
branch_labels=None
depends_on=None


def upgrade():
    op.execute('ALTER TABLE worker_runs ADD COLUMN pause_requested INTEGER NOT NULL DEFAULT 0')
    op.execute('ALTER TABLE worker_runs ADD COLUMN paused_at TEXT')
    op.execute('''CREATE TABLE worker_emergency (
        provider TEXT PRIMARY KEY,stopped INTEGER NOT NULL,revision INTEGER NOT NULL,
        actor TEXT NOT NULL,reason TEXT NOT NULL,updated_at TEXT NOT NULL)''')
    op.execute('''CREATE TABLE worker_control_audit (
        id INTEGER PRIMARY KEY AUTOINCREMENT,provider TEXT NOT NULL,stopped INTEGER NOT NULL,
        revision INTEGER NOT NULL,actor TEXT NOT NULL,reason TEXT NOT NULL,created_at TEXT NOT NULL)''')


def downgrade():
    op.execute('DROP TABLE worker_control_audit')
    op.execute('DROP TABLE worker_emergency')
    op.execute('ALTER TABLE worker_runs DROP COLUMN paused_at')
    op.execute('ALTER TABLE worker_runs DROP COLUMN pause_requested')
