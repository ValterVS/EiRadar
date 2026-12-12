from pydantic import ValidationError
from pytest import raises

from eiradar.config import Settings

DATABASE = "postgresql+psycopg://ei:sample-test-secret-49Mx@localhost/eiradar_test"


def test_production_requires_https_and_safe_passwords():
    with raises(ValidationError, match="requires HTTPS"):
        Settings(
            database_url=DATABASE,
            public_origin="http://example.com",
            auth_rate_secret="test-campaign-1-2-3-4-5-6-7-8-9-0",
            environment="production",
        )
    with raises(ValidationError, match="database password"):
        Settings(
            database_url="postgresql+psycopg://ei:password@localhost/eiradar_test",
            public_origin="https://example.com",
            auth_rate_secret="test-campaign-1-2-3-4-5-6-7-8-9-0",
            environment="production",
        )
    production = Settings(
        database_url=DATABASE,
        public_origin="https://example.com",
        auth_rate_secret="test-campaign-1-2-3-4-5-6-7-8-9-0",
        environment="production",
    )
    assert production.secure_cookie
    assert production.cookie_name == "__Host-eiradar_session"
