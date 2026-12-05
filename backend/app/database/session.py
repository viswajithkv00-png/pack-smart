from collections.abc import Generator
from collections.abc import Iterator
from contextlib import contextmanager

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import settings

engine = create_engine(
    settings.database_url.get_secret_value(),
    pool_pre_ping=True,
    echo=settings.sql_echo,
)
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


@contextmanager
def transaction_scope() -> Iterator[Session]:
    """Commit one complete service operation or roll it back on failure."""
    with SessionLocal() as session:
        with session.begin():
            yield session


def get_db_session() -> Generator[Session, None, None]:
    """Commit one successful request transaction and roll back any failed request."""
    with SessionLocal() as session:
        try:
            yield session
            session.commit()
        except Exception:
            session.rollback()
            raise
