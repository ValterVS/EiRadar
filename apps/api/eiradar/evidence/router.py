from datetime import date, datetime
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, HTTPException, Query, Request, Response
from sqlalchemy import ColumnElement, Select, and_, exists, false, func, or_, select

from eiradar.accounts.router import Origin
from eiradar.accounts.schemas import ErrorBody
from eiradar.accounts.security import consume_attempt, current_user
from eiradar.db import Database
from eiradar.evidence.ledger import persist
from eiradar.evidence.models import (
    EconomicAmount,
    Evidence,
    EvidenceRevision,
    ProcessingJob,
    Source,
    SourcePolicy,
)
from eiradar.evidence.normalize import Amount, Country, Kind, PrivateRecord, parse_csv
from eiradar.evidence.schemas import (
    CollectionStats,
    ConfirmCsv,
    Coverage,
    CsvInput,
    CsvPreview,
    EvidenceDetail,
    EvidenceItem,
    EvidencePage,
    JobSummary,
    ManualInput,
    Related,
    RevisionItem,
    SourceSummary,
)

router = APIRouter(
    prefix="/api",
    tags=["evidence"],
    responses={code: {"model": ErrorBody} for code in (400, 401, 403, 404, 409, 422, 429)},
)
PageNumber = Annotated[int, Query(ge=1, le=500)]
PAGE_SIZE = 20
ACCOUNT_LIMIT = 5000


def public_policy() -> Select[tuple[int]]:
    return (
        select(SourcePolicy.version)
        .join(Source, Source.id == SourcePolicy.source_id)
        .where(
            Source.id == Evidence.source_id,
            Source.policy_version == SourcePolicy.version,
            SourcePolicy.governance == "authorized",
            SourcePolicy.share.is_(True),
            SourcePolicy.store.is_(True),
            SourcePolicy.commercial.is_(True),
        )
        .correlate(Evidence)
    )


def readable_revision() -> Select[tuple[int]]:
    return (
        select(SourcePolicy.version)
        .where(
            SourcePolicy.source_id == EvidenceRevision.source_id,
            SourcePolicy.version == EvidenceRevision.policy_version,
            SourcePolicy.share.is_(True),
            SourcePolicy.governance == "authorized",
        )
        .correlate(EvidenceRevision)
    )


def visible(owner: UUID) -> Select[tuple[Evidence, EvidenceRevision]]:
    return (
        select(Evidence, EvidenceRevision)
        .join(
            EvidenceRevision,
            and_(
                EvidenceRevision.evidence_id == Evidence.id,
                EvidenceRevision.number == Evidence.current_revision,
            ),
        )
        .where(
            or_(
                Evidence.owner_id == owner,
                and_(
                    exists(public_policy()),
                    exists(readable_revision()),
                    EvidenceRevision.expires_at > func.now(),
                ),
            )
        )
    )


def item(evidence: Evidence, revision: EvidenceRevision) -> EvidenceItem:
    return EvidenceItem(
        id=evidence.id,
        title=revision.title,
        localized_titles=revision.localized_titles,
        description=revision.description,
        country=revision.country,
        language=revision.language,
        kind=revision.kind,
        source_id=evidence.source_id,
        origin_label=revision.origin_label,
        published_on=revision.published_on,
        last_observed=evidence.last_observed,
        revision=revision.number,
    )


def source_summary(db: Database, source: Source, policy: SourcePolicy) -> SourceSummary:
    previous = db.scalar(
        select(ProcessingJob)
        .where(
            ProcessingJob.source_id == source.id,
            ProcessingJob.kind == "collect",
        )
        .order_by(ProcessingJob.created_at.desc(), ProcessingJob.id.desc())
        .limit(1)
    )
    coverage = None
    if previous is not None and previous.payload:
        coverage = Coverage(
            start=previous.payload["start"],
            end=previous.payload["end"],
            result=CollectionStats.model_validate(previous),
            requests=previous.request_count,
            pages=previous.checkpoint,
        )
    return SourceSummary(
        id=source.id,
        name=source.name,
        publisher=source.publisher,
        country=source.country,
        official_url=source.official_url,
        documentation_url=source.documentation_url,
        connector_version=source.connector_version,
        operation=source.operation,
        qualification=source.qualification,
        governance=policy.governance,
        review_reference=policy.review_reference,
        reviewed_at=policy.reviewed_at,
        license=policy.license,
        terms_url=policy.terms_url,
        attribution=policy.attribution,
        last_collection=coverage,
    )


@router.get("/sources", operation_id="listSources")
def list_sources(db: Database, request: Request) -> list[SourceSummary]:
    current_user(db, request)
    rows = db.execute(
        select(Source, SourcePolicy)
        .join(
            SourcePolicy,
            and_(
                SourcePolicy.source_id == Source.id,
                SourcePolicy.version == Source.policy_version,
            ),
        )
        .order_by(Source.name, Source.id)
        .limit(50)
    )
    return [source_summary(db, source, policy) for source, policy in rows]


@router.get("/evidence", operation_id="listEvidence")
def list_evidence(
    db: Database,
    request: Request,
    q: Annotated[str, Query(max_length=160)] = "",
    source: Annotated[str | None, Query(max_length=32)] = None,
    country: Country | None = None,
    kind: Kind | None = None,
    start: date | None = None,
    end: date | None = None,
    order: Literal["recent", "oldest", "observed"] = "recent",
    page: PageNumber = 1,
) -> EvidencePage:
    owner = current_user(db, request).id
    query = visible(owner)
    if q.strip():
        query = query.where(
            EvidenceRevision.search_document.op("@@")(func.plainto_tsquery("simple", q.strip()))
        )
    if source == "private":
        query = query.where(Evidence.owner_id == owner)
    elif source:
        query = query.where(Evidence.source_id == source)
    if country:
        query = query.where(EvidenceRevision.country == country)
    if kind:
        query = query.where(EvidenceRevision.kind == kind)
    if start and end and start > end:
        raise HTTPException(400, "invalid_input")
    if start:
        query = query.where(EvidenceRevision.published_on >= start)
    if end:
        query = query.where(EvidenceRevision.published_on <= end)
    timestamps: dict[str, ColumnElement[date | None] | ColumnElement[datetime]] = {
        "recent": EvidenceRevision.published_on.desc().nulls_last(),
        "oldest": EvidenceRevision.published_on.asc().nulls_last(),
        "observed": Evidence.last_observed.desc(),
    }
    rows = db.execute(
        query.order_by(timestamps[order], Evidence.id)
        .offset((page - 1) * PAGE_SIZE)
        .limit(PAGE_SIZE + 1)
    ).all()
    return EvidencePage(
        items=[item(e, r) for e, r in rows[:PAGE_SIZE]], page=page, has_more=len(rows) > PAGE_SIZE
    )


@router.get("/evidence/{evidence_id}", operation_id="getEvidence")
def detail(
    evidence_id: UUID,
    db: Database,
    request: Request,
    history: PageNumber = 1,
) -> EvidenceDetail:
    owner = current_user(db, request).id
    row = db.execute(visible(owner).where(Evidence.id == evidence_id)).first()
    if row is None:
        raise HTTPException(404, "evidence_not_found")
    evidence, revision = row
    history_query = select(EvidenceRevision).where(EvidenceRevision.evidence_id == evidence.id)
    if evidence.owner_id is None:
        history_query = history_query.where(
            exists(readable_revision()), EvidenceRevision.expires_at > func.now()
        )
    archive = db.scalars(
        history_query.order_by(EvidenceRevision.number.desc())
        .offset((history - 1) * PAGE_SIZE)
        .limit(PAGE_SIZE + 1)
    ).all()
    amounts = db.scalars(
        select(EconomicAmount)
        .where(
            EconomicAmount.evidence_id == evidence.id,
            EconomicAmount.revision == revision.number,
        )
        .order_by(EconomicAmount.position)
    ).all()
    related: list[Related] = []
    if evidence.family_key or revision.url:
        nearby = visible(owner).where(
            Evidence.id != evidence.id,
            or_(
                Evidence.family_key == evidence.family_key if evidence.family_key else false(),
                EvidenceRevision.url == revision.url if revision.url else false(),
            ),
        )
        for other, entry in db.execute(nearby.order_by(Evidence.id).limit(8)):
            relation: Literal["same_family", "possible_duplicate"] = (
                "same_family"
                if evidence.family_key and other.family_key == evidence.family_key
                else "possible_duplicate"
            )
            related.append(Related(id=other.id, title=entry.title, relation=relation))
    policy = (
        db.get(SourcePolicy, (revision.source_id, revision.policy_version))
        if revision.source_id
        else None
    )
    return EvidenceDetail(
        **item(evidence, revision).model_dump(),
        original_id=evidence.original_id,
        url=revision.url,
        event_on=revision.event_on,
        original_timestamp=revision.original_timestamp,
        region=revision.region,
        category=revision.category,
        procurement_type=revision.procurement_type,
        procurement_status=revision.procurement_status,
        buyer_id=revision.buyer_id,
        authorization=revision.authorization,
        family_key=evidence.family_key,
        expires_on=revision.expires_at.date() if revision.expires_at else None,
        missing=revision.missing,
        private=evidence.owner_id is not None,
        attribution=policy.attribution if policy else None,
        amounts=[Amount.model_validate(amount, from_attributes=True) for amount in amounts],
        history=[RevisionItem.model_validate(change) for change in archive[:PAGE_SIZE]],
        has_more_history=len(archive) > PAGE_SIZE,
        related=related,
    )


def import_owner(db: Database, request: Request, action: str) -> UUID:
    actor = current_user(db, request).id
    consume_attempt(db, action, str(actor), 30)
    return current_user(db, request, lock=True).id


def ensure_capacity(db: Database, owner: UUID, count: int) -> None:
    existing = db.scalar(
        select(func.count()).select_from(Evidence).where(Evidence.owner_id == owner)
    )
    active = db.scalars(
        select(ProcessingJob)
        .where(
            ProcessingJob.owner_id == owner,
            ProcessingJob.state.in_(("queued", "retry_wait", "running")),
        )
        .limit(11)
    ).all()
    outstanding = sum(len((job.payload or {}).get("rows", [])) - job.checkpoint for job in active)
    if len(active) >= 10 or (existing or 0) + outstanding + count > ACCOUNT_LIMIT:
        raise HTTPException(409, "evidence_capacity")


@router.post("/evidence", status_code=201, operation_id="createEvidence")
def create_evidence(
    record: ManualInput,
    db: Database,
    request: Request,
    origin: Origin,
) -> EvidenceItem:
    owner = import_owner(db, request, "evidence-create")
    ensure_capacity(db, owner, 1)
    private = PrivateRecord.model_validate(record.model_dump(exclude={"rights_confirmed"}))
    persist(db, private, owner_id=owner)
    evidence, revision = db.execute(
        visible(owner).where(
            Evidence.owner_id == owner,
            Evidence.original_id == record.original_id,
        )
    ).one()
    result = item(evidence, revision)
    db.commit()
    return result


@router.delete("/evidence/{evidence_id}", status_code=204, operation_id="deleteEvidence")
def delete_evidence(evidence_id: UUID, db: Database, request: Request, origin: Origin) -> Response:
    owner = current_user(db, request, lock=True).id
    evidence = db.scalar(
        select(Evidence)
        .where(Evidence.id == evidence_id, Evidence.owner_id == owner)
        .with_for_update()
    )
    if evidence is None:
        raise HTTPException(404, "evidence_not_found")
    db.delete(evidence)
    db.commit()
    return Response(status_code=204)


@router.post("/imports/preview", operation_id="previewImport")
def preview(data: CsvInput, db: Database, request: Request, origin: Origin) -> CsvPreview:
    owner = current_user(db, request).id
    consume_attempt(db, "import-preview", str(owner), 30)
    records, errors = parse_csv(data.csv, data.authorization)
    return CsvPreview(
        accepted=len(records),
        errors=errors,
        sample=[record.title or record.description for record in records[:5]],
    )


@router.post("/imports", status_code=202, operation_id="confirmImport")
def confirm(data: ConfirmCsv, db: Database, request: Request, origin: Origin) -> JobSummary:
    owner = import_owner(db, request, "import-confirm")
    existing = db.scalar(
        select(ProcessingJob).where(
            ProcessingJob.owner_id == owner,
            ProcessingJob.dedupe_key == data.idempotency_key,
        )
    )
    if existing:
        return JobSummary.model_validate(existing)
    records, errors = parse_csv(data.csv, data.authorization)
    if not records or (errors and not data.allow_partial):
        raise HTTPException(422, "invalid_import")
    ensure_capacity(db, owner, len(records))
    job = ProcessingJob(
        kind="import",
        owner_id=owner,
        dedupe_key=data.idempotency_key,
        payload={"rows": [record.model_dump(mode="json") for record in records]},
        rejected=len(errors),
        received=len(errors),
    )
    db.add(job)
    db.flush()
    result = JobSummary.model_validate(job)
    db.commit()
    return result


@router.get("/imports", operation_id="listImports")
def list_imports(db: Database, request: Request, page: PageNumber = 1) -> list[JobSummary]:
    owner = current_user(db, request).id
    jobs = db.scalars(
        select(ProcessingJob)
        .where(ProcessingJob.owner_id == owner)
        .order_by(ProcessingJob.created_at.desc(), ProcessingJob.id.desc())
        .offset((page - 1) * PAGE_SIZE)
        .limit(PAGE_SIZE)
    ).all()
    return [JobSummary.model_validate(job) for job in jobs]


@router.post("/imports/{job_id}/cancel", operation_id="cancelImport")
def cancel(job_id: UUID, db: Database, request: Request, origin: Origin) -> JobSummary:
    owner = current_user(db, request, lock=True).id
    job = db.scalar(
        select(ProcessingJob)
        .where(ProcessingJob.id == job_id, ProcessingJob.owner_id == owner)
        .with_for_update()
    )
    if job is None:
        raise HTTPException(404, "import_not_found")
    if job.state in {"queued", "retry_wait", "running"}:
        from eiradar.evidence.jobs import finish

        job.cancel_requested = True
        if job.state != "running":
            finish(db, job, "cancelled")
    result = JobSummary.model_validate(job)
    db.commit()
    return result
