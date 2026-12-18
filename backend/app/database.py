from __future__ import annotations

from pathlib import Path

from sqlalchemy import create_engine, text
from sqlalchemy.orm import DeclarativeBase, sessionmaker
from sqlalchemy.pool import NullPool

from app.config import get_settings

BACKEND_ROOT = Path(__file__).resolve().parents[1]


class Base(DeclarativeBase):
    pass


def resolve_url(url: str) -> str:
    if url.startswith("sqlite:///./"):
        relative = url.removeprefix("sqlite:///./")
        path = (BACKEND_ROOT / relative).resolve()
        path.parent.mkdir(parents=True, exist_ok=True)
        return "sqlite:///" + path.as_posix()
    return url


def make_engine(url: str):
    resolved = resolve_url(url)
    if resolved.startswith("sqlite"):
        return create_engine(resolved, connect_args={"check_same_thread": False}, poolclass=NullPool)
    connect_args = {}
    if "sslmode=" not in resolved:
        connect_args["sslmode"] = get_settings().db_sslmode
    return create_engine(resolved, pool_pre_ping=True, pool_size=5, max_overflow=10, connect_args=connect_args)


engine = make_engine(get_settings().database_url)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)


def configure_engine(url: str) -> None:
    global engine, SessionLocal
    engine.dispose()
    engine = make_engine(url)
    SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)


def ping() -> bool:
    with engine.connect() as connection:
        connection.execute(text("SELECT 1"))
    return True


def active_url() -> str:
    return str(engine.url)
