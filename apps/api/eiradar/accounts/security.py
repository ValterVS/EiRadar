import hashlib
import hmac
import secrets
from datetime import UTC, datetime, timedelta

from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from fastapi import HTTPException, Request, Response
from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert

from eiradar.accounts.models import RateLimit, User, UserSession
from eiradar.config import settings
from eiradar.db import Database

hasher = PasswordHasher()
dummy_hash = hasher.hash(secrets.token_urlsafe(32))
WINDOW_SECONDS = 300


def verifies(password_hash: str, password: str) -> bool:
    try:
        return hasher.verify(password_hash, password)
    except VerifyMismatchError:
        return False


def require_origin(request: Request) -> None:
    if request.headers.get("origin") != settings().public_origin:
        raise HTTPException(403, "origin_rejected")
    if request.headers.get("content-type", "").split(";")[0].strip() != "application/json":
        raise HTTPException(415, "json_required")


def consume_attempt(db: Database, action: str, identity: str, limit: int) -> None:
    config = settings()
    window, elapsed = divmod(int(datetime.now(UTC).timestamp()), WINDOW_SECONDS)
    key = hmac.digest(
        config.auth_rate_secret.get_secret_value().encode(),
        f"{action}:{identity}".encode(),
        "sha256",
    ).hex()
    query = insert(RateLimit).values(key=key, window=window, attempts=1)
    increment = query.on_conflict_do_update(
        index_elements=[RateLimit.key, RateLimit.window],
        set_={"attempts": RateLimit.attempts + 1},
        where=RateLimit.attempts < limit,
    ).returning(RateLimit.attempts)
    attempts = db.scalar(increment)
    db.commit()
    if attempts is None:
        raise HTTPException(
            429, "rate_limited", headers={"Retry-After": str(WINDOW_SECONDS - elapsed)}
        )


def token_digest(request: Request) -> str | None:
    token = request.cookies.get(settings().cookie_name)
    if token is None or len(token) != 43 or not token.isascii():
        return None
    return hashlib.sha256(token.encode()).hexdigest()


def current_user(db: Database, request: Request, *, lock: bool = False) -> User:
    digest = token_digest(request)
    session = db.get(UserSession, digest) if digest else None
    if session is None or session.expires_at <= datetime.now(UTC):
        raise HTTPException(401, "session_required")
    if lock:
        user = db.scalar(select(User).where(User.id == session.user_id).with_for_update())
        # Refresh after taking the account lock so a concurrent revocation wins.
        session = db.get(UserSession, digest, populate_existing=True)
    else:
        user = db.get(User, session.user_id)
    if user is None or session is None or session.expires_at <= datetime.now(UTC):
        raise HTTPException(401, "session_required")
    return user


def replace_session(db: Database, request: Request, user: User) -> str:
    digest = token_digest(request)
    if digest:
        db.execute(
            delete(UserSession).where(
                UserSession.token_hash == digest, UserSession.user_id == user.id
            )
        )
    token = secrets.token_urlsafe(32)
    db.add(
        UserSession(
            token_hash=hashlib.sha256(token.encode()).hexdigest(),
            user_id=user.id,
            expires_at=datetime.now(UTC) + timedelta(hours=settings().session_hours),
        )
    )
    return token


def set_session_cookie(response: Response, token: str) -> None:
    config = settings()
    response.set_cookie(
        config.cookie_name,
        token,
        max_age=config.session_hours * 3600,
        secure=config.secure_cookie,
        httponly=True,
        samesite="lax",
        path="/",
    )
