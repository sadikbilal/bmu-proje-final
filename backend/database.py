"""PostgreSQL yapılandırması. İçe aktarma sırasında bağlantı kurulmaz."""

import os
from collections.abc import Iterator

from fastapi import Request
from sqlalchemy import URL, Engine, create_engine
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session


def database_url() -> URL:
    configured = os.environ.get("DATABASE_URL")
    if configured:
        url = make_url(configured)
        if url.drivername not in {"postgresql", "postgresql+psycopg"}:
            raise ValueError("Yalnız PostgreSQL desteklenir")
        return url.set(drivername="postgresql+psycopg")
    return URL.create(
        "postgresql+psycopg",
        username=os.environ.get("POSTGRES_USER", "bmu"),
        password=os.environ.get("POSTGRES_PASSWORD", "bmu_local_dev"),
        host=os.environ.get("POSTGRES_HOST", "127.0.0.1"),
        port=int(os.environ.get("POSTGRES_PORT", "5432")),
        database=os.environ.get("POSTGRES_DB", "bmu"),
    )


def make_engine() -> Engine:
    return create_engine(database_url(), pool_pre_ping=True, connect_args={"connect_timeout": 3})


def get_session(request: Request) -> Iterator[Session]:
    with Session(request.app.state.engine, expire_on_commit=False) as session:
        yield session
