"""Private per-account settings, checkpoints and optional memories."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = "009"
down_revision = "008"


def upgrade():
    op.create_table(
        "personal_library",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column(
            "user_id",
            sa.Uuid(),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
            unique=True,
        ),
        sa.Column("verified", sa.Boolean(), nullable=False),
        sa.Column("progress", JSONB(), nullable=False),
        sa.Column("memories", JSONB(), nullable=False),
    )
    op.create_index("ix_personal_library_user_id", "personal_library", ["user_id"])


def downgrade():
    op.drop_table("personal_library")
