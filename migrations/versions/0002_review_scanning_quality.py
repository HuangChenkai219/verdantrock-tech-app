"""Review workflow, provenance, assessments, and resumable spatial scans.

Revision ID: 0002
Revises: 0001
"""
import sqlalchemy as sa
from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade():
    for name, kind in (
        ("source_confidence", sa.Float()), ("basic_category", sa.String(200)),
        ("taxonomy_json", sa.Text()), ("source_metadata_json", sa.Text()),
        ("source_updated_at", sa.DateTime(timezone=True)), ("operating_status", sa.String(80)),
    ):
        op.add_column("source_records", sa.Column(name, kind, nullable=True))
    op.create_table(
        "company_verifications",
        sa.Column("company_id", sa.String(36), sa.ForeignKey("companies.internal_id"), primary_key=True),
        sa.Column("industry_relevance", sa.String(20), nullable=False),
        sa.Column("existence", sa.String(20), nullable=False),
        sa.Column("contact", sa.String(20), nullable=False),
        sa.Column("purchase_need", sa.String(20), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_table(
        "review_actions",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("operation_id", sa.String(100), unique=True, nullable=False),
        sa.Column("review_id", sa.String(36), sa.ForeignKey("review_queue.id"), nullable=False),
        sa.Column("action", sa.String(40), nullable=False),
        sa.Column("actor", sa.String(120), nullable=False),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column("evidence_url", sa.String(1000)),
        sa.Column("evidence_note", sa.Text()),
        sa.Column("prior_status", sa.String(30), nullable=False),
        sa.Column("new_status", sa.String(30), nullable=False),
        sa.Column("prior_verification_json", sa.Text(), nullable=False),
        sa.Column("new_verification_json", sa.Text(), nullable=False),
        sa.Column("reverses_action_id", sa.String(36), sa.ForeignKey("review_actions.id")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_review_actions_review_id", "review_actions", ["review_id"])
    op.create_table(
        "industry_assessments",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("source_provider", sa.String(80), nullable=False),
        sa.Column("source_record_id", sa.String(200), nullable=False),
        sa.Column("rule_hash", sa.String(64), nullable=False),
        sa.Column("industry_category", sa.String(120)),
        sa.Column("lead_priority", sa.String(2)),
        sa.Column("score", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(30), nullable=False),
        sa.Column("role", sa.String(30), nullable=False),
        sa.Column("evidence_json", sa.Text(), nullable=False),
        sa.Column("measured_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("source_provider", "source_record_id", "rule_hash", name="uq_assessment_rule"),
    )
    op.create_table(
        "scan_jobs",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("job_key", sa.String(64), unique=True, nullable=False),
        sa.Column("country_code", sa.String(2), nullable=False),
        sa.Column("region", sa.String(200), nullable=False),
        sa.Column("source_version", sa.String(80), nullable=False),
        sa.Column("boundary_id", sa.String(120), nullable=False),
        sa.Column("boundary_license", sa.String(200), nullable=False),
        sa.Column("boundary_url", sa.String(1000), nullable=False),
        sa.Column("boundary_wkt", sa.Text(), nullable=False),
        sa.Column("rule_hash", sa.String(64), nullable=False),
        sa.Column("grid_size", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(30), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_table(
        "scan_tiles",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("job_id", sa.String(36), sa.ForeignKey("scan_jobs.id"), nullable=False),
        sa.Column("col", sa.Integer(), nullable=False), sa.Column("row", sa.Integer(), nullable=False),
        sa.Column("bbox_json", sa.Text(), nullable=False),
        sa.Column("status", sa.String(30), nullable=False),
        sa.Column("attempts", sa.Integer(), nullable=False),
        sa.Column("scanned", sa.Integer(), nullable=False),
        sa.Column("inside", sa.Integer(), nullable=False),
        sa.Column("matched", sa.Integer(), nullable=False),
        sa.Column("new_companies", sa.Integer(), nullable=False),
        sa.Column("duplicates", sa.Integer(), nullable=False),
        sa.Column("reviews", sa.Integer(), nullable=False),
        sa.Column("excluded", sa.Integer(), nullable=False),
        sa.Column("errors", sa.Integer(), nullable=False),
        sa.Column("decoded_bytes", sa.Integer(), nullable=False),
        sa.Column("last_error", sa.Text()),
        sa.Column("started_at", sa.DateTime(timezone=True)),
        sa.Column("ended_at", sa.DateTime(timezone=True)),
        sa.UniqueConstraint("job_id", "col", "row", name="uq_scan_tile"),
    )
    op.create_index("ix_scan_tiles_job_id", "scan_tiles", ["job_id"])


def downgrade():
    op.drop_table("scan_tiles")
    op.drop_table("scan_jobs")
    op.drop_table("industry_assessments")
    op.drop_table("review_actions")
    op.drop_table("company_verifications")
    for name in ("operating_status", "source_updated_at", "source_metadata_json", "taxonomy_json",
                 "basic_category", "source_confidence"):
        op.drop_column("source_records", name)
