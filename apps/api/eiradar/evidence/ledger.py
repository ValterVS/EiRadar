from datetime import UTC, datetime, timedelta
from typing import Literal
from uuid import UUID

from sqlalchemy import delete, select, tuple_
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from eiradar.evidence.models import (
    EconomicAmount,
    Evidence,
    EvidenceRevision,
    ProcessingJob,
    SourcePolicy,
)
from eiradar.evidence.normalize import Record, digest

VERSION = "1"


def persist(
    db: Session,
    record: Record,
    *,
    owner_id: UUID | None = None,
    policy: SourcePolicy | None = None,
    job: ProcessingJob | None = None,
) -> Literal["accepted", "revised", "duplicate"]:
    now = datetime.now(UTC)
    source = policy.source_id if policy else None
    if (owner_id is None) == (source is None):
        raise ValueError("evidence_scope")
    identity = insert(Evidence).values(
        owner_id=owner_id,
        source_id=source,
        original_id=record.original_id,
        family_key=record.family_key if policy else None,
    )
    db.execute(identity.on_conflict_do_nothing(constraint="evidence_identity"))
    evidence = db.scalar(
        select(Evidence)
        .where(
            Evidence.owner_id == owner_id,
            Evidence.source_id == source,
            Evidence.original_id == record.original_id,
        )
        .with_for_update()
    )
    if evidence is None:
        raise RuntimeError("evidence_missing")
    content_hash = digest(record)
    previous = db.get(EvidenceRevision, (evidence.id, evidence.current_revision))
    evidence.last_observed = now
    policy_version = policy.version if policy else None
    if (
        previous
        and previous.content_hash == content_hash
        and previous.policy_version == policy_version
    ):
        return "duplicate"
    payload = record.model_dump(exclude={"amounts", "original_id", "family_key"})
    change = [
        key
        for key, value in payload.items()
        if previous is not None and getattr(previous, key) != value
    ]
    if previous and previous.policy_version != policy_version:
        change.append("policy_version")
    if previous and policy and evidence.family_key != record.family_key:
        change.append("family_key")
    if previous:
        old_amounts = db.scalars(
            select(EconomicAmount)
            .where(
                EconomicAmount.evidence_id == evidence.id,
                EconomicAmount.revision == previous.number,
            )
            .order_by(EconomicAmount.position)
        ).all()
        if [
            (a.meaning, a.amount, a.currency, a.reference_on, a.contract_id) for a in old_amounts
        ] != [
            (a.meaning, a.amount, a.currency, a.reference_on, a.contract_id) for a in record.amounts
        ]:
            change.append("amounts")
    evidence.current_revision += 1
    if policy:
        evidence.family_key = record.family_key
    revision = EvidenceRevision(
        **payload,
        evidence_id=evidence.id,
        number=evidence.current_revision,
        source_id=source,
        policy_version=policy_version,
        job_id=job.id if job else None,
        processing_version=VERSION,
        content_hash=content_hash,
        missing=record.missing_fields(),
        changed=change,
        observed_at=now,
        expires_at=now + timedelta(days=policy.retention_days) if policy else None,
    )
    db.add(revision)
    db.flush()
    db.add_all(
        [
            EconomicAmount(
                **amount.model_dump(),
                evidence_id=evidence.id,
                revision=revision.number,
                position=index,
            )
            for index, amount in enumerate(record.amounts)
        ]
    )
    return "revised" if previous else "accepted"


def purge_evidence(db: Session) -> None:
    now = datetime.now(UTC)
    expired = select(EvidenceRevision.evidence_id, EvidenceRevision.number).where(
        EvidenceRevision.expires_at <= now
    )
    db.execute(delete(Evidence).where(tuple_(Evidence.id, Evidence.current_revision).in_(expired)))
    db.execute(delete(EvidenceRevision).where(EvidenceRevision.expires_at <= now))
