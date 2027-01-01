"""Optional external login links."""

import sqlalchemy as sa
from alembic import op

revision = "011"
down_revision = "010"


def upgrade():
    op.create_table(
        "linked_accounts",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("user_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("kind", sa.Text(), nullable=False),
        sa.Column("identifier", sa.Text(), nullable=False, unique=True),
        sa.UniqueConstraint("user_id", "kind"),
    )
    op.create_index("ix_linked_accounts_user_id", "linked_accounts", ["user_id"])


def downgrade():
    op.drop_table("linked_accounts")
