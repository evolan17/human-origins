"""Membership ledger and per-user notebook."""

import sqlalchemy as sa
from alembic import op

revision = "007"
down_revision = "006"


def create(name, *args):
    op.create_table(
        name,
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column(
            "user_id",
            sa.Uuid(),
            sa.ForeignKey("users.id", ondelete="RESTRICT"),
            nullable=False,
            index=True,
        ),
        *args,
    )


def upgrade():
    create(
        "membership_events",
        sa.Column("reference", sa.Text(), nullable=False, unique=True),
        sa.Column("kind", sa.Text(), nullable=False),
        sa.Column("points", sa.Integer(), nullable=False),
        sa.Column("expires", sa.DateTime(timezone=True)),
    )
    create(
        "member_notebooks",
        sa.Column("body", sa.Text(), nullable=False),
        sa.Column("revision", sa.Integer(), nullable=False),
        sa.UniqueConstraint("user_id"),
    )


def downgrade():
    op.drop_table("member_notebooks")
    op.drop_table("membership_events")
