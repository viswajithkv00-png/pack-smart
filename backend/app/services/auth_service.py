from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.security import (
    PASSWORD_HASHER,
    hash_password,
    verify_password,
    verify_unknown_user_password,
)
from app.models import User


class DuplicateEmailError(ValueError):
    """Raised when an account already uses the normalized email address."""


def _is_email_unique_violation(error: IntegrityError) -> bool:
    original = error.orig
    if getattr(original, "sqlstate", None) != "23505":
        return False
    diagnostic = getattr(original, "diag", None)
    return getattr(diagnostic, "constraint_name", None) in {"ix_users_email", "uq_users_email"}


def register_user(session: Session, *, name: str, email: str, password: str) -> User:
    normalized_email = email.strip().lower()
    existing_id = session.scalar(select(User.id).where(User.email == normalized_email))
    if existing_id is not None:
        raise DuplicateEmailError

    user = User(name=name.strip(), email=normalized_email, password_hash=hash_password(password))
    session.add(user)
    try:
        session.flush()
    except IntegrityError as error:
        if _is_email_unique_violation(error):
            raise DuplicateEmailError from error
        raise
    return user


def authenticate_user(session: Session, *, email: str, password: str) -> User | None:
    normalized_email = email.strip().lower()
    user = session.scalar(select(User).where(User.email == normalized_email))
    if user is None:
        verify_unknown_user_password(password)
        return None
    if not verify_password(password, user.password_hash):
        return None
    if PASSWORD_HASHER.check_needs_rehash(user.password_hash):
        user.password_hash = hash_password(password)
        session.flush()
    return user
