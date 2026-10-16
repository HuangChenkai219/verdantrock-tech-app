"""ACRA legal entity staging, immutable observations and authorization claims."""
from alembic import op
import sqlalchemy as sa

revision='0007'
down_revision='0006'
branch_labels=None
depends_on=None


def upgrade():
    op.create_table('acra_runs',sa.Column('id',sa.String(36),primary_key=True),
        sa.Column('authorization_id',sa.String(100),nullable=False,unique=True),
        sa.Column('authorization_json',sa.Text(),nullable=False),sa.Column('plan_json',sa.Text(),nullable=False),
        sa.Column('status',sa.String(40),nullable=False),sa.Column('started_at',sa.String(80),nullable=False),
        sa.Column('ended_at',sa.String(80)),sa.Column('statistics_json',sa.Text(),nullable=False),sa.Column('error_code',sa.String(80)))
    op.create_table('acra_calls',sa.Column('id',sa.String(36),primary_key=True),
        sa.Column('run_id',sa.String(36),sa.ForeignKey('acra_runs.id'),nullable=False),sa.Column('sequence',sa.Integer(),nullable=False),
        sa.Column('operation',sa.String(30),nullable=False),sa.Column('dataset_id',sa.String(100)),
        sa.Column('parameters_json',sa.Text(),nullable=False),sa.Column('status',sa.String(40),nullable=False),
        sa.Column('http_status',sa.Integer()),sa.Column('response_bytes',sa.Integer(),nullable=False),
        sa.Column('started_at',sa.String(80),nullable=False),sa.Column('ended_at',sa.String(80)),
        sa.UniqueConstraint('run_id','sequence',name='uq_acra_call_sequence'))
    op.create_index('ix_acra_calls_run_id','acra_calls',['run_id'])
    op.create_table('acra_candidates',sa.Column('id',sa.String(36),primary_key=True),
        sa.Column('uen',sa.String(20),nullable=False,unique=True),sa.Column('dto_json',sa.Text(),nullable=False),
        sa.Column('rights_json',sa.Text(),nullable=False),sa.Column('assessment_json',sa.Text(),nullable=False),
        sa.Column('suspected_links_json',sa.Text(),nullable=False),
        sa.Column('company_id',sa.String(36),sa.ForeignKey('companies.internal_id'),unique=True),
        sa.Column('review_id',sa.String(36),sa.ForeignKey('review_queue.id')),
        sa.Column('status',sa.String(40),nullable=False),sa.Column('industry_confirmation',sa.String(20),nullable=False),
        sa.Column('production_confirmation',sa.String(20),nullable=False),sa.Column('factory_confirmation',sa.String(20),nullable=False),
        sa.Column('sales_approval',sa.String(20),nullable=False),sa.Column('created_at',sa.String(80),nullable=False),
        sa.Column('last_seen_at',sa.String(80),nullable=False))
    op.create_table('acra_observations',sa.Column('id',sa.String(36),primary_key=True),
        sa.Column('candidate_id',sa.String(36),sa.ForeignKey('acra_candidates.id'),nullable=False),
        sa.Column('run_id',sa.String(36),sa.ForeignKey('acra_runs.id')),sa.Column('fingerprint',sa.String(64),nullable=False,unique=True),
        sa.Column('dto_json',sa.Text(),nullable=False),sa.Column('rights_json',sa.Text(),nullable=False),
        sa.Column('assessment_json',sa.Text(),nullable=False),sa.Column('observed_at',sa.String(80),nullable=False))
    op.create_index('ix_acra_observations_candidate_id','acra_observations',['candidate_id'])
    op.create_table('acra_actions',sa.Column('id',sa.String(36),primary_key=True),
        sa.Column('candidate_id',sa.String(36),sa.ForeignKey('acra_candidates.id'),nullable=False),
        sa.Column('action',sa.String(30),nullable=False),sa.Column('actor',sa.String(120),nullable=False),
        sa.Column('reason',sa.Text(),nullable=False),sa.Column('evidence_url',sa.String(1000)),
        sa.Column('before_json',sa.Text(),nullable=False),sa.Column('after_json',sa.Text(),nullable=False),
        sa.Column('reverses_id',sa.String(36),sa.ForeignKey('acra_actions.id')),sa.Column('created_at',sa.String(80),nullable=False))
    op.create_index('ix_acra_actions_candidate_id','acra_actions',['candidate_id'])


def downgrade():
    for table in ('acra_actions','acra_observations','acra_candidates','acra_calls','acra_runs'):op.drop_table(table)
