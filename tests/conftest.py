"""Shared pytest fixtures.

Each test gets its own temporary SQLite file and the FastAPI ``get_db``
dependency is overridden to use it, so tests never touch the real
``data/app.db`` used by the running application and cannot interfere with
each other.
"""
from __future__ import annotations

from pathlib import Path
from typing import Iterator

import pytest
from fastapi.testclient import TestClient

from app.database import create_connection, get_db, init_db
from app.main import app


@pytest.fixture()
def client(tmp_path: Path) -> Iterator[TestClient]:
    db_path = tmp_path / "test.db"
    init_db(db_path)

    def _override_get_db() -> Iterator:
        conn = create_connection(db_path)
        try:
            yield conn
        finally:
            conn.close()

    app.dependency_overrides[get_db] = _override_get_db
    try:
        # Intentionally not used as a context manager: entering/exiting
        # TestClient triggers the app's startup event, which would call
        # init_db() against the *default* on-disk database path. The schema
        # for this test's temporary database was already created above via
        # init_db(db_path), so no lifespan events are needed here.
        test_client = TestClient(app)
        yield test_client
    finally:
        app.dependency_overrides.pop(get_db, None)
