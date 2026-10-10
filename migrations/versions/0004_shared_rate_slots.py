"""Scheduled request slots make source rate limits shared across processes."""
from alembic import op
import sqlalchemy as sa
revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("provider_usage", sa.Column("scheduled_at",sa.Float(),nullable=False,server_default="0"))


def downgrade():
    op.drop_column("provider_usage","scheduled_at")
