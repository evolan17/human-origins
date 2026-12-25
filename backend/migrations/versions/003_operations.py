"""Account status and operator settings."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "003"
down_revision = "002"


def upgrade():
    op.add_column(
        "users", sa.Column("disabled", sa.Boolean(), server_default=sa.false(), nullable=False)
    )
    op.create_table(
        "app_settings",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("key", sa.Text(), unique=True, nullable=False),
        sa.Column("data", postgresql.JSONB(), nullable=False),
    )


def downgrade():
    op.drop_table("app_settings")
    op.drop_column("users", "disabled")
