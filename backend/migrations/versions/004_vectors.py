"""Sparse evidence vectors per immutable claim."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = "004"
down_revision = "003"


def upgrade():
    op.create_table(
        "claim_vectors",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column(
            "claim_id",
            sa.Uuid(),
            sa.ForeignKey("claims.id", ondelete="CASCADE"),
            nullable=False,
            unique=True,
        ),
        sa.Column("weights", JSONB(), nullable=False),
    )


def downgrade():
    op.drop_table("claim_vectors")
