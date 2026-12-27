"""Private source review queue and 512-dimensional Chinese evidence embeddings."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = "006"
down_revision = "005"


def upgrade():
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")
    op.execute("""CREATE TABLE claim_embeddings (
        id UUID PRIMARY KEY, created_at TIMESTAMPTZ NOT NULL,
        claim_id UUID UNIQUE NOT NULL REFERENCES claims(id) ON DELETE CASCADE,
        model TEXT NOT NULL, embedding vector(512) NOT NULL)""")
    op.execute(
        "CREATE INDEX claim_embeddings_cosine ON claim_embeddings USING hnsw (embedding vector_cosine_ops)"
    )
    op.create_table(
        "source_intake",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column(
            "owner_id",
            sa.Uuid(),
            sa.ForeignKey("users.id", ondelete="RESTRICT"),
            nullable=False,
            index=True,
        ),
        sa.Column("digest", sa.Text(), nullable=False),
        sa.Column("method", sa.Text(), nullable=False),
        sa.Column("source", sa.Text(), nullable=False),
        sa.Column("draft", JSONB(), nullable=False),
        sa.Column("state", sa.Text(), nullable=False),
        sa.Column("revision", sa.Integer(), nullable=False),
        sa.Column("edition_id", sa.Uuid(), sa.ForeignKey("document_versions.id")),
        sa.Column("assistance", JSONB(), nullable=False),
        sa.UniqueConstraint("owner_id", "digest"),
    )


def downgrade():
    op.drop_table("source_intake")
    op.drop_table("claim_embeddings")
