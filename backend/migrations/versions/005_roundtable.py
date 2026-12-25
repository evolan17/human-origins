"""Private ordered seats on top of existing agent conversations."""

import sqlalchemy as sa
from alembic import op

revision = "005"
down_revision = "004"


def upgrade():
    op.add_column("conversations", sa.Column("room_id", sa.Uuid()))
    op.add_column("conversations", sa.Column("seat", sa.Integer()))
    op.create_unique_constraint("room_seat", "conversations", ["room_id", "seat"])


def downgrade():
    op.drop_constraint("room_seat", "conversations", type_="unique")
    op.drop_column("conversations", "seat")
    op.drop_column("conversations", "room_id")
