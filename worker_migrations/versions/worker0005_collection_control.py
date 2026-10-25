"""D18 metadata and reservations in the original Worker authority only."""
from alembic import op

revision = 'worker0005'
down_revision = 'worker0004'
branch_labels = None
depends_on = None


def upgrade():
    for sql in (
        '''CREATE TABLE worker_collection_grants (id TEXT PRIMARY KEY, employee_id TEXT NOT NULL,
            definition_json TEXT NOT NULL, revision INTEGER NOT NULL DEFAULT 1, revoked INTEGER NOT NULL DEFAULT 0,
            created_by TEXT NOT NULL, created_at TEXT NOT NULL, updated_at TEXT NOT NULL)''',
        '''CREATE TABLE worker_collection_tasks (id TEXT PRIMARY KEY, owner TEXT NOT NULL,
            grant_id TEXT NOT NULL REFERENCES worker_collection_grants(id), definition_json TEXT NOT NULL,
            revision INTEGER NOT NULL DEFAULT 1, state TEXT NOT NULL DEFAULT 'active', automatic_enabled INTEGER NOT NULL,
            created_at TEXT NOT NULL, updated_at TEXT NOT NULL)''',
        '''CREATE TABLE worker_collection_children (plan_id TEXT PRIMARY KEY REFERENCES worker_plans(id),
            run_id TEXT UNIQUE REFERENCES worker_runs(id), task_id TEXT NOT NULL REFERENCES worker_collection_tasks(id),
            country_code TEXT NOT NULL, region_id TEXT)''',
        '''CREATE TABLE worker_collection_reservations (run_id TEXT PRIMARY KEY REFERENCES worker_runs(id),
            task_id TEXT NOT NULL REFERENCES worker_collection_tasks(id), grant_id TEXT NOT NULL REFERENCES worker_collection_grants(id),
            day TEXT NOT NULL, requests INTEGER NOT NULL, cost_microusd INTEGER NOT NULL)''',
        '''CREATE TABLE worker_collection_commands (actor TEXT NOT NULL, operation_id TEXT NOT NULL,
            digest TEXT NOT NULL, result_json TEXT NOT NULL, PRIMARY KEY(actor,operation_id))''',
        '''CREATE TABLE worker_collection_audit (id INTEGER PRIMARY KEY AUTOINCREMENT,actor TEXT NOT NULL,
            target TEXT, action TEXT NOT NULL, result TEXT NOT NULL, reason TEXT NOT NULL, created_at TEXT NOT NULL)''',
        'CREATE INDEX worker_collection_budget ON worker_collection_reservations(grant_id,day,task_id)',
    ): op.execute(sql)


def downgrade():
    for table in ('worker_collection_audit', 'worker_collection_commands', 'worker_collection_reservations',
                  'worker_collection_children', 'worker_collection_tasks', 'worker_collection_grants'):
        op.execute('DROP TABLE '+table)
