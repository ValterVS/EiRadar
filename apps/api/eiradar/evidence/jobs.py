from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

from sqlalchemy import and_, or_, select
from sqlalchemy.orm import Session

from eiradar.evidence.models import ProcessingAttempt, ProcessingJob

LEASE_SECONDS = 90
MAX_ATTEMPTS = 3


@dataclass(frozen=True)
class Claim:
    job_id: UUID
    lease: UUID


def finish(db: Session, job: ProcessingJob, outcome: str, error: str | None = None) -> None:
    job.state = outcome
    job.error_code = error
    job.lease = None
    job.lease_until = None
    now = datetime.now(UTC)
    attempt = db.get(ProcessingAttempt, (job.id, job.attempt))
    if attempt is not None and attempt.finished_at is None:
        attempt.finished_at = now
        attempt.outcome = error or outcome
    if outcome in {"succeeded", "failed", "cancelled"}:
        job.finished_at = now
        if job.kind == "import":
            job.payload = None


def claim_next(db: Session, *, only: UUID | None = None) -> Claim | None:
    now = datetime.now(UTC)
    query = (
        select(ProcessingJob)
        .where(
            or_(
                and_(
                    ProcessingJob.state.in_(("queued", "retry_wait")),
                    ProcessingJob.available_at <= now,
                ),
                and_(ProcessingJob.state == "running", ProcessingJob.lease_until <= now),
            )
        )
        .order_by(ProcessingJob.available_at, ProcessingJob.id)
        .limit(1)
        .with_for_update(skip_locked=True)
    )
    pilot = ProcessingJob.payload["pilot"].as_boolean()
    if only is None:
        query = query.where(pilot.is_not(True))
    else:
        query = query.where(
            ProcessingJob.id == only,
            ProcessingJob.kind == "collect",
            pilot.is_(True),
        )
    job = db.scalar(query)
    if job is None:
        return None
    if job.cancel_requested:
        finish(db, job, "cancelled")
        return None
    if job.state == "running":
        finish(db, job, "retry_wait" if job.attempt < MAX_ATTEMPTS else "failed", "lease_expired")
        if job.state == "failed":
            return None
    token = uuid4()
    job.state = "running"
    job.attempt += 1
    job.lease = token
    job.lease_until = now + timedelta(seconds=LEASE_SECONDS)
    db.add(ProcessingAttempt(job_id=job.id, number=job.attempt))
    return Claim(job.id, token)


def owned(db: Session, claim: Claim) -> ProcessingJob | None:
    job = db.scalar(
        select(ProcessingJob)
        .where(
            ProcessingJob.id == claim.job_id,
            ProcessingJob.lease == claim.lease,
            ProcessingJob.state == "running",
            ProcessingJob.lease_until > datetime.now(UTC),
        )
        .with_for_update()
    )
    return job


def keep_alive(job: ProcessingJob) -> None:
    job.lease_until = datetime.now(UTC) + timedelta(seconds=LEASE_SECONDS)


def retry_or_fail(db: Session, job: ProcessingJob, code: str, retry: bool, delay: int) -> None:
    if retry and job.attempt < MAX_ATTEMPTS:
        finish(db, job, "retry_wait", code)
        job.available_at = datetime.now(UTC) + timedelta(seconds=max(delay, 2**job.attempt * 5))
    else:
        finish(db, job, "failed", code)
