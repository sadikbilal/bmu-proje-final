import os
from pathlib import Path
from uuid import uuid4

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine
from sqlalchemy.schema import CreateSchema, DropSchema

from backend.database import make_engine

ROOT = Path(__file__).resolve().parents[2]


def alembic_config(connection):
    config = Config(str(ROOT / "alembic.ini"))
    config.attributes["connection"] = connection
    return config


@pytest.fixture
def pg_engine():
    if os.environ.get("BMU_RUN_DB_TESTS") != "1":
        pytest.skip("PostgreSQL testleri için BMU_RUN_DB_TESTS=1 ayarlayın")
    admin = make_engine()
    schema = f"bmu_test_{uuid4().hex}"
    with admin.begin() as connection:
        connection.execute(CreateSchema(schema))
    engine = create_engine(
        admin.url,
        connect_args={
            "connect_timeout": 3,
            "options": f"-csearch_path={schema}",
        },
    )
    try:
        with engine.begin() as connection:
            command.upgrade(alembic_config(connection), "head")
        yield engine
    finally:
        engine.dispose()
        # Yalnız bu testin UUID adlı şeması silinir; public/demo kayıtlarına dokunulmaz.
        with admin.begin() as connection:
            connection.execute(DropSchema(schema, cascade=True))
        admin.dispose()
