"""Add planning rules and single-claim execution history; preserve all earlier rows."""
from alembic import op
import sqlalchemy as sa

revision='0006'
down_revision='0005'
branch_labels=None
depends_on=None


def upgrade():
    op.create_table('planning_rules',
        sa.Column('id',sa.String(36),primary_key=True),
        sa.Column('signature',sa.String(64),nullable=False,unique=True),
        sa.Column('country_id',sa.String(36),nullable=False),
        sa.Column('area_id',sa.String(36),nullable=False),
        sa.Column('industry_id',sa.String(120),nullable=False),
        sa.Column('provider_id',sa.String(80),nullable=False),
        sa.Column('configuration_json',sa.Text(),nullable=False),
        sa.Column('enabled',sa.Boolean(),nullable=False),
        sa.Column('rule_version',sa.Integer(),nullable=False),
        sa.Column('last_run_at',sa.String(80)),sa.Column('next_eligible_at',sa.String(80)),
        sa.Column('created_at',sa.String(80),nullable=False),sa.Column('updated_at',sa.String(80),nullable=False),
        sa.Column('deleted',sa.Boolean(),nullable=False,server_default=sa.false()))
    op.create_index('ix_planning_rules_scope','planning_rules',['country_id','area_id','provider_id'])
    op.create_table('planning_executions',
        sa.Column('task_id',sa.String(36),primary_key=True),
        sa.Column('configuration_json',sa.Text(),nullable=False),
        sa.Column('provider_id',sa.String(80),nullable=False),sa.Column('area_id',sa.String(36),nullable=False),
        sa.Column('status',sa.String(30),nullable=False),sa.Column('started_at',sa.String(80),nullable=False),
        sa.Column('ended_at',sa.String(80)),sa.Column('provider_run_id',sa.String(36)),
        sa.Column('statistics_json',sa.Text(),nullable=False),sa.Column('error_code',sa.String(80)))
    op.create_index('ix_planning_executions_scope','planning_executions',['area_id','provider_id'])
    op.create_table('planning_rule_history',
        sa.Column('id',sa.String(36),primary_key=True),
        sa.Column('rule_id',sa.String(36),sa.ForeignKey('planning_rules.id'),nullable=False),
        sa.Column('rule_version',sa.Integer(),nullable=False),sa.Column('configuration_json',sa.Text(),nullable=False),
        sa.Column('changed_at',sa.String(80),nullable=False))


def downgrade():
    # Explicit downgrade only; never remove historical tasks during normal edits.
    op.drop_table('planning_rule_history');op.drop_table('planning_executions');op.drop_table('planning_rules')
