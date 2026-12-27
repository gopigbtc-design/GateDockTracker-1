"""Database engine / session management for SQLite and Microsoft SQL Server."""
from __future__ import annotations

import time
from contextlib import contextmanager
from urllib.parse import quote_plus

from sqlalchemy import create_engine, event
from sqlalchemy.engine import Engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from . import config
from .services import metrics


class Base(DeclarativeBase):
    pass


_engine: Engine | None = None
SessionLocal = sessionmaker(autoflush=False, expire_on_commit=False)


def build_url(dbcfg: dict) -> str:
    if dbcfg.get("type") == "mssql":
        m = dbcfg.get("mssql", {})
        pwd = m.get("password") or config.decrypt(m.get("password_enc", ""))
        return (f"mssql+pymssql://{quote_plus(m.get('username', ''))}:{quote_plus(pwd)}@"
                f"{m.get('server', '')}:{int(m.get('port') or 1433)}/{m.get('database', '')}?charset=utf8")
    path = dbcfg.get("sqlite_path") or str(config.data_dir() / "gdt.db")
    return f"sqlite:///{path}"


def make_engine(dbcfg: dict, instrument: bool = True) -> Engine:
    url = build_url(dbcfg)
    if url.startswith("sqlite"):
        eng = create_engine(url, connect_args={"check_same_thread": False, "timeout": 30}, pool_pre_ping=True)

        @event.listens_for(eng, "connect")
        def _pragmas(dbapi_conn, _rec):  # noqa: ANN001
            cur = dbapi_conn.cursor()
            cur.execute("PRAGMA journal_mode=WAL")
            cur.execute("PRAGMA foreign_keys=ON")
            cur.execute("PRAGMA synchronous=NORMAL")
            cur.close()
    else:
        eng = create_engine(url, pool_pre_ping=True, pool_size=10, max_overflow=20, pool_recycle=1800,
                            deprecate_large_types=True)
    if instrument:
        @event.listens_for(eng, "before_cursor_execute")
        def _before(conn, cursor, statement, params, context, executemany):  # noqa: ANN001
            conn.info.setdefault("qstart", []).append(time.perf_counter())

        @event.listens_for(eng, "after_cursor_execute")
        def _after(conn, cursor, statement, params, context, executemany):  # noqa: ANN001
            start = conn.info["qstart"].pop(-1)
            metrics.record_query(statement, (time.perf_counter() - start) * 1000)
    return eng


def init_engine() -> Engine:
    global _engine
    cfg = config.load()
    _engine = make_engine(cfg["db"])
    SessionLocal.configure(bind=_engine)
    return _engine


def engine() -> Engine:
    if _engine is None:
        init_engine()
    return _engine  # type: ignore[return-value]


def db_type() -> str:
    return "mssql" if engine().dialect.name == "mssql" else "sqlite"


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


@contextmanager
def session_scope():
    db = SessionLocal()
    try:
        yield db
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()
