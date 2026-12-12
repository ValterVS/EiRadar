from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, HttpUrl
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from eiradar.config import settings
from eiradar.evidence.connectors import ENDPOINTS, AcquisitionError, Window
from eiradar.evidence.models import Evidence, ProcessingJob, Source, SourcePolicy

REVIEWED = {"offline_validated", "real_pilot_validated", "approved_with_limitations"}
ACTIVE = {"queued", "retry_wait", "running"}


class Review(BaseModel):
    model_config = ConfigDict(extra="forbid")
    governance: Literal["pending_review", "conditional", "authorized", "blocked", "revoked"]
    operation: Literal["disabled", "ready", "degraded", "paused", "unavailable"] = "disabled"
    qualification: Literal[
        "not_tested",
        "offline_validated",
        "real_pilot_validated",
        "approved_with_limitations",
        "failed",
    ] = "not_tested"
    terms_url: HttpUrl | None = None
    license: Annotated[str, Field(min_length=3, max_length=300)] | None = None
    attribution: Annotated[str, Field(min_length=3, max_length=500)] | None = None
    review_reference: Annotated[str, Field(min_length=8, max_length=500)]
    reviewed_by: Annotated[str, Field(min_length=3, max_length=100)]
    collect: bool = False
    commercial: bool = False
    store: bool = False
    share: bool = False
    retention_days: Annotated[int, Field(ge=1, le=3650)] = 30
    request_limit: Annotated[int, Field(ge=1, le=20)] = 2
    record_limit: Annotated[int, Field(ge=1, le=200)] = 20
    interval_hours: Annotated[int, Field(ge=24, le=720)] | None = None

    @classmethod
    def read(cls, path: Path) -> "Review":
        with path.open("rb") as document:
            return cls.model_validate_json(document.read(8193))


def authorized(source: Source, policy: SourcePolicy) -> bool:
    return (
        source.id in ENDPOINTS
        and source.operation == "ready"
        and source.qualification in REVIEWED
        and policy.governance == "authorized"
        and policy.collect
        and policy.commercial
        and policy.store
        and bool(policy.terms_url and policy.license and policy.attribution)
    )


def load_policy(db: Session, source_id: str, *, lock: bool = False) -> tuple[Source, SourcePolicy]:
    query = select(Source).where(Source.id == source_id)
    source = db.scalar(query.with_for_update() if lock else query)
    if source is None:
        raise AcquisitionError("unknown_source")
    policy = db.get(SourcePolicy, (source.id, source.policy_version))
    if policy is None:
        raise AcquisitionError("missing_policy")
    return source, policy


def review_source(db: Session, source_id: str, review: Review) -> None:
    source, previous = load_policy(db, source_id, lock=True)
    policy = SourcePolicy(
        **review.model_dump(
            mode="json",
            exclude={"operation", "qualification", "interval_hours"},
        ),
        source_id=source.id,
        version=previous.version + 1,
    )
    source.operation = review.operation
    source.qualification = review.qualification
    source.policy_version = policy.version
    if source.operation == "ready" and not authorized(source, policy):
        raise AcquisitionError("incomplete_policy")
    if review.interval_hours and (
        not authorized(source, policy) or source.qualification == "offline_validated"
    ):
        raise AcquisitionError("invalid_schedule")
    source.interval_hours = review.interval_hours
    source.next_collection = (
        datetime.now(UTC) + timedelta(hours=review.interval_hours)
        if review.interval_hours
        else None
    )
    db.add(policy)
    db.flush()
    if (
        policy.governance == "revoked"
        or not policy.store
        or policy.retention_days < previous.retention_days
    ):
        db.execute(delete(Evidence).where(Evidence.source_id == source.id))


def enqueue_collection(
    db: Session, source_id: str, window: Window, *, pilot: bool = False
) -> ProcessingJob:
    source, policy = load_policy(db, source_id, lock=True)
    if not settings().external_collections or not authorized(source, policy):
        raise AcquisitionError("source_not_authorized")
    if pilot and (settings().external_schedule or window.start != window.end):
        raise AcquisitionError("invalid_pilot_configuration")
    last = db.scalar(
        select(ProcessingJob)
        .where(ProcessingJob.source_id == source.id)
        .order_by(ProcessingJob.created_at.desc(), ProcessingJob.id.desc())
        .limit(1)
    )
    if last and (
        last.state in ACTIVE or last.created_at > datetime.now(UTC) - timedelta(minutes=15)
    ):
        raise AcquisitionError("source_cooldown")
    job = ProcessingJob(
        kind="collect",
        source_id=source.id,
        policy_version=policy.version,
        payload={
            "start": window.start.isoformat(),
            "end": window.end.isoformat(),
            "connector": source.connector_version,
            "pilot": pilot,
        },
    )
    db.add(job)
    db.flush()
    return job
