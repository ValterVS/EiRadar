import hashlib
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta

from fastapi.testclient import TestClient
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from eiradar.accounts.models import User, UserSession
from eiradar.config import settings
from eiradar.db import engine
from eiradar.main import app

PASSWORD = "Local test passphrase"
NEW_PASSWORD = "New local test passphrase"
ACCOUNT = {"email": "lara@example.com", "name": "Lara", "password": PASSWORD}


def test_health_and_registration(client):
    assert client.get("/api/health").json() == {"status": "ok"}
    assert client.get("/api/ready").json() == {"status": "ok"}
    assert client.get("/api/auth/session").status_code == 401
    result = client.post("/api/auth/register", json=ACCOUNT)
    assert result.status_code == 201, result.text
    assert result.json()["email"] == ACCOUNT["email"]
    cookie = result.headers["set-cookie"]
    assert "HttpOnly" in cookie and "SameSite=lax" in cookie and "Path=/" in cookie
    assert "password" not in result.text
    token = client.cookies.get(settings().cookie_name)
    assert token is not None
    digest = hashlib.sha256(token.encode()).hexdigest()
    with Session(engine()) as db:
        assert db.get(UserSession, token) is None
        assert db.get(UserSession, digest) is not None
        user = db.scalar(select(User))
        assert user.password_hash.startswith("$argon2id$")
    assert client.get("/api/auth/session").json()["id"] == result.json()["id"]


def test_invalid_duplicate_and_retry(client):
    invalid = client.post("/api/auth/register", json={**ACCOUNT, "password": "short"})
    assert invalid.status_code == 422
    assert invalid.json() == {"code": "invalid_input"}
    assert client.post("/api/auth/register", json=ACCOUNT).status_code == 201
    duplicate = client.post("/api/auth/register", json={**ACCOUNT, "email": "LARA@example.com"})
    assert duplicate.status_code == 400
    assert duplicate.json() == {"code": "registration_unavailable"}
    assert client.get("/api/auth/session").json()["name"] == "Lara"


def test_login_rotates_and_logout_revokes(client):
    client.post("/api/auth/register", json=ACCOUNT)
    name = settings().cookie_name
    previous = client.cookies.get(name)
    credentials = {"email": ACCOUNT["email"], "password": PASSWORD}
    unknown = client.post("/api/auth/login", json={**credentials, "email": "other@example.com"})
    wrong = client.post("/api/auth/login", json={**credentials, "password": "wrong"})
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json() == unknown.json() == {"code": "invalid_credentials"}
    assert client.post("/api/auth/login", json=credentials).status_code == 200
    current = client.cookies.get(name)
    assert current != previous
    assert (
        client.get("/api/auth/session", headers={"Cookie": f"{name}={previous}"}).status_code == 401
    )
    assert client.post("/api/auth/logout", json={}).status_code == 204
    assert client.get("/api/auth/session").status_code == 401
    assert (
        client.get("/api/auth/session", headers={"Cookie": f"{name}={current}"}).status_code == 401
    )


def test_expired_session(client):
    client.post("/api/auth/register", json=ACCOUNT)
    with engine().begin() as connection:
        connection.execute(
            update(UserSession).values(expires_at=datetime.now(UTC) - timedelta(seconds=1))
        )
    assert client.get("/api/auth/session").status_code == 401
    assert client.patch("/api/account/profile", json={"name": "X"}).status_code == 401


def test_profile_and_preferences_are_scoped_to_session(client):
    first = client.post("/api/auth/register", json=ACCOUNT).json()
    with TestClient(app, base_url=settings().public_origin, headers=client.headers) as other:
        second = other.post("/api/auth/register", json={**ACCOUNT, "email": "second@example.com"})
        assert second.status_code == 201
        assert second.json()["id"] != first["id"]
        rejected = other.patch("/api/account/profile", json={"name": "X", "id": first["id"]})
        assert rejected.status_code == 422
        updated = other.patch("/api/account/profile", json={"name": "Bruna"}).json()
        assert updated["name"] == "Bruna" and updated["id"] == second.json()["id"]
        preferences = {"locale": "en", "theme": "dark"}
        assert other.patch("/api/account/preferences", json=preferences).status_code == 200
        observed = other.get("/api/auth/session").json()
        assert all(observed[key] == value for key, value in preferences.items())
    assert client.get("/api/auth/session").json() == first


def test_password_change_revokes_other_sessions(client):
    credentials = {"email": ACCOUNT["email"], "password": PASSWORD}
    client.post("/api/auth/register", json=ACCOUNT)
    previous = client.cookies.get(settings().cookie_name)
    with TestClient(app, base_url=settings().public_origin, headers=client.headers) as other:
        assert other.post("/api/auth/login", json=credentials).status_code == 200
        endpoint = "/api/account/password"
        payload = {"current_password": PASSWORD, "new_password": NEW_PASSWORD}
        assert (
            client.post(endpoint, json={**payload, "current_password": "wrong"}).status_code == 400
        )
        response = client.post(endpoint, json=payload)
        assert response.status_code == 204 and response.content == b""
        assert client.cookies.get(settings().cookie_name) != previous
        assert client.get("/api/auth/session").status_code == 200
        assert other.get("/api/auth/session").status_code == 401
        assert other.post("/api/auth/login", json=credentials).status_code == 401
        assert (
            other.post(
                "/api/auth/login", json={**credentials, "password": NEW_PASSWORD}
            ).status_code
            == 200
        )


def test_csrf_and_anonymous_mutations(client):
    headers = {"Origin": "https://unrelated.example"}
    assert client.post("/api/auth/register", headers=headers, json=ACCOUNT).status_code == 403
    assert client.patch("/api/account/profile", json={"name": "X"}).status_code == 401
    client.post("/api/auth/register", json=ACCOUNT)
    assert (
        client.patch("/api/account/profile", headers=headers, json={"name": "X"}).status_code == 403
    )
    assert client.post("/api/auth/logout", headers=headers, json={}).status_code == 403
    assert client.post("/api/auth/logout", data={"x": "x"}).status_code == 415
    assert client.get("/api/auth/session").status_code == 200
    del client.headers["Origin"]
    assert client.post("/api/auth/logout", json={}).status_code == 403


def test_concurrent_rate_limit_is_atomic(client):
    def login(_):
        with TestClient(app, base_url=settings().public_origin, headers=client.headers) as browser:
            return browser.post(
                "/api/auth/login", json={"email": ACCOUNT["email"], "password": "x"}
            )

    with ThreadPoolExecutor(max_workers=4) as workers:
        responses = list(workers.map(login, range(12)))
    assert [response.status_code for response in responses].count(401) == 8
    limited = [response for response in responses if response.status_code == 429]
    assert len(limited) == 4
    assert all(1 <= int(response.headers["retry-after"]) <= 300 for response in limited)


def test_duplicate_registration_is_atomic(client):
    def register(_):
        with TestClient(app, base_url=settings().public_origin, headers=client.headers) as browser:
            return browser.post("/api/auth/register", json=ACCOUNT).status_code

    with ThreadPoolExecutor(max_workers=2) as workers:
        assert sorted(workers.map(register, range(2))) == [201, 400]
