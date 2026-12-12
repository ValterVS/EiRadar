from collections.abc import Iterator

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import text

from eiradar.config import settings
from eiradar.db import engine
from eiradar.main import app


@pytest.fixture(scope="session", autouse=True)
def migrated_database() -> None:
    assert settings().environment == "test", "Tests require ENVIRONMENT=test and a dedicated DB"
    url = settings().database_url
    assert url.path and url.path.endswith("_test"), "Set DATABASE_URL to a dedicated *_test DB"
    command.upgrade(Config("alembic.ini"), "head")


@pytest.fixture(autouse=True)
def empty_accounts() -> None:
    with engine().begin() as connection:
        connection.execute(text("TRUNCATE users, auth_rate_limits CASCADE"))


@pytest.fixture
def client() -> Iterator[TestClient]:
    with TestClient(app, base_url=settings().public_origin) as browser:
        browser.headers["Origin"] = settings().public_origin
        yield browser
