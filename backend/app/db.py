import os
from datetime import UTC, datetime
from uuid import uuid4

from sqlalchemy import (
    Boolean,
    Column,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    LargeBinary,
    String,
    Text,
    UniqueConstraint,
    Uuid,
    create_engine,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql.base import ischema_names
from sqlalchemy.orm import DeclarativeBase, deferred, relationship, sessionmaker
from sqlalchemy.types import UserDefinedType

engine = create_engine(
    os.environ.get("DATABASE_URL", "postgresql+psycopg://origins:local@localhost:55432/origins"),
    pool_pre_ping=True,
    hide_parameters=True,
)
Session = sessionmaker(engine, expire_on_commit=False)


def now():
    return datetime.now(UTC)


def database():
    with Session() as db:
        yield db


def val(t=Text, **opts):
    return Column(t, nullable=False, **opts)


def ref(table, optional=False, cascade=False):
    return Column(
        Uuid,
        ForeignKey(table + ".id", ondelete="CASCADE" if cascade else "RESTRICT"),
        nullable=optional,
        index=True,
    )


class Base(DeclarativeBase):
    id = Column(Uuid, primary_key=True, default=uuid4)
    created_at = val(DateTime(timezone=True), default=now)


class User(Base):
    __tablename__ = "users"
    email = val(String(320), unique=True)
    password_hash = val()
    role = val(default="user")
    disabled = val(Boolean, server_default=text("false"))


class Setting(Base):
    __tablename__ = "app_settings"
    key = val(unique=True)
    data = val(JSONB)


class LinkedAccount(Base):
    __tablename__ = "linked_accounts"
    user_id = ref("users", cascade=True)
    kind = val()
    identifier = val(unique=True)
    __table_args__ = (UniqueConstraint("user_id", "kind"),)


class Personal(Base):
    __tablename__ = "personal_library"
    user_id = ref("users", cascade=True)
    verified = val(Boolean, default=False)
    progress = val(JSONB, default=dict)
    memories = val(JSONB, default=dict)
    __table_args__ = (UniqueConstraint("user_id"),)


class MembershipEvent(Base):
    __tablename__ = "membership_events"
    user_id = ref("users")
    reference = val(unique=True)
    kind = val()
    points = val(Integer)
    expires = Column(DateTime(timezone=True))
    payment_id = Column(Text, unique=True)
    amount = Column(Integer)
    currency = Column(Text)
    refunded = Column(Integer)


class Notebook(Base):
    __tablename__ = "member_notebooks"
    user_id = ref("users")
    body = val()
    revision = val(Integer)
    __table_args__ = (UniqueConstraint("user_id"),)


class Login(Base):
    __tablename__ = "auth_sessions"
    user_id = ref("users")
    token_hash = val(unique=True)
    expires_at = val(DateTime(timezone=True))
    revoked = val(Boolean, default=False)


class Person(Base):
    __tablename__ = "persons"
    slug = val(unique=True)
    archived = val(Boolean, default=False)


class PortraitAsset(Base):
    __tablename__ = "portrait_assets"
    person_id = ref("persons")
    credit = val()
    kind = val()
    data = deferred(val(LargeBinary))


class Version(Base):
    __tablename__ = "person_versions"
    person_id = ref("persons")
    portrait_id = ref("portrait_assets", optional=True)
    portrait = relationship(PortraitAsset, lazy="selectin")
    revision = val(Integer)
    state = val(default="draft")
    name = val()
    aliases = val(JSONB, default=list)
    era = val()
    identity = val()
    bio = val()
    coverage = val()
    unknowns = val(JSONB, default=list)
    limited = val(Boolean, default=False)
    __table_args__ = (
        UniqueConstraint("person_id", "revision"),
        Index("one_current", "person_id", unique=True, postgresql_where=text("state='published'")),
        Index("one_draft", "person_id", unique=True, postgresql_where=text("state='draft'")),
    )


class Stage(Base):
    __tablename__ = "life_stages"
    version_id = ref("person_versions", cascade=True)
    label = val()
    as_of_year = Column(Integer)
    boundary = Column(Text)
    precision = val()
    description = val()
    __table_args__ = (UniqueConstraint("version_id", "label"),)


class Document(Base):
    __tablename__ = "documents"
    withdrawn = val(Boolean, default=False)


class Edition(Base):
    __tablename__ = "document_versions"
    document_id = ref("documents")
    revision = val(Integer)
    title = val()
    author = val()
    url = val()
    license = val()
    allowed = val(Boolean)
    original_date = val()
    formed_year = Column(Integer)
    accessed = val(Date)
    edition = val()
    digest = val()
    __table_args__ = (UniqueConstraint("document_id", "revision"),)


class Passage(Base):
    __tablename__ = "source_passages"
    edition_id = ref("document_versions")
    locator = val()
    content = val()
    __table_args__ = (UniqueConstraint("edition_id", "locator"),)


class Claim(Base):
    __tablename__ = "claims"
    version_id = ref("person_versions", cascade=True)
    body = val()
    status = val(default="verified")
    category = val()
    event_start = Column(Integer)
    event_end = Column(Integer)
    known_start = Column(Integer)
    known_end = Column(Integer)
    boundary = Column(Text)
    precision = val()
    keywords = val(JSONB, default=list)
    memory = Column(Text)  # reviewed, period-safe paraphrase only
    __table_args__ = (UniqueConstraint("version_id", "body"),)


class Vector(Base):
    __tablename__ = "claim_vectors"
    claim_id = Column(Uuid, ForeignKey("claims.id", ondelete="CASCADE"), unique=True, nullable=False)
    weights = val(JSONB)


class PGVector(UserDefinedType):
    cache_ok = True

    def __init__(self, dim=512):
        self.dim = int(dim)

    def get_col_spec(self, **kw):
        return f"vector({self.dim})"


ischema_names["vector"] = PGVector


class DenseVector(Base):
    __tablename__ = "claim_embeddings"
    claim_id = Column(Uuid, ForeignKey("claims.id", ondelete="CASCADE"), unique=True, nullable=False)
    model = val()
    embedding = val(PGVector())
    __table_args__ = (
        Index(
            "claim_embeddings_cosine",
            "embedding",
            postgresql_using="hnsw",
            postgresql_ops={"embedding": "vector_cosine_ops"},
        ),
    )


class Intake(Base):
    __tablename__ = "source_intake"
    owner_id = ref("users")
    digest = val()
    method = val()
    source = val()
    draft = val(JSONB)
    state = val(default="pending")
    revision = val(Integer, default=1)
    edition_id = Column(Uuid, ForeignKey("document_versions.id"))
    assistance = val(JSONB, default=dict)
    __table_args__ = (UniqueConstraint("owner_id", "digest"),)


class Evidence(Base):
    __tablename__ = "claim_evidence"
    claim_id = ref("claims", cascade=True)
    passage_id = ref("source_passages")
    relation = val(default="supports")
    __table_args__ = (UniqueConstraint("claim_id", "passage_id"),)


class Timeline(Base):
    __tablename__ = "timeline_events"
    claim_id = ref("claims", cascade=True)
    label = val()
    __table_args__ = (UniqueConstraint("claim_id"),)


class Node(Base):
    __tablename__ = "topic_nodes"
    code = val(unique=True)
    label = val()
    person_id = ref("persons", True)


class Edge(Base):
    __tablename__ = "entity_relations"
    source = ref("topic_nodes")
    target = ref("topic_nodes")
    kind = val()
    claim_id = ref("claims", cascade=True)
    __table_args__ = (UniqueConstraint("source", "target", "claim_id"),)


class Favorite(Base):
    __tablename__ = "favorites"
    person_id = ref("persons")
    user_id = ref("users")
    __table_args__ = (UniqueConstraint("user_id", "person_id"),)


class Review(Base):
    __tablename__ = "review_records"
    reviewer_id = ref("users", True)
    subject = val()
    action = val()
    note = val(default="")


class Conversation(Base):
    __tablename__ = "conversations"
    user_id = ref("users")
    person_id = ref("persons")
    version_id = ref("person_versions")
    stage_id = ref("life_stages")
    next_seq = val(Integer, default=1)
    room_id = Column(Uuid)
    seat = Column(Integer)
    __table_args__ = (UniqueConstraint("room_id", "seat", name="room_seat"),)


class Run(Base):
    __tablename__ = "agent_runs"
    conversation_id = ref("conversations", cascade=True)
    version_id = ref("person_versions")
    request_id = val(Uuid)
    state = val(default="queued")
    sequence = val(Integer, default=1)
    provider = val()
    model = val()
    budget = val(JSONB)
    result = val(JSONB, default=list)
    failure = Column(Text)
    elapsed_ms = Column(Integer)
    started_at = Column(DateTime(timezone=True))
    cancel_requested = val(Boolean, default=False)
    __table_args__ = (
        UniqueConstraint("conversation_id", "request_id"),
        Index(
            "one_active",
            "conversation_id",
            unique=True,
            postgresql_where=text("state in ('queued','running')"),
        ),
    )


class Message(Base):
    __tablename__ = "messages"
    conversation_id = ref("conversations", cascade=True)
    run_id = ref("agent_runs", cascade=True)
    seq = val(Integer)
    role = val()
    content = val(JSONB)
    __table_args__ = (UniqueConstraint("conversation_id", "seq"), UniqueConstraint("run_id", "role"))


class Citation(Base):
    __tablename__ = "message_citations"
    message_id = ref("messages", cascade=True)
    claim_id = ref("claims")
    passage_id = ref("source_passages")
    document_version_id = ref("document_versions")
    __table_args__ = (UniqueConstraint("message_id", "claim_id", "passage_id"),)


class Outbox(Base):
    __tablename__ = "outbox"
    run_id = ref("agent_runs", cascade=True)
    attempts = val(Integer, default=0)
    delivered = val(Boolean, default=False)
    next_attempt = val(DateTime(timezone=True), default=now)
    __table_args__ = (UniqueConstraint("run_id"),)


Index("search_person", Version.name, postgresql_ops={"name": "gin_trgm_ops"}, postgresql_using="gin")
