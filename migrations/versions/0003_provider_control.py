"""Safe source run metadata, allowed IDs and request reservations only."""
from alembic import op
import sqlalchemy as sa

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table("provider_runs",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("provider", sa.String(80), nullable=False),
        sa.Column("started_at", sa.String(40), nullable=False),
        sa.Column("ended_at", sa.String(40)),
        sa.Column("status", sa.String(40), nullable=False),
        sa.Column("parameters_json", sa.Text(), nullable=False),
        sa.Column("statistics_json", sa.Text(), nullable=False),
        sa.Column("error_code", sa.String(80)))
    op.create_index("ix_provider_runs_provider", "provider_runs", ["provider", "started_at"])
    op.create_table("provider_usage",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("provider", sa.String(80), nullable=False),
        sa.Column("run_id", sa.String(36), nullable=False),
        sa.Column("created_at", sa.String(40), nullable=False),
        sa.Column("operation", sa.String(30), nullable=False),
        sa.Column("sku", sa.String(80), nullable=False),
        sa.Column("cost_microusd", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(30), nullable=False))
    op.create_index("ix_provider_usage_period", "provider_usage", ["provider", "created_at"])
    op.create_index("ix_provider_usage_run", "provider_usage", ["run_id"])
    op.create_table("provider_identifiers",
        sa.Column("provider", sa.String(80), primary_key=True),
        sa.Column("source_record_id", sa.String(200), primary_key=True),
        sa.Column("first_seen_at", sa.String(40), nullable=False),
        sa.Column("last_seen_at", sa.String(40), nullable=False))


def downgrade():
    # No downgrade is executed automatically; export/backup before removing IDs/history.
    op.drop_table("provider_identifiers")
    op.drop_table("provider_usage")
    op.drop_table("provider_runs")
