"""Run with python -m eiradar.evidence.worker. Each effect is fenced by its current lease."""

import argparse
import json
import logging
import signal
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from threading import Event
from uuid import UUID

from pydantic import ValidationError
from sqlalchemy import func, select, text
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from eiradar.accounts.models import User
from eiradar.config import settings
from eiradar.db import engine
from eiradar.evidence.connectors import PAGE_SIZE, AcquisitionError, Window, fetch_page, normalize
from eiradar.evidence.governance import authorized, enqueue_collection, load_policy
from eiradar.evidence.jobs import Claim, claim_next, finish, keep_alive, owned, retry_or_fail
from eiradar.evidence.ledger import persist, purge_evidence
from eiradar.evidence.models import CollectionRequest, ProcessingJob, Source
from eiradar.evidence.normalize import PrivateRecord
from eiradar.maintenance import purge_expired

logger = logging.getLogger("eiradar.worker")
heartbeat_file = Path("/tmp/eiradar-worker-heartbeat")


def check_collection(db: Session, job: ProcessingJob) -> None:
    assert job.source_id is not None
    source, policy = load_policy(db, job.source_id, lock=True)
    if (
        not settings().external_collections
        or not authorized(source, policy)
        or job.policy_version != policy.version
        or (job.payload or {}).get("connector") != source.connector_version
    ):
        raise AcquisitionError("policy_changed")


def count(job: ProcessingJob, outcome: str) -> None:
    if outcome == "accepted":
        job.accepted += 1
    elif outcome == "revised":
        job.revised += 1
    else:
        job.duplicates += 1


def import_chunk(db: Session, job: ProcessingJob) -> bool:
    assert job.owner_id is not None and job.payload is not None
    entries = job.payload["rows"]
    chunk = entries[job.checkpoint : job.checkpoint + 10]
    for entry in chunk:
        count(job, persist(db, PrivateRecord.model_validate(entry), owner_id=job.owner_id, job=job))
    job.received += len(chunk)
    job.checkpoint += len(chunk)
    if job.checkpoint >= len(entries):
        job.complete = job.rejected == 0
        finish(db, job, "succeeded")
        return False
    keep_alive(job)
    return True


def process_step(claim: Claim) -> bool:
    with Session(engine()) as db, db.begin():
        owner = db.scalar(select(ProcessingJob.owner_id).where(ProcessingJob.id == claim.job_id))
        if owner is not None:
            db.scalar(select(User.id).where(User.id == owner).with_for_update())
        job = owned(db, claim)
        if job is None:
            return False
        if job.cancel_requested:
            finish(db, job, "cancelled")
            return False
        if job.kind == "import":
            return import_chunk(db, job)
        if job.kind == "maintenance":
            purge_expired(db)
            purge_evidence(db)
            job.complete = True
            finish(db, job, "succeeded")
            return False
        check_collection(db, job)
        assert job.source_id is not None and job.payload is not None
        registry, policy = load_policy(db, job.source_id)
        pilot = job.payload.get("pilot") is True
        if pilot and settings().external_schedule:
            raise AcquisitionError("invalid_pilot_configuration")
        request_limit = 1 if pilot else policy.request_limit
        page_size = 1 if pilot else min(PAGE_SIZE, policy.record_limit)
        if job.request_count >= request_limit or job.received + page_size > policy.record_limit:
            finish(db, job, "succeeded" if job.checkpoint else "failed", "limit_reached")
            return False
        if pilot or registry.qualification == "offline_validated":
            requests, records = db.execute(
                select(
                    func.coalesce(func.sum(ProcessingJob.request_count), 0),
                    func.coalesce(func.sum(ProcessingJob.received), 0),
                ).where(ProcessingJob.source_id == registry.id)
            ).one()
            if requests >= 20 or records + page_size > 200:
                finish(db, job, "failed", "pilot_budget_reached")
                return False
        source = job.source_id
        request_number = job.request_count + 1
        page_number = job.checkpoint + 1
        window = Window(
            date.fromisoformat(job.payload["start"]), date.fromisoformat(job.payload["end"])
        )
        job.request_count = request_number
        db.add(CollectionRequest(job_id=job.id, number=request_number, page=page_number))
        keep_alive(job)

    # The outbound call takes place outside the transaction.
    try:
        page = fetch_page(source, window, page_number, page_size)
    except AcquisitionError as error:
        with Session(engine()) as db, db.begin():
            job = owned(db, claim)
            if job is not None:
                request = db.get(CollectionRequest, (job.id, request_number))
                if request is not None:
                    request.outcome = error.code
                retry_or_fail(
                    db, job, error.code, error.retry and request_number < request_limit, error.delay
                )
        return False

    with Session(engine()) as db, db.begin():
        job = owned(db, claim)
        if job is None:
            return False
        request = db.get(CollectionRequest, (job.id, request_number))
        if request is not None:
            request.outcome = "received"
        if job.cancel_requested:
            finish(db, job, "cancelled")
            return False
        check_collection(db, job)
        _, policy = load_policy(db, source)
        remaining = policy.record_limit - job.received
        chosen = page.entries[:remaining]
        job.checkpoint = page_number
        job.received += len(chosen)
        for entry in chosen:
            try:
                record = normalize(source, entry)
            except (ValueError, KeyError, TypeError, StopIteration, ValidationError):
                job.rejected += 1
                continue
            count(job, persist(db, record, policy=policy, job=job))
        if page.blocked_continuation:
            finish(db, job, "failed", "unverified_continuation")
            return False
        if not page.more or len(chosen) < len(page.entries):
            job.complete = not page.more and len(chosen) == len(page.entries)
            finish(db, job, "succeeded", None if job.complete else "limit_reached")
            return False
        keep_alive(job)
        return True


def schedule(db: Session) -> None:
    # Serialize schedule decisions across worker processes, with a transaction-scoped lock.
    if not db.scalar(text("SELECT pg_try_advisory_xact_lock(62279201)")):
        return
    now = datetime.now(UTC)
    if not db.scalar(
        select(ProcessingJob.id)
        .where(
            ProcessingJob.kind == "maintenance",
            ProcessingJob.created_at > now - timedelta(days=1),
        )
        .limit(1)
    ):
        db.execute(insert(ProcessingJob).values(kind="maintenance").on_conflict_do_nothing())
    config = settings()
    if not config.external_collections or not config.external_schedule:
        return
    for source in db.scalars(
        select(Source)
        .where(
            Source.next_collection <= now,
            Source.operation == "ready",
            Source.interval_hours.is_not(None),
        )
        .order_by(Source.id)
        .with_for_update(skip_locked=True)
    ).all():
        assert source.interval_hours is not None
        end = now.date() - timedelta(days=1)
        try:
            enqueue_collection(db, source.id, Window(end, end))
        except AcquisitionError as error:
            logger.info(
                json.dumps({"event": "schedule_skipped", "source": source.id, "code": error.code})
            )
        source.next_collection = now + timedelta(hours=source.interval_hours)


def run_once(stop: Event, *, only: UUID | None = None) -> bool:
    with Session(engine()) as db, db.begin():
        if only is None:
            schedule(db)
        claim = claim_next(db, only=only)
    if claim is None:
        return False
    try:
        while not stop.is_set():
            heartbeat_file.touch()
            if not process_step(claim):
                break
        if stop.is_set():
            with Session(engine()) as db, db.begin():
                job = owned(db, claim)
                if job is not None:
                    retry_or_fail(db, job, "worker_shutdown", True, 0)
    except (AcquisitionError, SQLAlchemyError, ValueError) as error:
        with Session(engine()) as db, db.begin():
            job = owned(db, claim)
            if job is not None:
                code = error.code if isinstance(error, AcquisitionError) else "processing_failed"
                retry_or_fail(db, job, code, isinstance(error, SQLAlchemyError), 0)
    with Session(engine()) as db:
        job = db.get(ProcessingJob, claim.job_id)
        if job is not None:
            logger.info(
                json.dumps(
                    {
                        "event": "processing",
                        "job": str(job.id),
                        "source": job.source_id,
                        "kind": job.kind,
                        "state": job.state,
                        "attempt": job.attempt,
                        "requests": job.request_count,
                        "checkpoint": job.checkpoint,
                        "received": job.received,
                        "accepted": job.accepted,
                        "duplicates": job.duplicates,
                        "revised": job.revised,
                        "rejected": job.rejected,
                        "complete": job.complete,
                        "error": job.error_code,
                        "duration_ms": round(
                            (datetime.now(UTC) - job.created_at).total_seconds() * 1000
                        ),
                    }
                )
            )
    return True


def main() -> None:
    parser = argparse.ArgumentParser()
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--health", action="store_true")
    mode.add_argument("--pilot-job", type=UUID)
    args = parser.parse_args()
    if args.health:
        if (
            not heartbeat_file.exists()
            or datetime.now(UTC).timestamp() - heartbeat_file.stat().st_mtime > 30
        ):
            raise SystemExit(1)
        return
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    stop = Event()
    signal.signal(signal.SIGTERM, lambda *_: stop.set())
    signal.signal(signal.SIGINT, lambda *_: stop.set())
    if args.pilot_job:
        if not settings().external_collections or settings().external_schedule:
            parser.exit(1, "invalid_pilot_configuration\n")
        with Session(engine()) as db:
            job = db.get(ProcessingJob, args.pilot_job)
            if job is None or job.kind != "collect" or not (job.payload or {}).get("pilot"):
                parser.exit(1, "unknown_pilot_job\n")
        run_once(stop, only=args.pilot_job)
        return
    while not stop.is_set():
        try:
            if run_once(stop):
                continue
            heartbeat_file.touch()
            stop.wait(2)
        except SQLAlchemyError:
            logger.error(json.dumps({"event": "worker_database_unavailable"}))
            stop.wait(5)


if __name__ == "__main__":
    main()
