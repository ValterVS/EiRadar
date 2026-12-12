from datetime import date, datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from eiradar.evidence.normalize import Amount, PrivateRecord, RowError


class JobSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    state: Literal["queued", "running", "retry_wait", "succeeded", "failed", "cancelled"]
    created_at: datetime
    finished_at: datetime | None
    received: int
    accepted: int
    revised: int
    duplicates: int
    rejected: int
    complete: bool
    cancel_requested: bool
    error_code: str | None


class CollectionStats(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    state: str
    received: int
    accepted: int
    revised: int
    duplicates: int
    rejected: int
    complete: bool


class Coverage(BaseModel):
    start: date
    end: date
    result: CollectionStats
    requests: int
    pages: int


class SourceSummary(BaseModel):
    id: str
    name: str
    publisher: str
    country: str
    official_url: str
    documentation_url: str
    connector_version: str
    operation: str
    qualification: str
    governance: str
    review_reference: str
    reviewed_at: datetime
    license: str | None
    terms_url: str | None
    attribution: str | None
    last_collection: Coverage | None


class EvidenceItem(BaseModel):
    id: UUID
    title: str | None
    localized_titles: dict[str, str] | None
    description: str | None
    source_id: str | None
    origin_label: str
    published_on: date | None
    country: str | None
    kind: str
    language: str | None
    last_observed: datetime
    revision: int


class EvidencePage(BaseModel):
    items: list[EvidenceItem]
    page: int
    has_more: bool


class RevisionItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    number: int
    title: str | None
    localized_titles: dict[str, str] | None
    description: str | None
    observed_at: datetime
    changed: list[str]
    content_hash: str
    processing_version: str
    policy_version: int | None


class Related(BaseModel):
    id: UUID
    title: str | None
    relation: Literal["same_family", "possible_duplicate"]


class EvidenceDetail(EvidenceItem):
    original_id: str
    url: str | None
    event_on: date | None
    original_timestamp: str | None
    region: str | None
    category: str | None
    procurement_type: str | None
    procurement_status: str | None
    buyer_id: str | None
    authorization: str | None
    family_key: str | None
    expires_on: date | None
    missing: list[str]
    amounts: list[Amount]
    history: list[RevisionItem]
    has_more_history: bool
    related: list[Related]
    private: bool
    attribution: str | None


class ManualInput(PrivateRecord):
    rights_confirmed: Literal[True]


class CsvInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    csv: Annotated[str, Field(min_length=1, max_length=65536)]
    authorization: Annotated[str, Field(min_length=8, max_length=500)]
    rights_confirmed: Literal[True]


class ConfirmCsv(CsvInput):
    idempotency_key: UUID
    allow_partial: bool = False


class CsvPreview(BaseModel):
    accepted: int
    errors: list[RowError]
    sample: list[str | None]
