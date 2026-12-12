"""Purge expired authentication records from a trusted operational job."""

from datetime import UTC, datetime, timedelta

from sqlalchemy import delete

from eiradar.accounts.models import AccountEvent, RateLimit, UserSession
from eiradar.accounts.security import WINDOW_SECONDS
from eiradar.db import engine


def purge_expired() -> None:
    now = datetime.now(UTC)
    with engine().begin() as connection:
        connection.execute(delete(UserSession).where(UserSession.expires_at <= now))
        connection.execute(
            delete(RateLimit).where(RateLimit.window < int(now.timestamp()) // WINDOW_SECONDS - 1)
        )
        connection.execute(
            delete(AccountEvent).where(AccountEvent.created_at < now - timedelta(days=90))
        )


if __name__ == "__main__":
    purge_expired()
