"""Use a new ephemeral PostgreSQL database. Never publish fixtures into the running site."""

import os
from pathlib import Path
from uuid import uuid4

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url

root = make_url(
    os.environ.get("DATABASE_URL", "postgresql+psycopg://origins:local@localhost:55432/origins")
)
name = "test_" + uuid4().hex
os.environ["DATABASE_URL"] = root.set(database=name).render_as_string(hide_password=False)
os.environ["APP_ENV"] = "test"
os.environ["APP_ORIGIN"] = "http://localhost:8080"
os.environ["LLM_API_KEY"] = ""
os.environ["LLM_MODEL"] = ""


@pytest.fixture(scope="session", autouse=True)
def isolated():
    from app.db import engine
    from app.seed import seed

    with create_engine(root, isolation_level="AUTOCOMMIT").connect() as conn:
        conn.execute(text("create database " + name))
        try:
            command.upgrade(Config(Path("alembic.ini")), "head")
            seed()
            yield
        finally:
            engine.dispose()
            conn.execute(text("drop database " + name + " with (force)"))
