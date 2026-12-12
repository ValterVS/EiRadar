"""Manage trusted source policies and collection jobs using database credentials."""

import argparse
import json
from datetime import date
from pathlib import Path
from uuid import UUID

from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from eiradar.db import engine
from eiradar.evidence.connectors import AcquisitionError, Window
from eiradar.evidence.governance import Review, enqueue_collection, review_source
from eiradar.evidence.jobs import finish
from eiradar.evidence.models import CollectionRequest, ProcessingAttempt, ProcessingJob
from eiradar.evidence.schemas import JobSummary


def main() -> None:
    parser = argparse.ArgumentParser()
    commands = parser.add_subparsers(dest="command", required=True)
    review = commands.add_parser("review")
    review.add_argument("source")
    review.add_argument("file", type=Path)
    queue = commands.add_parser("enqueue")
    queue.add_argument("source")
    queue.add_argument("start", type=date.fromisoformat)
    queue.add_argument("end", type=date.fromisoformat)
    for name in ("inspect", "cancel"):
        operation = commands.add_parser(name)
        operation.add_argument("job", type=UUID)
    args = parser.parse_args()
    try:
        with Session(engine()) as db, db.begin():
            if args.command == "review":
                review_source(db, args.source, Review.read(args.file))
                print(json.dumps({"source": args.source, "state": "review_recorded"}))
            elif args.command == "enqueue":
                job = enqueue_collection(db, args.source, Window(args.start, args.end))
                print(JobSummary.model_validate(job).model_dump_json())
            else:
                query = select(ProcessingJob).where(
                    ProcessingJob.id == args.job, ProcessingJob.owner_id.is_(None)
                )
                selected = db.scalar(query.with_for_update() if args.command == "cancel" else query)
                if selected is None:
                    raise AcquisitionError("unknown_job")
                job = selected
                if args.command == "cancel" and job.state in ("queued", "retry_wait", "running"):
                    job.cancel_requested = True
                    if job.state != "running":
                        finish(db, job, "cancelled")
                requests = db.scalars(
                    select(CollectionRequest)
                    .where(
                        CollectionRequest.job_id == job.id,
                    )
                    .order_by(CollectionRequest.number)
                ).all()
                attempts = db.scalars(
                    select(ProcessingAttempt)
                    .where(
                        ProcessingAttempt.job_id == job.id,
                    )
                    .order_by(ProcessingAttempt.number)
                ).all()
                print(
                    json.dumps(
                        {
                            **JobSummary.model_validate(job).model_dump(mode="json"),
                            "source": job.source_id,
                            "pages": job.checkpoint,
                            "requests": [
                                {
                                    "number": call.number,
                                    "page": call.page,
                                    "outcome": call.outcome or "reserved_or_interrupted",
                                }
                                for call in requests
                            ],
                            "attempts": [
                                {"number": run.number, "outcome": run.outcome} for run in attempts
                            ],
                        }
                    )
                )
    except AcquisitionError as error:
        parser.exit(1, f"{error.code}\n")
    except (OSError, ValidationError, ValueError):
        parser.exit(1, "invalid_operational_input\n")


if __name__ == "__main__":
    main()
