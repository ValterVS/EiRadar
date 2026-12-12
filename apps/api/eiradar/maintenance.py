"""Purge expired authentication records from a trusted operational job."""

from datetime import UTC, datetime, timedelta

from sqlalchemy import delete
from sqlalchemy.orm import Session

from eiradar.accounts.models import AccountEvent, RateLimit, UserSession
from eiradar.accounts.security import WINDOW_SECONDS
from eiradar.db import engine


def purge_expired(db: Session | None = None) -> None:
    if db is None:
        with Session(engine()) as session, session.begin():
            purge_expired(session)
        return
    now = datetime.now(UTC)
    db.execute(delete(UserSession).where(UserSession.expires_at <= now))
    db.execute(
        delete(RateLimit).where(RateLimit.window < int(now.timestamp()) // WINDOW_SECONDS - 1)
    )
    db.execute(delete(AccountEvent).where(AccountEvent.created_at < now - timedelta(days=90)))


if __name__ == "__main__":
    purge_expired()
