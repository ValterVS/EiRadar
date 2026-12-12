from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert

from eiradar.accounts.models import AccountEvent, User, UserSession
from eiradar.accounts.schemas import (
    Account,
    ErrorBody,
    Login,
    PasswordChange,
    Preferences,
    Profile,
    Registration,
)
from eiradar.accounts.security import (
    consume_attempt,
    current_user,
    dummy_hash,
    hasher,
    replace_session,
    require_origin,
    set_session_cookie,
    token_digest,
    verifies,
)
from eiradar.config import settings
from eiradar.db import Database

router = APIRouter(
    prefix="/api",
    tags=["account"],
    responses={code: {"model": ErrorBody} for code in (400, 401, 403, 415, 422, 429)},
)
Origin = Annotated[None, Depends(require_origin)]


@router.post("/auth/register", status_code=201, operation_id="register")
def register(
    data: Registration,
    db: Database,
    request: Request,
    response: Response,
    origin: Origin,
) -> Account:
    email = data.email.lower()
    consume_attempt(db, "register", "global", 60)
    consume_attempt(db, "register-account", email, 5)
    statement = (
        insert(User)
        .values(
            email=email,
            name=data.name,
            password_hash=hasher.hash(data.password.get_secret_value()),
            locale=data.locale,
            theme=data.theme,
        )
        .on_conflict_do_nothing(index_elements=[User.email])
        .returning(User)
    )
    user = db.scalar(statement)
    if user is None:
        raise HTTPException(400, "registration_unavailable")
    db.add(AccountEvent(user_id=user.id, action="registered"))
    token = replace_session(db, request, user)
    account = Account.model_validate(user)
    db.commit()
    set_session_cookie(response, token)
    return account


@router.post("/auth/login", operation_id="login")
def login(
    data: Login,
    db: Database,
    request: Request,
    response: Response,
    origin: Origin,
) -> Account:
    email = data.email.lower()
    consume_attempt(db, "login", "global", 240)
    consume_attempt(db, "login-account", email, 8)
    user = db.scalar(select(User).where(User.email == email).with_for_update())
    password = data.password.get_secret_value()
    valid = verifies(user.password_hash if user else dummy_hash, password)
    if user is None or not valid:
        raise HTTPException(401, "invalid_credentials")
    if hasher.check_needs_rehash(user.password_hash):
        user.password_hash = hasher.hash(password)
    token = replace_session(db, request, user)
    db.add(AccountEvent(user_id=user.id, action="signed_in"))
    account = Account.model_validate(user)
    db.commit()
    set_session_cookie(response, token)
    return account


@router.get("/auth/session", operation_id="session")
def session(db: Database, request: Request) -> Account:
    return Account.model_validate(current_user(db, request))


@router.post("/auth/logout", status_code=204, operation_id="logout")
def logout(db: Database, request: Request, origin: Origin) -> Response:
    digest = token_digest(request)
    if digest:
        session = db.get(UserSession, digest)
        if session:
            db.scalar(select(User.id).where(User.id == session.user_id).with_for_update())
            revoked = db.scalar(
                delete(UserSession)
                .where(UserSession.token_hash == digest)
                .returning(UserSession.user_id)
            )
            if revoked:
                db.add(AccountEvent(user_id=revoked, action="signed_out"))
            db.commit()
    config = settings()
    response = Response(status_code=204)
    response.delete_cookie(
        config.cookie_name,
        path="/",
        secure=config.secure_cookie,
        httponly=True,
        samesite="lax",
    )
    return response


@router.patch("/account/profile", operation_id="updateProfile")
def update_profile(data: Profile, db: Database, request: Request, origin: Origin) -> Account:
    user = current_user(db, request, lock=True)
    user.name = data.name
    account = Account.model_validate(user)
    db.commit()
    return account


@router.patch("/account/preferences", operation_id="updatePreferences")
def update_preferences(
    data: Preferences,
    db: Database,
    request: Request,
    origin: Origin,
) -> Account:
    user = current_user(db, request, lock=True)
    user.locale = data.locale
    user.theme = data.theme
    account = Account.model_validate(user)
    db.commit()
    return account


@router.post("/account/password", status_code=204, operation_id="changePassword")
def change_password(
    data: PasswordChange,
    db: Database,
    request: Request,
    response: Response,
    origin: Origin,
) -> None:
    user = current_user(db, request)
    consume_attempt(db, "password", str(user.id), 5)
    user = current_user(db, request, lock=True)
    if not verifies(user.password_hash, data.current_password.get_secret_value()):
        raise HTTPException(400, "incorrect_password")
    user.password_hash = hasher.hash(data.new_password.get_secret_value())
    db.execute(delete(UserSession).where(UserSession.user_id == user.id))
    token = replace_session(db, request, user)
    db.add(AccountEvent(user_id=user.id, action="password_changed"))
    db.commit()
    set_session_cookie(response, token)
