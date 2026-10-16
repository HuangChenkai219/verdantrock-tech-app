"""Add field evidence and enrichment history without changing existing data."""
from alembic import op
import sqlalchemy as sa
revision='0005'
down_revision='0004'
branch_labels=None
depends_on=None


def _id():return sa.Column('id',sa.String(36),primary_key=True)
def _company():return sa.Column('company_id',sa.String(36),sa.ForeignKey('companies.internal_id'),nullable=False)
def _time(name):return sa.Column(name,sa.DateTime(timezone=True),nullable=False)


def upgrade():
    op.create_table('website_permissions',_id(),_company(),
        sa.Column('website_url',sa.String(1000),nullable=False),sa.Column('discovery_provider',sa.String(80),nullable=False),
        sa.Column('identity_status',sa.String(30),nullable=False),sa.Column('access_status',sa.String(30),nullable=False),
        sa.Column('storage_status',sa.String(30),nullable=False),sa.Column('rights_basis',sa.Text(),nullable=False),
        sa.Column('terms_url',sa.String(1000)),sa.Column('actor',sa.String(120)),_time('created_at'),
        sa.UniqueConstraint('company_id','website_url',name='uq_website_company_url'))
    op.create_table('field_evidence',sa.Column('evidence_id',sa.String(36),primary_key=True),
        sa.Column('fingerprint',sa.String(64),nullable=False,unique=True),_company(),
        sa.Column('business_location_id',sa.String(36),sa.ForeignKey('business_locations.id')),
        sa.Column('field_name',sa.String(80),nullable=False),sa.Column('field_value',sa.Text(),nullable=False),
        sa.Column('source_provider',sa.String(80),nullable=False),sa.Column('source_url',sa.String(1000),nullable=False),
        _time('observed_at'),sa.Column('verified_at',sa.DateTime(timezone=True)),
        sa.Column('verification_status',sa.String(30),nullable=False),sa.Column('confidence',sa.Float(),nullable=False),
        sa.Column('license_status',sa.String(30),nullable=False),sa.Column('rights_basis',sa.Text(),nullable=False),
        sa.Column('permission_id',sa.String(36),sa.ForeignKey('website_permissions.id')),
        sa.Column('reviewer',sa.String(120)),sa.Column('notes',sa.Text(),nullable=False))
    op.create_table('company_facts',_id(),_company(),sa.Column('scope',sa.String(36),nullable=False),
        sa.Column('field_name',sa.String(80),nullable=False),sa.Column('field_value',sa.Text(),nullable=False),
        sa.Column('evidence_id',sa.String(36),sa.ForeignKey('field_evidence.evidence_id'),nullable=False),_time('updated_at'),
        sa.UniqueConstraint('company_id','scope','field_name',name='uq_company_fact_scope'))
    op.create_table('field_actions',_id(),sa.Column('operation_id',sa.String(100),nullable=False,unique=True),
        sa.Column('evidence_id',sa.String(36),sa.ForeignKey('field_evidence.evidence_id'),nullable=False),
        sa.Column('action',sa.String(30),nullable=False),sa.Column('actor',sa.String(120),nullable=False),
        sa.Column('reason',sa.Text(),nullable=False),sa.Column('before_json',sa.Text(),nullable=False),
        sa.Column('after_json',sa.Text(),nullable=False),sa.Column('reverses_action_id',sa.String(36),sa.ForeignKey('field_actions.id')),_time('created_at'))
    op.create_table('enrichment_runs',_id(),_company(),sa.Column('status',sa.String(40),nullable=False),
        _time('started_at'),sa.Column('ended_at',sa.DateTime(timezone=True)),sa.Column('metrics_json',sa.Text(),nullable=False))
    op.create_table('website_actions',_id(),sa.Column('website_id',sa.String(36),sa.ForeignKey('website_permissions.id'),nullable=False),
        sa.Column('action',sa.String(40),nullable=False),sa.Column('actor',sa.String(120),nullable=False),
        sa.Column('reason',sa.Text(),nullable=False),sa.Column('before_json',sa.Text(),nullable=False),
        sa.Column('after_json',sa.Text(),nullable=False),_time('created_at'))
    for table in ('website_permissions','field_evidence','company_facts','enrichment_runs'):
        op.create_index(f'ix_{table}_company_id',table,['company_id'])
    op.create_index('ix_field_actions_evidence_id','field_actions',['evidence_id'])
    op.create_index('ix_website_actions_website_id','website_actions',['website_id'])


def downgrade():
    # Never invoked automatically; downgrade would discard task 4 evidence only.
    for table in ('website_actions','enrichment_runs','field_actions','company_facts','field_evidence','website_permissions'):op.drop_table(table)
