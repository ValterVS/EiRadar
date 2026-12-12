"""Deterministic normalization shared by private imports and source adapters."""

import csv
import io
import re
import unicodedata
from datetime import date, datetime
from decimal import Decimal
from hashlib import sha256
from html.parser import HTMLParser
from typing import Annotated, Literal, Self
from urllib.parse import urlsplit, urlunsplit

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator, model_validator

Kind = Literal[
    "observed_fact",
    "third_party_claim",
    "opinion",
    "inference",
    "hypothesis",
    "estimate",
    "calculation",
    "ai_generated",
    "unknown",
]
Meaning = Literal["estimated", "budget", "awarded", "homologated", "contract", "paid"]
LanguageTag = Annotated[str, Field(pattern=r"^[A-Za-z]{2,3}(?:-[A-Za-z0-9]{2,8})?$")]
LocalizedTitles = Annotated[
    dict[LanguageTag, Annotated[str, Field(max_length=300)]], Field(max_length=32)
]
Country = Annotated[str, Field(pattern=r"^[A-Z]{2}$")]
Currency = Annotated[str, Field(pattern=r"^[A-Z]{3}$")]
MAX_CSV_BYTES = 64 * 1024
MAX_CSV_ROWS = 200


class TextExtractor(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.pieces: list[str] = []
        self.hidden = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in {"script", "style", "template"}:
            self.hidden += 1
        elif tag in {"p", "div", "br", "li", "tr", "section"}:
            self.pieces.append(" ")

    def handle_endtag(self, tag: str) -> None:
        if tag in {"script", "style", "template"}:
            self.hidden = max(0, self.hidden - 1)
        elif tag in {"p", "div", "li", "tr", "section"}:
            self.pieces.append(" ")

    def handle_data(self, data: str) -> None:
        if not self.hidden:
            self.pieces.append(data)


def clean_text(value: str) -> str:
    if "<" in value:
        parser = TextExtractor()
        parser.feed(value)
        parser.close()
        value = "".join(parser.pieces)
    value = unicodedata.normalize("NFC", value)
    value = "".join(
        " " if character.isspace() else character
        for character in value
        if character.isspace() or unicodedata.category(character) not in {"Cc", "Cf"}
    )
    return " ".join(value.split())


class Amount(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)

    meaning: Meaning
    amount: Annotated[Decimal, Field(ge=0, max_digits=24, decimal_places=6)]
    currency: Currency
    reference_on: date | None = None
    contract_id: Annotated[str, Field(max_length=160)] | None = None


class Record(BaseModel):
    model_config = ConfigDict(extra="forbid")

    original_id: Annotated[str, Field(min_length=1, max_length=255)]
    title: Annotated[str, Field(max_length=300)] | None = None
    localized_titles: LocalizedTitles | None = None
    description: Annotated[str, Field(max_length=8000)] | None = None
    origin_label: Annotated[str, Field(min_length=1, max_length=160)]
    url: Annotated[str, Field(max_length=1000)] | None = None
    kind: Kind = "unknown"
    language: (
        Annotated[str, Field(pattern=r"^[A-Za-z]{2,3}(?:-[A-Za-z0-9]{2,8})?$", max_length=12)]
        | None
    ) = None
    country: Country | None = None
    region: Annotated[str, Field(max_length=120)] | None = None
    published_on: date | None = None
    original_timestamp: Annotated[str, Field(max_length=45)] | None = None
    event_on: date | None = None
    category: Annotated[str, Field(max_length=120)] | None = None
    procurement_type: Annotated[str, Field(max_length=120)] | None = None
    procurement_status: Annotated[str, Field(max_length=80)] | None = None
    buyer_id: Annotated[str, Field(max_length=160)] | None = None
    authorization: Annotated[str, Field(max_length=500)] | None = None
    family_key: Annotated[str, Field(max_length=255)] | None = None
    amounts: Annotated[list[Amount], Field(max_length=12)] = Field(default_factory=list)

    @field_validator(
        "title",
        "description",
        "origin_label",
        "region",
        "category",
        "procurement_type",
        "procurement_status",
        "authorization",
    )
    @classmethod
    def clean(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = clean_text(value)
        return value or None

    @field_validator("localized_titles")
    @classmethod
    def clean_titles(cls, value: dict[str, str] | None) -> dict[str, str] | None:
        if value is None:
            return None
        clean: dict[str, str] = {}
        for language, text in sorted(value.items()):
            title = clean_text(text)
            key = language.lower()
            if title and key in clean and clean[key] != title:
                raise ValueError("conflicting_localized_titles")
            if title:
                clean[key] = title
        return dict(sorted(clean.items())) or None

    @field_validator("url")
    @classmethod
    def reference(cls, value: str | None) -> str | None:
        if value is None:
            return None
        if re.search(r"[\s\\\x00-\x1f\x7f]", value):
            raise ValueError("invalid_reference")
        url = urlsplit(value)
        if url.scheme not in {"https", "http"} or not url.hostname or url.username is not None:
            raise ValueError("invalid_reference")
        port = url.port
        authority = url.netloc.lower()
        if port == (443 if url.scheme == "https" else 80):
            authority = authority.rsplit(":", 1)[0]
        return urlunsplit((url.scheme, authority, url.path or "/", url.query, ""))

    @field_validator("original_timestamp")
    @classmethod
    def timestamp(cls, value: str | None) -> str | None:
        if value and datetime.fromisoformat(value.replace("Z", "+00:00")).tzinfo is None:
            raise ValueError("timezone_required")
        return value

    @model_validator(mode="after")
    def origin(self) -> Self:
        if not self.origin_label or not self.origin_label.strip() or not self.original_id.strip():
            raise ValueError("origin_required")
        if self.title is None and self.description is None and not self.localized_titles:
            raise ValueError("content_required")
        return self

    def missing_fields(self) -> list[str]:
        return [
            field
            for field in (
                "title",
                "description",
                "url",
                "published_on",
                "country",
                "language",
                "amounts",
            )
            if not getattr(self, field) and (field != "title" or not self.localized_titles)
        ]


class PrivateRecord(Record):
    authorization: Annotated[str, Field(min_length=8, max_length=500)]

    @model_validator(mode="after")
    def validate_declaration(self) -> Self:
        if self.authorization is None or len(self.authorization) < 8:
            raise ValueError("authorization_required")
        if self.kind == "ai_generated" or self.localized_titles is not None:
            raise ValueError("unsupported_kind")
        return self


def digest(record: Record) -> str:
    data = record.model_copy(
        update={
            "amounts": [
                amount.model_copy(update={"amount": amount.amount.normalize()})
                for amount in record.amounts
            ],
        }
    )
    exclude = {"localized_titles"} if not data.localized_titles else None
    return sha256(data.model_dump_json(exclude=exclude).encode()).hexdigest()


class RowError(BaseModel):
    line: int
    field: str
    code: str


CSV_FIELDS = {
    "original_id",
    "title",
    "description",
    "origin_label",
    "url",
    "kind",
    "language",
    "country",
    "region",
    "published_on",
    "event_on",
    "category",
    "amount",
    "currency",
    "meaning",
    "reference_on",
    "contract_id",
}
CSV_REQUIRED = {"original_id", "origin_label"}
FORMULA = re.compile(r"^\s*[=+@-]")


def parse_csv(value: str, authorization: str) -> tuple[list[PrivateRecord], list[RowError]]:
    if len(value.encode("utf-8")) > MAX_CSV_BYTES:
        return [], [RowError(line=0, field="csv", code="too_large")]
    reader = csv.DictReader(io.StringIO(value.lstrip("\ufeff"), newline=""), strict=True)
    records: list[PrivateRecord] = []
    errors: list[RowError] = []
    try:
        headers = reader.fieldnames or []
        if (
            not CSV_REQUIRED.issubset(headers)
            or not set(headers).issubset(CSV_FIELDS)
            or len(set(headers)) != len(headers)
        ):
            return [], [RowError(line=1, field="csv", code="invalid_header")]
        for index, row in enumerate(reader, 1):
            if index > MAX_CSV_ROWS:
                return [], [RowError(line=reader.line_num, field="csv", code="too_many_rows")]
            line = reader.line_num
            if None in row or None in row.values():
                errors.append(RowError(line=line, field="csv", code="invalid_columns"))
                continue
            data = {key: cell.strip() for key, cell in row.items() if cell.strip()}
            formula = next((key for key, cell in data.items() if FORMULA.match(cell)), None)
            if formula is not None:
                errors.append(RowError(line=line, field=formula, code="formula_rejected"))
                continue
            amount = {
                key: data.pop(key)
                for key in ("amount", "currency", "meaning", "reference_on", "contract_id")
                if key in data
            }
            try:
                records.append(
                    PrivateRecord.model_validate(
                        {
                            **data,
                            "authorization": authorization,
                            "amounts": [amount] if amount else [],
                        }
                    )
                )
            except ValidationError as error:
                location = error.errors(include_input=False)[0]["loc"]
                errors.append(
                    RowError(
                        line=line,
                        field=".".join(map(str, location)) or "record",
                        code="invalid_field",
                    )
                )
    except csv.Error:
        return [], [RowError(line=reader.line_num, field="csv", code="invalid_csv")]
    if not records and not errors:
        errors.append(RowError(line=1, field="csv", code="empty_csv"))
    return records, errors
