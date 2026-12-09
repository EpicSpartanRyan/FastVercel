import os
from contextlib import contextmanager
from typing import Annotated

from fastapi import Depends
from sqlalchemy.engine import Engine
from sqlmodel import Session, SQLModel, create_engine

# Se importa por su efecto: registra el modelo en SQLModel.metadata para create_all().
from models.user import User  # noqa: F401

DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./fastvercel.db")

# The engine created at startup by the lifespan dependency below, shared
# with requests. It stays a module slot on purpose: a lifespan-scoped
# dependency cannot see the app, so there is no other bridge between the
# lifespan path and the request path — and with lifespan="off" (Vercel /
# Mangum) FastAPI never resolves lifespan dependencies at all, raising
# DependencyScopeError instead, so requests fall back to creating the
# engine lazily on first use. See _engine_for_request().
_engine: Engine | None = None


def _build_engine() -> Engine:
    connect_args = {"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {}
    return create_engine(DATABASE_URL, connect_args=connect_args)


def _create_tables(engine: Engine) -> None:
    SQLModel.metadata.create_all(engine)
    _ensure_user_auth_columns(engine)


def _ensure_user_auth_columns(engine):
    """Migration-safe: create_all() never adds columns to an existing table,
    so a dev database created before auth keeps working. Adds the two
    nullable auth columns when they are missing; a no-op otherwise.
    SQLite only: other engines get fresh tables from create_all()."""
    if not str(engine.url).startswith("sqlite"):
        return
    with engine.begin() as conn:
        existing = {
            row[1] for row in conn.exec_driver_sql("PRAGMA table_info(users)")
        }
        for column in ("provider", "provider_subject"):
            if column not in existing:
                conn.exec_driver_sql(
                    f"ALTER TABLE users ADD COLUMN {column} TEXT"
                )


def get_engine():
    """Lifespan-scoped dependency: the engine is created once at startup,
    shared with requests through `_engine`, and disposed at shutdown.
    Registered at app level in main.py as startup-only work, through
    `create_db_and_tables` below, which consumes its yielded value."""
    global _engine
    _engine = _build_engine()
    try:
        yield _engine
    finally:
        _engine.dispose()
        _engine = None


# Lifespan-scoped handle on the engine, for dependencies that run at startup.
EngineDep = Annotated[Engine, Depends(get_engine, scope="lifespan")]


def create_db_and_tables(engine: EngineDep) -> None:
    """Startup-only work (app-level lifespan dependency in main.py):
    create the tables and the idempotent auth-column migration, once,
    against the engine created by `get_engine`."""
    _create_tables(engine)


def _engine_for_request() -> Engine:
    """Engine for a request: the one created at startup when lifespan ran;
    otherwise lazily created on first use — Vercel/Mangum runs with
    lifespan="off", so the lifespan dependency never resolves there and
    FastAPI would raise DependencyScopeError if a route depended on it.
    Tables are created together with the engine on this path, so a fresh
    serverless database serves requests instead of failing with
    "no such table" (which is what happened there before this change)."""
    global _engine
    if _engine is None:
        _engine = _build_engine()
        _create_tables(_engine)
    return _engine


@contextmanager
def session_context():
    with Session(_engine_for_request()) as session:
        yield session


def get_session():
    with session_context() as session:
        yield session


# For FastAPI routes, we can use Depends to inject the session.
SessionDep = Annotated[Session, Depends(get_session)]
