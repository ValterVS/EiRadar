import json
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from threading import Event
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete, func, select, text
from sqlalchemy.orm import Session

from eiradar.config import settings
from eiradar.db import engine
from eiradar.evidence import admin, worker
from eiradar.evidence.connectors import AcquisitionError, Page, Window, normalize, parse_page
from eiradar.evidence.governance import Review, enqueue_collection, review_source
from eiradar.evidence.jobs import claim_next, owned
from eiradar.evidence.ledger import persist
from eiradar.evidence.models import Evidence, ProcessingJob, SourcePolicy
from eiradar.evidence.normalize import PrivateRecord, parse_csv
from eiradar.main import app

FIXTURES = Path(__file__).parent / "fixtures" / "evidence"
RECORD = {
    "original_id": "evaluation-1",
    "title": "Verificação de estoque",
    "description": "Descrição autorizada",
    "origin_label": "Pesquisa própria de avaliação",
    "authorization": "Entrevista própria autorizada para avaliação",
    "url": "https://example.com/evidence/1",
    "country": "BR",
    "kind": "third_party_claim",
    "amounts": [{"meaning": "estimated", "amount": "12000.45", "currency": "BRL"}],
}
CSV = (
    "original_id,origin_label,title,country\n"
    "csv-1,Origem própria,Material de teste,BR\n"
    "csv-1,Origem própria,Material de teste,BR\n"
    "csv-2,Origem própria,=SOMA(1),BR\n"
)
WINDOW = Window(date(2026, 3, 1), date(2026, 3, 2))


@pytest.fixture(autouse=True)
def clean_registry():
    with Session(engine()) as db, db.begin():
        db.execute(text("TRUNCATE evidence, processing_jobs CASCADE"))
        db.execute(
            text(
                "UPDATE sources SET policy_version=1, operation='disabled', "
                "qualification='offline_validated', interval_hours=NULL, next_collection=NULL"
            )
        )
        db.execute(delete(SourcePolicy).where(SourcePolicy.version > 1))


def account(client, email):
    response = client.post(
        "/api/auth/register",
        json={
            "email": email,
            "name": "Pessoa de teste",
            "password": "Local evaluation passphrase",
        },
    )
    assert response.status_code == 201
    return UUID(response.json()["id"])


def allowed_review(**overrides):
    return Review.model_validate(
        {
            "governance": "authorized",
            "operation": "ready",
            "qualification": "offline_validated",
            "terms_url": "https://example.com/terms",
            "license": "Synthetic evaluation rights",
            "attribution": "Evaluation data",
            "review_reference": "synthetic test-only policy",
            "reviewed_by": "Evaluation suite",
            "collect": True,
            "commercial": True,
            "store": True,
            "share": True,
            "request_limit": 4,
            "record_limit": 30,
            **overrides,
        }
    )


def test_private_ledger_permissions_search_revision_and_removal(client):
    account(client, "first@example.com")
    assert client.post("/api/evidence", json=RECORD).status_code == 422
    confirmed = {**RECORD, "rights_confirmed": True}
    first = client.post("/api/evidence", json=confirmed)
    assert first.status_code == 201, first.text
    row = first.json()
    assert client.post("/api/evidence", json=confirmed).json()["revision"] == 1
    revised = client.post("/api/evidence", json={**confirmed, "title": "Estoque atualizado"}).json()
    assert revised["id"] == row["id"] and revised["revision"] == 2
    filtered = client.get(
        "/api/evidence",
        params={
            "q": "Estoque",
            "source": "private",
            "country": "BR",
            "kind": "third_party_claim",
        },
    )
    assert filtered.status_code == 200, filtered.text
    assert [entry["id"] for entry in filtered.json()["items"]] == [row["id"]]
    assert client.get("/api/evidence?start=2026-01-01").json()["items"] == []
    url = f"/api/evidence/{row['id']}"
    result = client.get(url).json()
    assert result["published_on"] is None and "published_on" in result["missing"]
    assert Decimal(result["amounts"][0]["amount"]) == Decimal("12000.45")
    assert result["history"][0]["changed"] == ["title"]
    with TestClient(app, base_url=settings().public_origin, headers=client.headers) as other:
        account(other, "second@example.com")
        assert other.get("/api/evidence").json()["items"] == []
        assert other.get(url).status_code == 404
        assert other.request("DELETE", url, json={}).status_code == 404
        assert (
            other.post("/api/evidence", json={**confirmed, "owner_id": str(uuid4())}).status_code
            == 422
        )
    assert (
        client.request(
            "DELETE", url, json={}, headers={"Origin": "https://other.example"}
        ).status_code
        == 403
    )
    assert client.request("DELETE", url, json={}).status_code == 204
    assert client.get(url).status_code == 404


def test_import_preview_confirmation_worker_and_isolation(client):
    account(client, "importer@example.com")
    payload = {"csv": CSV, "authorization": RECORD["authorization"], "rights_confirmed": True}
    result = client.post("/api/imports/preview", json=payload).json()
    assert result["accepted"] == 2 and result["errors"][0]["code"] == "formula_rejected"
    payload["idempotency_key"] = str(uuid4())
    assert client.post("/api/imports", json=payload).status_code == 422
    accepted = client.post("/api/imports", json={**payload, "allow_partial": True})
    assert accepted.status_code == 202, accepted.text
    identifier = accepted.json()["id"]
    retry = client.post("/api/imports", json={**payload, "allow_partial": True})
    assert retry.json()["id"] == identifier
    with TestClient(app, base_url=settings().public_origin, headers=client.headers) as stranger:
        account(stranger, "stranger@example.com")
        assert stranger.get("/api/imports").json() == []
        assert stranger.post(f"/api/imports/{identifier}/cancel", json={}).status_code == 404
    for _ in range(4):
        worker.run_once(Event())
    finished = client.get("/api/imports").json()[0]
    assert finished["state"] == "succeeded" and not finished["complete"]
    assert (
        finished["received"],
        finished["accepted"],
        finished["duplicates"],
        finished["rejected"],
    ) == (3, 1, 1, 1)
    with Session(engine()) as db:
        assert db.get(ProcessingJob, UUID(identifier)).payload is None
    assert len(client.get("/api/evidence").json()["items"]) == 1


def test_csv_limits_and_malformed_rows():
    assert parse_csv("x" * 65537, "authorization")[1][0].code == "too_large"
    assert parse_csv("title,title\nA,B", "authorization")[1][0].code == "invalid_header"
    assert (
        parse_csv('original_id,origin_label,title\n1,source,"unclosed', "authorization")[1][0].code
        == "invalid_csv"
    )
    assert (
        parse_csv("original_id,origin_label,title\n1,source", "authorization")[1][0].code
        == "invalid_columns"
    )
    assert (
        parse_csv("original_id,origin_label,title\n" + "1,source,title\n" * 201, "authorization")[
            1
        ][0].code
        == "too_many_rows"
    )


def test_concurrent_ledger_idempotency(client):
    actor = account(client, "concurrent@example.com")
    record = PrivateRecord.model_validate(RECORD)

    def save(_):
        with Session(engine()) as db, db.begin():
            return persist(db, record, owner_id=actor)

    with ThreadPoolExecutor(max_workers=4) as pool:
        assert sorted(pool.map(save, range(4))) == [
            "accepted",
            "duplicate",
            "duplicate",
            "duplicate",
        ]
    with Session(engine()) as db:
        assert db.scalar(select(func.count()).select_from(Evidence)) == 1


def test_lease_recovery_and_cancel(client):
    actor = account(client, "worker@example.com")
    with Session(engine()) as db, db.begin():
        job = ProcessingJob(kind="import", owner_id=actor, payload={"rows": [RECORD]})
        db.add(job)
        db.flush()
        identifier = job.id

    def reserve(_):
        with Session(engine()) as db, db.begin():
            return claim_next(db)

    with ThreadPoolExecutor(max_workers=2) as pool:
        attempts = [claim for claim in pool.map(reserve, range(2)) if claim]
    assert len(attempts) == 1
    original = attempts[0]
    with Session(engine()) as db, db.begin():
        db.get(ProcessingJob, identifier).lease_until = datetime.now(UTC) - timedelta(seconds=1)
    restored = reserve(None)
    assert restored and restored.lease != original.lease
    with Session(engine()) as db, db.begin():
        assert owned(db, original) is None
    assert client.post(f"/api/imports/{identifier}/cancel", json={}).status_code == 200
    assert worker.process_step(restored) is False
    assert client.get("/api/imports").json()[0]["state"] == "cancelled"
    assert client.get("/api/evidence").json()["items"] == []


@pytest.mark.parametrize("state", ["conditional", "blocked", "revoked"])
def test_unapproved_collection_is_denied(state, monkeypatch):
    monkeypatch.setattr(settings(), "external_collections", True)
    with Session(engine()) as db, db.begin():
        review_source(db, "pncp", allowed_review(governance=state, operation="disabled"))
        with pytest.raises(AcquisitionError, match="source_not_authorized"):
            enqueue_collection(db, "pncp", WINDOW)


def test_paused_and_incomplete_policy(monkeypatch):
    monkeypatch.setattr(settings(), "external_collections", True)
    with Session(engine()) as db, db.begin():
        review_source(db, "pncp", allowed_review(operation="paused"))
        with pytest.raises(AcquisitionError, match="source_not_authorized"):
            enqueue_collection(db, "pncp", WINDOW)
    with pytest.raises(AcquisitionError, match="incomplete_policy"):
        with Session(engine()) as db, db.begin():
            review_source(db, "pncp", allowed_review(license=None))


def test_offline_collection_checkpoint_retry_visibility_and_revocation(client, monkeypatch):
    account(client, "review@example.com")
    monkeypatch.setattr(settings(), "external_collections", True)
    with Session(engine()) as db, db.begin():
        review_source(db, "pncp", allowed_review())
        identifier = enqueue_collection(db, "pncp", WINDOW).id
        with pytest.raises(AcquisitionError, match="source_cooldown"):
            enqueue_collection(db, "pncp", WINDOW)
    observed = parse_page("pncp", (FIXTURES / "pncp.json").read_bytes(), 1)
    window = []

    def fake_fetch(source, dates, page, page_size):
        assert source == "pncp" and dates == WINDOW and page_size == 10
        window.append(page)
        if window == [1]:
            return observed
        if window == [1, 2]:
            raise AcquisitionError("http_429", retry=True, delay=5)
        return Page(observed.entries, False)

    monkeypatch.setattr(worker, "fetch_page", fake_fetch)
    for _ in range(3):
        worker.run_once(Event())
    with Session(engine()) as db, db.begin():
        job = db.get(ProcessingJob, identifier)
        assert job.state == "retry_wait" and job.checkpoint == 1
        job.available_at = datetime.now(UTC) - timedelta(seconds=1)
    assert worker.run_once(Event())
    assert window == [1, 2, 2]
    with Session(engine()) as db:
        job = db.get(ProcessingJob, identifier)
        assert job.complete and job.accepted == job.duplicates == 1 and job.request_count == 3
    items = client.get("/api/evidence").json()["items"]
    assert len(items) == 1 and items[0]["source_id"] == "pncp"
    public_id = items[0]["id"]
    result = client.get(f"/api/evidence/{public_id}").json()
    assert result["description"] == "Equipamento de avaliação"
    assert result["original_timestamp"].endswith("-03:00")
    with Session(engine()) as db, db.begin():
        review_source(db, "pncp", allowed_review(governance="revoked", operation="disabled"))
    assert client.get(f"/api/evidence/{public_id}").status_code == 404


@pytest.mark.parametrize("source", ["pncp", "ted", "find-a-tender"])
def test_candidate_contracts(source):
    result = parse_page(source, (FIXTURES / f"{source}.json").read_bytes(), 1)
    record = normalize(source, result.entries[0])
    assert record.original_id
    assert record.kind == "third_party_claim"
    if source == "ted":
        assert record.published_on is None
    if source == "find-a-tender":
        assert result.blocked_continuation and result.more
        assert record.family_key == "ocds:ocds-test-evaluation"
        assert [amount.meaning for amount in record.amounts] == ["estimated", "contract"]
    with pytest.raises(AcquisitionError, match="invalid_provider_response"):
        parse_page(source, b'{"unexpected": "schema"}', 1)


def test_only_conditional_sources_are_seeded(client):
    assert client.get("/api/sources").status_code == 401
    account(client, "source@example.com")
    result = client.get("/api/sources").json()
    assert {row["id"] for row in result} == {"pncp", "ted", "find-a-tender"}
    assert {row["governance"] for row in result} == {"conditional"}
    assert {row["operation"] for row in result} == {"disabled"}
    assert client.post("/api/sources", json={"operation": "ready"}).status_code == 405


@pytest.mark.parametrize("pilot", [False, True], ids=["offline", "after_qualification_change"])
def test_pilot_budget_is_cumulative(monkeypatch, pilot):
    monkeypatch.setattr(settings(), "external_collections", True)
    monkeypatch.setattr(worker, "fetch_page", lambda *_: pytest.fail("unexpected acquisition"))
    with Session(engine()) as db, db.begin():
        qualification = "real_pilot_validated" if pilot else "offline_validated"
        review_source(db, "pncp", allowed_review(qualification=qualification))
        db.add(
            ProcessingJob(
                kind="collect",
                source_id="pncp",
                policy_version=2,
                state="succeeded",
                request_count=20,
                received=30,
                created_at=datetime.now(UTC) - timedelta(days=1),
            )
        )
        window = Window(WINDOW.start, WINDOW.start) if pilot else WINDOW
        identifier = enqueue_collection(db, "pncp", window, pilot=pilot).id
    for _ in range(3):
        worker.run_once(Event(), only=identifier if pilot else None)
    with Session(engine()) as db:
        job = db.get(ProcessingJob, identifier)
        assert job.request_count == 0 and not job.complete
        assert job.error_code == "pilot_budget_reached"


def test_matching_references_do_not_merge_identities(client):
    account(client, "relationships@example.com")
    declared = {**RECORD, "rights_confirmed": True}
    first = client.post("/api/evidence", json=declared).json()
    mirror = client.post(
        "/api/evidence", json={**declared, "original_id": "separate-record"}
    ).json()
    assert first["id"] != mirror["id"]
    detail = client.get(f"/api/evidence/{first['id']}").json()
    assert detail["related"] == [
        {
            "id": mirror["id"],
            "title": RECORD["title"],
            "relation": "possible_duplicate",
        }
    ]


def test_targeted_pilot_checks_policy_and_reports_retained_evidence(client, monkeypatch, capsys):
    account(client, "pilot-review@example.com")
    monkeypatch.setattr(settings(), "external_collections", True)
    day = Window(WINDOW.start, WINDOW.start)
    with Session(engine()) as db, db.begin():
        with pytest.raises(AcquisitionError, match="source_not_authorized"):
            enqueue_collection(db, "ted", day, pilot=True)
        review_source(db, "ted", allowed_review(share=False))
        with pytest.raises(AcquisitionError, match="invalid_pilot_configuration"):
            enqueue_collection(db, "ted", WINDOW, pilot=True)
        job_id = enqueue_collection(db, "ted", day, pilot=True).id

    observed = parse_page("ted", (FIXTURES / "ted.json").read_bytes(), 1)
    calls = []

    def fetch(source, window, page, page_size):
        calls.append((source, window, page, page_size))
        return Page(observed.entries, True)

    monkeypatch.setattr(worker, "fetch_page", fetch)
    worker.run_once(Event())
    assert calls == []
    assert worker.run_once(Event(), only=job_id)
    assert calls == [("ted", day, 1, 1)]
    # Retention is permitted for this fixture. Sharing is not.
    assert client.get("/api/evidence").json()["items"] == []

    monkeypatch.setattr(sys, "argv", ["admin", "inspect", str(job_id)])
    admin.main()
    output = capsys.readouterr().out
    report = json.loads(output)
    assert report["state"] == "succeeded" and not report["complete"]
    assert report["error_code"] == "limit_reached"
    assert report["requests_reserved"] == report["valid_responses"] == report["normalized"] == 1
    assert report["persisted_writes"] == report["retained_revisions"] == 1
    assert report["retained_references"] == 1
    assert "Evaluation equipment" not in output


def test_targeted_pilot_cannot_retry_http(monkeypatch):
    monkeypatch.setattr(settings(), "external_collections", True)
    with Session(engine()) as db, db.begin():
        review_source(db, "ted", allowed_review())
        job_id = enqueue_collection(db, "ted", Window(WINDOW.start, WINDOW.start), pilot=True).id

    def rate_limited(*_args):
        raise AcquisitionError("http_429", retry=True, delay=1)

    monkeypatch.setattr(worker, "fetch_page", rate_limited)
    assert worker.run_once(Event(), only=job_id)
    assert not worker.run_once(Event(), only=job_id)
    with Session(engine()) as db:
        job = db.get(ProcessingJob, job_id)
        assert job is not None and job.state == "failed"
        assert job.request_count == 1 and job.error_code == "http_429"


def test_ted_localized_titles_preserve_order_independent_digest():
    from eiradar.evidence.normalize import digest

    data = {
        "publication-number": "synthetic-multilingual",
        "notice-title": {"DEU": "Wartung", "ENG": "Maintenance", "POR": "Manutenção"},
        "contact-name": "Unnecessary synthetic person",
    }
    record = normalize("ted", data)
    assert record.title == "Manutenção"
    assert record.language is None
    assert record.localized_titles == {"deu": "Wartung", "eng": "Maintenance", "por": "Manutenção"}
    assert "Unnecessary synthetic person" not in record.model_dump_json()
    reordered = {**data, "notice-title": dict(reversed(list(data["notice-title"].items())))}
    assert digest(normalize("ted", reordered)) == digest(record)
    no_preference = normalize(
        "ted", {**data, "notice-title": {"DEU": "Wartung", "FRA": "Entretien"}}
    )
    assert no_preference.title is None and "title" not in no_preference.missing_fields()


def test_pncp_preserves_homologation_and_uses_only_official_reference():
    candidate = parse_page("pncp", (FIXTURES / "pncp.json").read_bytes(), 1).entries[0]
    normal = normalize("pncp", candidate)
    assert normal.url is None
    assert [amount.meaning for amount in normal.amounts] == ["estimated", "homologated"]
    assert normal.amounts[1].amount == Decimal("10000.25")
    link = "https://pncp.gov.br/app/editais/synthetic"
    assert normalize("pncp", {**candidate, "linkSistemaOrigem": link}).url == link
    external = "https://pncp.gov.br.example.com/synthetic"
    assert normalize("pncp", {**candidate, "linkSistemaOrigem": external}).url is None
