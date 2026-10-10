"""Initial immutable lead collection schema.

Revision ID: 0001
Revises:
"""
import sqlalchemy as sa
from alembic import op

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None

def upgrade():
    op.create_table(
        "companies",
        sa.Column("internal_id", sa.String(36), primary_key=True),
        sa.Column("company_name", sa.String(500), nullable=False),
        sa.Column("normalized_name", sa.String(500), nullable=False),
        sa.Column("country_code", sa.String(2), nullable=False),
        sa.Column("region", sa.String(200)), sa.Column("city", sa.String(200)),
        sa.Column("website", sa.String(1000)), sa.Column("website_domain", sa.String(300)),
        sa.Column("phone", sa.String(100)), sa.Column("email", sa.String(300)),
        sa.Column("industry_category", sa.String(120)), sa.Column("original_category", sa.String(200)),
        sa.Column("lead_priority", sa.String(2)), sa.Column("match_score", sa.Integer(), nullable=False),
        sa.Column("verification_status", sa.String(40), nullable=False),
        sa.Column("discovered_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_seen_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_companies_normalized_name", "companies", ["normalized_name"])
    op.create_index("ix_companies_country_code", "companies", ["country_code"])
    op.create_index("ix_companies_website_domain", "companies", ["website_domain"])
    op.create_table(
        "business_locations",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("company_id", sa.String(36), sa.ForeignKey("companies.internal_id"), nullable=False),
        sa.Column("address", sa.String(1000)), sa.Column("region", sa.String(200)),
        sa.Column("city", sa.String(200)), sa.Column("latitude", sa.Float(), nullable=False),
        sa.Column("longitude", sa.Float(), nullable=False),
    )
    op.create_index("ix_business_locations_company_id", "business_locations", ["company_id"])
    op.create_index("ix_location_coords", "business_locations", ["latitude", "longitude"])
    op.create_table(
        "source_records",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("company_id", sa.String(36), sa.ForeignKey("companies.internal_id"), nullable=False),
        sa.Column("location_id", sa.String(36), sa.ForeignKey("business_locations.id"), nullable=False),
        sa.Column("source_provider", sa.String(80), nullable=False),
        sa.Column("source_record_id", sa.String(200), nullable=False),
        sa.Column("source_version", sa.String(80), nullable=False),
        sa.Column("source_dataset", sa.String(100)), sa.Column("source_license", sa.String(100)),
        sa.Column("source_url", sa.String(1000)), sa.Column("original_category", sa.String(200)),
        sa.Column("evidence_json", sa.Text(), nullable=False),
        sa.Column("dedupe_reason", sa.String(300), nullable=False),
        sa.Column("extracted_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_seen_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("source_provider", "source_record_id", name="uq_source_identity"),
    )
    op.create_index("ix_source_records_company_id", "source_records", ["company_id"])
    op.create_table(
        "search_tasks",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("country_code", sa.String(2), nullable=False),
        sa.Column("region", sa.String(200), nullable=False),
        sa.Column("industry_group", sa.String(100)), sa.Column("parameters_json", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_table(
        "task_runs",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("task_id", sa.String(36), sa.ForeignKey("search_tasks.id"), nullable=False),
        sa.Column("status", sa.String(30), nullable=False),
        sa.Column("source_provider", sa.String(80), nullable=False),
        sa.Column("source_version", sa.String(80)),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("ended_at", sa.DateTime(timezone=True)),
        sa.Column("metrics_json", sa.Text(), nullable=False), sa.Column("error", sa.Text()),
    )
    op.create_table(
        "review_queue",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("source_provider", sa.String(80), nullable=False),
        sa.Column("source_record_id", sa.String(200), nullable=False),
        sa.Column("candidate_company_id", sa.String(36), sa.ForeignKey("companies.internal_id")),
        sa.Column("reason", sa.String(500), nullable=False),
        sa.Column("evidence_json", sa.Text(), nullable=False),
        sa.Column("status", sa.String(30), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("source_provider", "source_record_id", "reason", name="uq_review_reason"),
    )

def downgrade():
    op.drop_table("review_queue")
    op.drop_table("task_runs")
    op.drop_table("search_tasks")
    op.drop_table("source_records")
    op.drop_table("business_locations")
    op.drop_table("companies")
