"""SQLAlchemy engine and session setup."""

from collections.abc import Iterator

from sqlalchemy import create_engine, event
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import get_settings


class Base(DeclarativeBase):
    pass


_data_dir = get_settings().data_dir
_data_dir.mkdir(parents=True, exist_ok=True)

engine = create_engine(
    f"sqlite:///{(_data_dir / 'sentinelrag.db').as_posix()}",
    # FastAPI may run one request's dependency and route in different threads.
    connect_args={"check_same_thread": False},
)
SessionLocal = sessionmaker(bind=engine)


@event.listens_for(engine, "connect")
def _enable_foreign_keys(connection, _record) -> None:
    # SQLite ignores foreign keys (and ON DELETE CASCADE) unless told otherwise.
    connection.execute("PRAGMA foreign_keys=ON")


def get_db() -> Iterator[Session]:
    """One session per request. Uncommitted work is rolled back on close."""
    with SessionLocal() as session:
        yield session
