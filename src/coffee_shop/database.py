"""Database configuration and SQLAlchemy session helpers."""

from __future__ import annotations

import os
from contextlib import contextmanager
from functools import lru_cache
from pathlib import Path
from typing import Iterator

from dotenv import load_dotenv
from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker


PROJECT_ROOT = Path(__file__).resolve().parents[2]
load_dotenv(PROJECT_ROOT / ".env")


class Base(DeclarativeBase):
    """Base class used by every ORM table."""


def get_database_url(override: str | None = None) -> str:
    """Return an explicit URL or the configured PostgreSQL URL."""
    database_url = override or os.getenv("DATABASE_URL")
    if not database_url:
        raise RuntimeError(
            "DATABASE_URL is not configured. Copy .env.example to .env "
            "and set the database credentials."
        )
    return database_url


def create_database_engine(
    database_url: str | None = None,
    *,
    echo: bool = False,
) -> Engine:
    """Create an engine. Tests may pass an isolated SQLite URL."""
    url = get_database_url(database_url)
    connect_args = (
        {"check_same_thread": False}
        if url.startswith("sqlite")
        else {}
    )
    return create_engine(
        url,
        echo=echo,
        pool_pre_ping=True,
        connect_args=connect_args,
    )


def create_session_factory(engine: Engine) -> sessionmaker[Session]:
    """Create sessions that keep ORM values usable after commit."""
    return sessionmaker(
        bind=engine,
        class_=Session,
        expire_on_commit=False,
    )


@lru_cache(maxsize=1)
def get_engine() -> Engine:
    """Return the process-wide application engine."""
    return create_database_engine()


@lru_cache(maxsize=1)
def get_session_factory() -> sessionmaker[Session]:
    """Return the process-wide session factory."""
    return create_session_factory(get_engine())


@contextmanager
def session_scope(
    factory: sessionmaker[Session] | None = None,
) -> Iterator[Session]:
    """Commit a unit of work, rolling it back if anything fails."""
    session_factory = factory or get_session_factory()
    session = session_factory()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()

