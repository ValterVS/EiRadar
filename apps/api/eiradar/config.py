from functools import lru_cache
from typing import Literal, Self
from urllib.parse import urlsplit

from pydantic import Field, PostgresDsn, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(hide_input_in_errors=True)
    database_url: PostgresDsn
    public_origin: str
    auth_rate_secret: SecretStr = Field(min_length=32)
    environment: Literal["development", "test", "production"] = "development"
    session_hours: int = Field(default=168, ge=1, le=168)
    external_collections: bool = False
    external_schedule: bool = False

    @model_validator(mode="after")
    def validate_deployment(self) -> Self:
        origin = urlsplit(self.public_origin)
        if (
            origin.scheme not in {"http", "https"}
            or not origin.hostname
            or origin.username is not None
            or origin.path
            or origin.query
            or origin.fragment
        ):
            raise ValueError("PUBLIC_ORIGIN must be a single HTTP(S) origin without a path")
        _ = origin.port  # Validate the authority port.
        if self.database_url.scheme != "postgresql+psycopg":
            raise ValueError("DATABASE_URL must use PostgreSQL with psycopg")
        if self.environment == "production":
            secret = self.auth_rate_secret.get_secret_value()
            if origin.scheme != "https" or len(set(secret)) < 12 or secret.startswith("local-"):
                raise ValueError("Production requires HTTPS and a distinct random auth secret")
            password = self.database_url.hosts()[0]["password"]
            if not password or len(set(password)) < 10 or password.startswith("local-"):
                raise ValueError("Production requires a distinct random database password")
        return self

    @property
    def secure_cookie(self) -> bool:
        return self.public_origin.startswith("https://")

    @property
    def cookie_name(self) -> str:
        return "__Host-eiradar_session" if self.secure_cookie else "eiradar_session"


@lru_cache
def settings() -> Settings:
    return Settings()  # type: ignore[call-arg]
