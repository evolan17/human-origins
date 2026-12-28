"""Keep uploaded portraits and their credits with the reviewed profile version."""

import sqlalchemy as sa
from alembic import op

revision = "008"
down_revision = "007"


def upgrade():
    op.create_table(
        "portrait_assets",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column(
            "person_id",
            sa.Uuid(),
            sa.ForeignKey("persons.id", ondelete="RESTRICT"),
            nullable=False,
            index=True,
        ),
        sa.Column("kind", sa.Text(), nullable=False),
        sa.Column("credit", sa.Text(), nullable=False),
        sa.Column("data", sa.LargeBinary(), nullable=False),
    )
    op.add_column(
        "person_versions",
        sa.Column(
            "portrait_id",
            sa.Uuid(),
            sa.ForeignKey("portrait_assets.id", name="fk_person_portrait", ondelete="RESTRICT"),
        ),
    )
    op.create_index("ix_person_versions_portrait_id", "person_versions", ["portrait_id"])


def downgrade():
    op.drop_index("ix_person_versions_portrait_id", table_name="person_versions")
    op.drop_constraint("fk_person_portrait", "person_versions", type_="foreignkey")
    op.drop_column("person_versions", "portrait_id")
    op.drop_table("portrait_assets")
