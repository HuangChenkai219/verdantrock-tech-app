"""Isolated OSM evidence and rule assessments; human verification stays unknown."""
from alembic import op
import sqlalchemy as sa
revision = "osm0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    op.create_table("osm_records",
        sa.Column("source_record_id",sa.String(100),primary_key=True),
        sa.Column("content_json",sa.Text(),nullable=False),
        sa.Column("first_seen_at",sa.String(40),nullable=False),
        sa.Column("last_seen_at",sa.String(40),nullable=False),
        sa.Column("industry_review",sa.String(30),nullable=False),
        sa.Column("existence_review",sa.String(30),nullable=False))
    op.create_table("osm_assessments",
        sa.Column("source_record_id",sa.String(100),sa.ForeignKey("osm_records.source_record_id"),primary_key=True),
        sa.Column("rule_hash",sa.String(64),primary_key=True),
        sa.Column("assessment_json",sa.Text(),nullable=False),
        sa.Column("measured_at",sa.String(40),nullable=False))


def downgrade():
    op.drop_table("osm_assessments")
    op.drop_table("osm_records")
