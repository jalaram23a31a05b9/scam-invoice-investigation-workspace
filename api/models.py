"""Postgres schema. Tenant FKs include the workspace, even when IDs are UUIDs."""

from datetime import datetime, timezone
from uuid import uuid4

from pgvector.sqlalchemy import Vector
from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import (
    DeclarativeBase,
    declared_attr,
    relationship,
)
from sqlalchemy.orm import mapped_column as col


def now():
    return datetime.now(timezone.utc)


class Base(DeclarativeBase):
    id = col(Uuid, primary_key=True, default=uuid4)
    created_at = col(DateTime(timezone=True), default=now, nullable=False, index=True)


class User(Base):
    __tablename__ = "users"
    email = col(String(254), unique=True, nullable=False)
    name = col(String(80), nullable=False)
    password_hash = col(Text, nullable=False)
    memberships = relationship("Member", back_populates="user")


class Workspace(Base):
    __tablename__ = "workspaces"
    name = col(String(100), nullable=False)


class Role(Base):
    __tablename__ = "roles"
    name = col(String(20), unique=True, nullable=False)


class Member(Base):
    __tablename__ = "memberships"
    workspace_id = col(ForeignKey("workspaces.id"), nullable=False, index=True)
    user_id = col(ForeignKey("users.id"), nullable=False, index=True)
    role = col(ForeignKey("roles.name"), nullable=False)
    user = relationship("User", back_populates="memberships")
    __table_args__ = (UniqueConstraint("workspace_id", "user_id"),)


class Login(Base):
    __tablename__ = "sessions"
    user_id = col(ForeignKey("users.id"), nullable=False, index=True)
    expires = col(DateTime(timezone=True), nullable=False, index=True)
    revoked = col(Boolean, default=False, nullable=False)


class Limit(Base):
    __tablename__ = "rate_limits"
    key = col(String(90), nullable=False, unique=True)
    hits = col(Integer, nullable=False)
    until = col(DateTime(timezone=True), nullable=False, index=True)


def ref(field, table):
    return ForeignKeyConstraint(["workspace_id", field], [table + ".workspace_id", table + ".id"])


class Tenant(Base):
    __abstract__ = True
    workspace_id = col(ForeignKey("workspaces.id"), index=True, nullable=False)

    @declared_attr.directive
    def __table_args__(cls):
        return (
            UniqueConstraint("workspace_id", "id"),
            *getattr(cls, "constraints", ()),
        )


class File(Tenant):
    __tablename__ = "files"
    key = col(String(80), nullable=False, unique=True)
    media = col(String(60), nullable=False)
    size = col(Integer, nullable=False)
    digest = col(String(64), nullable=False)
    actor = col(ForeignKey("users.id"), nullable=False)


class Vendor(Tenant):
    __tablename__ = "vendors"
    name = col(String(180), nullable=False)
    normalized = col(String(180), nullable=False)
    constraints = (UniqueConstraint("workspace_id", "normalized"),)


class Baseline(Tenant):
    __tablename__ = "vendor_baselines"
    vendor_id = col(Uuid, index=True, nullable=False)
    actor = col(ForeignKey("users.id"), nullable=False)
    details = col(JSONB, nullable=False)
    constraints = (ref("vendor_id", "vendors"),)


class Invoice(Tenant):
    __tablename__ = "invoices"
    file_id = col(Uuid, nullable=False)
    vendor_id = col(Uuid, index=True)
    actor = col(ForeignKey("users.id"), nullable=False)
    request_key = col(String(100), nullable=False)
    number = col(String(100))
    currency = col(String(3))
    amount = col(Numeric(18, 4))
    status = col(String(30), nullable=False, default="queued")
    error = col(String(200))
    revision = col(Integer, nullable=False, default=1)
    accepted = col(Boolean, default=False, nullable=False)
    constraints = (
        ref("file_id", "files"),
        ref("vendor_id", "vendors"),
        UniqueConstraint("workspace_id", "actor", "request_key"),
        Index("invoice_match", "workspace_id", "vendor_id", "number"),
    )
    results = relationship("Analysis", back_populates="invoice")


class Revision(Tenant):
    __tablename__ = "invoice_revisions"
    invoice_id = col(Uuid, nullable=False, index=True)
    version = col(Integer, nullable=False)
    actor = col(ForeignKey("users.id"), nullable=False)
    fields = col(JSONB, nullable=False)
    reason = col(String(500), nullable=False)
    constraints = (
        ref("invoice_id", "invoices"),
        UniqueConstraint("workspace_id", "invoice_id", "version"),
    )


class Analysis(Tenant):
    __tablename__ = "analysis_results"
    invoice_id = col(Uuid, nullable=False, index=True)
    version = col(Integer, nullable=False)
    policy = col(String(48), nullable=False)
    score = col(Integer)
    band = col(String(12))
    assessment = col(JSONB, nullable=False)
    invoice = relationship("Invoice", back_populates="results")
    constraints = (
        ref("invoice_id", "invoices"),
        UniqueConstraint("workspace_id", "invoice_id", "version"),
        CheckConstraint("score BETWEEN 0 AND 100"),
    )


class Indicator(Tenant):
    __tablename__ = "risk_indicators"
    analysis_id = col(Uuid, index=True, nullable=False)
    code = col(String(60), nullable=False)
    points = col(Integer, nullable=False)
    explanation = col(Text, nullable=False)
    action = col(Text, nullable=False)
    sources = col(JSONB, nullable=False)
    constraints = (ref("analysis_id", "analysis_results"),)


class Case(Tenant):
    __tablename__ = "investigations"
    title = col(String(150), nullable=False)
    status = col(String(30), nullable=False, default="open", index=True)
    version = col(Integer, nullable=False, default=1)
    actor = col(ForeignKey("users.id"), nullable=False)
    updated = col(DateTime(timezone=True), default=now, nullable=False)


class Link(Tenant):
    __tablename__ = "investigation_invoices"
    case_id = col(Uuid, nullable=False, index=True)
    invoice_id = col(Uuid, nullable=False, index=True)
    constraints = (
        ref("case_id", "investigations"),
        ref("invoice_id", "invoices"),
        UniqueConstraint("workspace_id", "case_id", "invoice_id"),
    )


class Note(Tenant):
    __tablename__ = "investigation_notes"
    case_id = col(Uuid, index=True, nullable=False)
    actor = col(ForeignKey("users.id"), nullable=False)
    kind = col(String(32), nullable=False, default="note")
    body = col(Text, nullable=False)
    constraints = (ref("case_id", "investigations"),)


class Evidence(Tenant):
    __tablename__ = "evidence_files"
    case_id = col(Uuid, index=True, nullable=False)
    file_id = col(Uuid, nullable=False)
    label = col(String(160), nullable=False)
    constraints = (ref("case_id", "investigations"), ref("file_id", "files"))


class Report(Tenant):
    __tablename__ = "reports"
    case_id = col(Uuid, index=True, nullable=False)
    file_id = col(Uuid, nullable=False)
    version = col(Integer, nullable=False)
    constraints = (ref("case_id", "investigations"), ref("file_id", "files"))


class Chunk(Tenant):
    __tablename__ = "document_chunks"
    invoice_id = col(Uuid, index=True)
    case_id = col(Uuid, index=True)
    version = col(Integer, nullable=False)
    source = col(String(180), nullable=False)
    body = col(Text, nullable=False)
    embedding = col(Vector(384), nullable=False)
    constraints = (
        ref("invoice_id", "invoices"),
        ref("case_id", "investigations"),
        CheckConstraint("num_nonnulls(invoice_id,case_id)=1"),
    )


class Conversation(Tenant):
    __tablename__ = "chat_conversations"
    actor = col(ForeignKey("users.id"), nullable=False, index=True)
    case_id = col(Uuid)
    invoices = col(JSONB, nullable=False)
    constraints = (ref("case_id", "investigations"),)


class Message(Tenant):
    __tablename__ = "chat_messages"
    conversation_id = col(Uuid, nullable=False, index=True)
    role = col(String(16), nullable=False)
    body = col(Text, nullable=False)
    sources = col(JSONB, nullable=False)
    constraints = (ref("conversation_id", "chat_conversations"),)


class Audit(Tenant):
    __tablename__ = "audit_logs"
    actor = col(ForeignKey("users.id"), nullable=False)
    action = col(String(100), nullable=False)
    target = col(Uuid)


class Notification(Tenant):
    __tablename__ = "notifications"
    actor = col(ForeignKey("users.id"), nullable=False, index=True)
    body = col(String(220), nullable=False)
    invoice_id = col(Uuid, nullable=False)
    seen = col(Boolean, default=False, nullable=False)
    constraints = (ref("invoice_id", "invoices"),)


class Job(Base):
    __tablename__ = "processing_jobs"
    workspace_id = col(ForeignKey("workspaces.id"), nullable=False)
    invoice_id = col(Uuid, nullable=False)
    version = col(Integer, nullable=False)
    attempts = col(Integer, nullable=False, default=0)
    ready = col(DateTime(timezone=True), nullable=False, index=True, default=now)
    lease = col(Uuid)
    __table_args__ = (
        ref("invoice_id", "invoices"),
        UniqueConstraint("invoice_id", "version"),
    )
