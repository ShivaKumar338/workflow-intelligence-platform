from contextlib import contextmanager
from typing import Generator

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import settings

sync_engine = create_engine(
    settings.database_url_sync, pool_pre_ping=True, pool_size=5, max_overflow=10
)
SessionLocal = sessionmaker(bind=sync_engine, autoflush=False, autocommit=False)


def create_all_tables_sync() -> None:
    """Create all ORM tables (for scripts / first boot). Import models so metadata is populated."""
    from app.models import Base  # noqa: PLC0415

    Base.metadata.create_all(bind=sync_engine)


@contextmanager
def get_sync_session() -> Generator[Session, None, None]:
    session = SessionLocal()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()
