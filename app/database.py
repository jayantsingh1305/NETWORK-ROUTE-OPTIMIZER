"""SQLite connection management and schema initialization.

The database file lives under ``data/app.db`` by default so that history and
topology survive application restarts. Tests override the ``get_db``
dependency to point at a temporary database file instead of touching this
default location.
"""
from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Iterator, Union

DEFAULT_DB_PATH = Path(__file__).resolve().parent.parent / "data" / "app.db"

SCHEMA = """
CREATE TABLE IF NOT EXISTS nodes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE
);

CREATE TABLE IF NOT EXISTS edges (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    source_id INTEGER NOT NULL REFERENCES nodes(id) ON DELETE CASCADE,
    destination_id INTEGER NOT NULL REFERENCES nodes(id) ON DELETE CASCADE,
    latency REAL NOT NULL CHECK (latency > 0),
    UNIQUE (source_id, destination_id)
);

CREATE TABLE IF NOT EXISTS route_history (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    source TEXT NOT NULL,
    destination TEXT NOT NULL,
    total_latency REAL NOT NULL,
    path TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_route_history_created_at ON route_history (created_at);
CREATE INDEX IF NOT EXISTS idx_route_history_source ON route_history (source);
CREATE INDEX IF NOT EXISTS idx_route_history_destination ON route_history (destination);
"""


def create_connection(db_path: Union[Path, str]) -> sqlite3.Connection:
    """Open a new SQLite connection with sane defaults (row access by name,
    foreign key enforcement enabled per-connection as SQLite requires)."""
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db(db_path: Union[Path, str] = DEFAULT_DB_PATH) -> None:
    """Create the database file/directory and schema if they do not exist yet.

    This never inserts sample data - only the schema is created.
    """
    path = Path(db_path)
    if str(path) != ":memory:":
        path.parent.mkdir(parents=True, exist_ok=True)
    conn = create_connection(path)
    try:
        conn.executescript(SCHEMA)
        conn.commit()
    finally:
        conn.close()


def get_db() -> Iterator[sqlite3.Connection]:
    """FastAPI dependency yielding a request-scoped SQLite connection to the
    default on-disk database. Overridden in tests to use a temporary file."""
    conn = create_connection(DEFAULT_DB_PATH)
    try:
        yield conn
    finally:
        conn.close()
