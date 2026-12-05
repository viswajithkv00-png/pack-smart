from __future__ import annotations

import secrets
import time
from datetime import datetime, timezone
from uuid import UUID

import jwt
from argon2 import PasswordHasher, Type
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError

from app.core.config import has_strong_jwt_secret, settings

PASSWORD_HASHER = PasswordHasher(
    time_cost=2,
    memory_cost=19 * 1024,
    parallelism=1,
    hash_len=32,
    salt_len=16,
    type=Type.ID,
)
_DUMMY_PASSWORD_HASH = PASSWORD_HASHER.hash(secrets.token_urlsafe(32))


class AuthenticationConfigurationError(RuntimeError):
    """Raised when token operations cannot be done with secure configuration."""


class InvalidAccessTokenError(ValueError):
    """Raised when a bearer token is invalid or does not meet the access-token contract."""


def hash_password(password: str) -> str:
    """Hash a plaintext password with Argon2id and a fresh salt."""
    return PASSWORD_HASHER.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    """Verify a password without allowing malformed stored hashes to escape."""
    try:
        return PASSWORD_HASHER.verify(password_hash, password)
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False


def verify_unknown_user_password(password: str) -> None:
    """Spend the normal password-verification work factor for unknown accounts."""
    verify_password(password, _DUMMY_PASSWORD_HASH)


def _signing_secret() -> str:
    if settings.jwt_algorithm != "HS256":
        raise AuthenticationConfigurationError("Only HS256 signing is configured.")
    if not has_strong_jwt_secret(settings.jwt_secret_key):
        raise AuthenticationConfigurationError("A strong JWT signing secret is not configured.")
    assert settings.jwt_secret_key is not None
    return settings.jwt_secret_key.get_secret_value()


def create_access_token(subject: UUID) -> str:
    """Create an HS256 bearer token with required subject and time claims."""
    now = int(datetime.now(timezone.utc).timestamp())
    expires_at = now + settings.access_token_minutes * 60
    claims = {"sub": str(subject), "iat": now, "exp": expires_at}
    return jwt.encode(claims, _signing_secret(), algorithm="HS256")


def decode_access_token(token: str) -> UUID:
    """Validate an HS256 token and its required claims, returning its user UUID."""
    try:
        claims = jwt.decode(
            token,
            _signing_secret(),
            algorithms=["HS256"],
            options={"require": ["sub", "iat", "exp"], "verify_iat": True, "verify_exp": True},
        )
    except (jwt.InvalidTokenError, AuthenticationConfigurationError, TypeError, ValueError) as exc:
        raise InvalidAccessTokenError("Invalid access token.") from exc

    subject = claims.get("sub")
    issued_at = claims.get("iat")
    expires_at = claims.get("exp")
    if not isinstance(subject, str) or type(issued_at) is not int or type(expires_at) is not int:
        raise InvalidAccessTokenError("Invalid access token claims.")
    try:
        subject_id = UUID(subject)
    except ValueError as exc:
        raise InvalidAccessTokenError("Invalid access token subject.") from exc
    if expires_at <= issued_at or expires_at - issued_at > settings.access_token_minutes * 60:
        raise InvalidAccessTokenError("Invalid access token lifetime.")
    # Explicitly reject iat values that PyJWT might accept at the exact boundary.
    if issued_at > int(time.time()):
        raise InvalidAccessTokenError("Invalid access token issue time.")
    return subject_id
