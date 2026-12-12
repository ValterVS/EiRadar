from datetime import date, datetime
from decimal import Decimal
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import (
    CheckConstraint,
    Computed,
    Date,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB, TSVECTOR
from sqlalchemy.orm import Mapped, mapped_column

from eiradar.db import Base


class Source(Base):
    __tablename__ = "sources"
    __table_args__ = (
        CheckConstraint(
            "operation IN ('disabled','ready','degraded','paused','unavailable')",
            name="source_operation",
        ),
        CheckConstraint(
            "qualification IN ('not_tested','offline_validated','real_pilot_validated',"
            "'approved_with_limitations','failed')",
            name="source_qualification",
        ),
    )

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    name: Mapped[str] = mapped_column(String(100))
    publisher: Mapped[str] = mapped_column(String(160))
    country: Mapped[str] = mapped_column(String(2))
    official_url: Mapped[str] = mapped_column(String(500))
    documentation_url: Mapped[str] = mapped_column(String(500))
    connector_version: Mapped[str] = mapped_column(String(20))
    qualification: Mapped[str] = mapped_column(String(32))
    operation: Mapped[str] = mapped_column(String(16))
    policy_version: Mapped[int]
    interval_hours: Mapped[int | None]
    next_collection: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class SourcePolicy(Base):
    __tablename__ = "source_policies"
    __table_args__ = (
        CheckConstraint(
            "governance IN ('pending_review','conditional','authorized','blocked','revoked')",
            name="source_governance",
        ),
        CheckConstraint("retention_days BETWEEN 1 AND 3650", name="source_retention"),
        CheckConstraint("request_limit BETWEEN 1 AND 20", name="source_request_limit"),
        CheckConstraint("record_limit BETWEEN 1 AND 200", name="source_record_limit"),
    )

    source_id: Mapped[str] = mapped_column(ForeignKey("sources.id"), primary_key=True)
    version: Mapped[int] = mapped_column(primary_key=True)
    governance: Mapped[str] = mapped_column(String(20))
    terms_url: Mapped[str | None] = mapped_column(String(500))
    license: Mapped[str | None] = mapped_column(String(300))
    attribution: Mapped[str | None] = mapped_column(String(500))
    review_reference: Mapped[str] = mapped_column(String(500))
    reviewed_by: Mapped[str] = mapped_column(String(100))
    collect: Mapped[bool] = mapped_column(default=False)
    commercial: Mapped[bool] = mapped_column(default=False)
    store: Mapped[bool] = mapped_column(default=False)
    share: Mapped[bool] = mapped_column(default=False)
    retention_days: Mapped[int]
    request_limit: Mapped[int]
    record_limit: Mapped[int]
    reviewed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class Evidence(Base):
    __tablename__ = "evidence"
    __table_args__ = (
        CheckConstraint("(owner_id IS NULL) <> (source_id IS NULL)", name="evidence_scope"),
        UniqueConstraint(
            "owner_id",
            "source_id",
            "original_id",
            name="evidence_identity",
            postgresql_nulls_not_distinct=True,
        ),
        Index("ix_evidence_family", "family_key"),
        Index("ix_evidence_owner", "owner_id", "id"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    owner_id: Mapped[UUID | None] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    source_id: Mapped[str | None] = mapped_column(ForeignKey("sources.id"))
    original_id: Mapped[str] = mapped_column(String(255))
    family_key: Mapped[str | None] = mapped_column(String(255))
    current_revision: Mapped[int] = mapped_column(default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    last_observed: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class ProcessingJob(Base):
    __tablename__ = "processing_jobs"
    __table_args__ = (
        CheckConstraint(
            "state IN ('queued','running','retry_wait','succeeded','failed','cancelled')",
            name="job_state",
        ),
        CheckConstraint(
            "(kind = 'import' AND owner_id IS NOT NULL AND source_id IS NULL) OR "
            "(kind = 'collect' AND source_id IS NOT NULL AND owner_id IS NULL) OR "
            "(kind = 'maintenance' AND source_id IS NULL AND owner_id IS NULL)",
            name="job_scope",
        ),
        ForeignKeyConstraint(
            ["source_id", "policy_version"],
            ["source_policies.source_id", "source_policies.version"],
        ),
        UniqueConstraint("owner_id", "dedupe_key", name="job_import_idempotency"),
        Index("ix_jobs_claim", "state", "available_at", "id"),
        Index("ix_jobs_account", "owner_id", "created_at"),
        Index(
            "ix_jobs_one_collection",
            "source_id",
            unique=True,
            postgresql_where=text(
                "kind = 'collect' AND state IN ('queued','running','retry_wait')"
            ),
        ),
        Index(
            "ix_jobs_one_maintenance",
            "kind",
            unique=True,
            postgresql_where=text(
                "kind = 'maintenance' AND state IN ('queued','running','retry_wait')"
            ),
        ),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    kind: Mapped[str] = mapped_column(String(16))
    owner_id: Mapped[UUID | None] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    source_id: Mapped[str | None] = mapped_column(ForeignKey("sources.id"))
    policy_version: Mapped[int | None]
    dedupe_key: Mapped[UUID | None]
    payload: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    state: Mapped[str] = mapped_column(String(12), default="queued")
    checkpoint: Mapped[int] = mapped_column(default=0)
    attempt: Mapped[int] = mapped_column(default=0)
    cancel_requested: Mapped[bool] = mapped_column(default=False)
    lease: Mapped[UUID | None]
    lease_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    available_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    error_code: Mapped[str | None] = mapped_column(String(40))
    request_count: Mapped[int] = mapped_column(default=0)
    received: Mapped[int] = mapped_column(default=0)
    accepted: Mapped[int] = mapped_column(default=0)
    revised: Mapped[int] = mapped_column(default=0)
    duplicates: Mapped[int] = mapped_column(default=0)
    rejected: Mapped[int] = mapped_column(default=0)
    complete: Mapped[bool] = mapped_column(default=False)


class ProcessingAttempt(Base):
    __tablename__ = "processing_attempts"

    job_id: Mapped[UUID] = mapped_column(
        ForeignKey("processing_jobs.id", ondelete="CASCADE"), primary_key=True
    )
    number: Mapped[int] = mapped_column(primary_key=True)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    outcome: Mapped[str | None] = mapped_column(String(40))


class CollectionRequest(Base):
    __tablename__ = "collection_requests"

    job_id: Mapped[UUID] = mapped_column(
        ForeignKey("processing_jobs.id", ondelete="CASCADE"), primary_key=True
    )
    number: Mapped[int] = mapped_column(primary_key=True)
    page: Mapped[int]
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    outcome: Mapped[str | None] = mapped_column(String(40))


class EvidenceRevision(Base):
    __tablename__ = "evidence_revisions"
    __table_args__ = (
        ForeignKeyConstraint(
            ["source_id", "policy_version"],
            ["source_policies.source_id", "source_policies.version"],
        ),
        Index("ix_evidence_dates", "published_on"),
        Index("ix_evidence_search", "search_document", postgresql_using="gin"),
    )

    evidence_id: Mapped[UUID] = mapped_column(
        ForeignKey("evidence.id", ondelete="CASCADE"), primary_key=True
    )
    number: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str | None] = mapped_column(String(300))
    localized_titles: Mapped[dict[str, str] | None] = mapped_column(JSONB)
    description: Mapped[str | None] = mapped_column(Text)
    search_document: Mapped[str] = mapped_column(
        TSVECTOR,
        Computed(
            "to_tsvector('simple'::regconfig, coalesce(title, '') || ' ' || "
            "coalesce(description, ''))",
            persisted=True,
        ),
    )
    origin_label: Mapped[str] = mapped_column(String(160))
    url: Mapped[str | None] = mapped_column(String(1000))
    kind: Mapped[str] = mapped_column(String(30))
    language: Mapped[str | None] = mapped_column(String(12))
    country: Mapped[str | None] = mapped_column(String(2))
    region: Mapped[str | None] = mapped_column(String(120))
    published_on: Mapped[date | None] = mapped_column(Date)
    original_timestamp: Mapped[str | None] = mapped_column(String(45))
    event_on: Mapped[date | None] = mapped_column(Date)
    procurement_type: Mapped[str | None] = mapped_column(String(120))
    category: Mapped[str | None] = mapped_column(String(120))
    procurement_status: Mapped[str | None] = mapped_column(String(80))
    buyer_id: Mapped[str | None] = mapped_column(String(160))
    authorization: Mapped[str | None] = mapped_column(String(500))
    content_hash: Mapped[str] = mapped_column(String(64))
    processing_version: Mapped[str] = mapped_column(String(20))
    missing: Mapped[list[str]] = mapped_column(JSONB)
    changed: Mapped[list[str]] = mapped_column(JSONB)
    source_id: Mapped[str | None]
    policy_version: Mapped[int | None]
    job_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("processing_jobs.id", ondelete="SET NULL")
    )
    observed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), index=True)


class EconomicAmount(Base):
    __tablename__ = "evidence_amounts"
    __table_args__ = (
        ForeignKeyConstraint(
            ["evidence_id", "revision"],
            ["evidence_revisions.evidence_id", "evidence_revisions.number"],
            ondelete="CASCADE",
        ),
        CheckConstraint("amount >= 0", name="evidence_nonnegative_amount"),
    )

    evidence_id: Mapped[UUID] = mapped_column(primary_key=True)
    revision: Mapped[int] = mapped_column(primary_key=True)
    position: Mapped[int] = mapped_column(primary_key=True)
    meaning: Mapped[str] = mapped_column(String(16))
    amount: Mapped[Decimal] = mapped_column(Numeric(24, 6))
    currency: Mapped[str] = mapped_column(String(3))
    reference_on: Mapped[date | None] = mapped_column(Date)
    contract_id: Mapped[str | None] = mapped_column(String(160))
