from __future__ import annotations

import base64
import binascii
from functools import lru_cache
from pathlib import Path
import re
from typing import Literal

from pydantic import Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

REPOSITORY_ROOT = Path(__file__).resolve().parents[3]
_URLSAFE_BASE64 = re.compile(r"^[A-Za-z0-9_-]+$")


def has_strong_jwt_secret(secret: SecretStr | str | None) -> bool:
    """Require a URL-safe encoding of at least 256 random bits."""
    if secret is None:
        return False
    raw = secret.get_secret_value() if isinstance(secret, SecretStr) else secret
    if (
        raw.lower().startswith(("replace-", "change-", "generate-", "your-"))
        or not _URLSAFE_BASE64.fullmatch(raw)
        or len(set(raw)) < 20
    ):
        return False
    try:
        decoded = base64.b64decode(raw + "=" * (-len(raw) % 4), altchars=b"-_", validate=True)
    except (binascii.Error, ValueError):
        return False
    return len(decoded) >= 32


class Settings(BaseSettings):
    """Runtime configuration loaded from environment and the project .env file."""

    model_config = SettingsConfigDict(
        env_file=REPOSITORY_ROOT / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    app_env: str = "development"
    database_url: SecretStr = SecretStr(
        "postgresql+psycopg://packsmart:change-this-local-password@127.0.0.1:5432/packsmart"
    )
    cors_origins: list[str] = ["http://localhost:3000"]
    sql_echo: bool = False
    jwt_secret_key: SecretStr | None = None
    jwt_algorithm: Literal["HS256"] = "HS256"
    access_token_minutes: int = Field(default=15, gt=0)
    refresh_token_days: int = 14
    openai_api_key: SecretStr | None = None
    next_public_api_base_url: str = "http://127.0.0.1:8000/api/v1"

    @field_validator("database_url", mode="before")
    @classmethod
    def use_psycopg3_driver(cls, value: object) -> object:
        if isinstance(value, str) and value.startswith("postgresql://"):
            return value.replace("postgresql://", "postgresql+psycopg://", 1)
        return value

    @model_validator(mode="after")
    def require_signing_key_in_production(self) -> Settings:
        if self.app_env.strip().lower() in {"production", "prod"} and not has_strong_jwt_secret(
            self.jwt_secret_key
        ):
            raise ValueError(
                "Production requires JWT_SECRET_KEY generated from at least 32 cryptographically random bytes."
            )
        return self


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
