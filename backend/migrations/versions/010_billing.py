"""Stripe reconciliation references and refund totals."""

import sqlalchemy as sa
from alembic import op

revision = "010"
down_revision = "009"


def upgrade():
    for key, t in [
        ("payment_id", sa.Text),
        ("amount", sa.Integer),
        ("currency", sa.Text),
        ("refunded", sa.Integer),
    ]:
        op.add_column("membership_events", sa.Column(key, t()))
    op.create_unique_constraint("membership_events_payment_id_key", "membership_events", ["payment_id"])


def downgrade():
    for key in ("payment_id", "amount", "currency", "refunded"):
        op.drop_column("membership_events", key)
