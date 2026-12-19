"""Database configuration and read-only SQL execution helpers."""

from __future__ import annotations

import os
import re
import sqlite3
import time
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator

from dotenv import load_dotenv

ROOT_DIR = Path(__file__).resolve().parent.parent
load_dotenv(ROOT_DIR / ".env")

FORBIDDEN_SQL_KEYWORDS = re.compile(
    r"\b("
    r"INSERT|UPDATE|DELETE|DROP|ALTER|PRAGMA|ATTACH|DETACH|CREATE|REPLACE|"
    r"VACUUM|REINDEX|BEGIN|COMMIT|ROLLBACK|SAVEPOINT|RELEASE|TRIGGER|EXPLAIN"
    r")\b",
    re.IGNORECASE,
)


def resolve_db_path() -> Path:
    """Resolve SQLite database path from DATABASE_URL or default to ROOT_DIR/voicetrace.db."""
    db_url = os.getenv("DATABASE_URL", "sqlite:///./voicetrace.db").strip()
    if db_url.startswith("sqlite:///"):
        raw_path = db_url[len("sqlite:///") :]
        candidate = Path(raw_path)
        if candidate.is_absolute():
            return candidate
        # Normalize ./voicetrace.db or ../voicetrace.db relative to project root
        cleaned = raw_path.lstrip("./\\")
        if cleaned.startswith("..\\") or cleaned.startswith("../"):
            cleaned = cleaned[3:]
        root_candidate = (ROOT_DIR / cleaned).resolve()
        if root_candidate.exists():
            return root_candidate
        cwd_candidate = (Path.cwd() / candidate).resolve()
        if cwd_candidate.exists():
            return cwd_candidate
        return root_candidate
    return (ROOT_DIR / "voicetrace.db").resolve()


@contextmanager
def get_connection(readonly: bool = True) -> Iterator[sqlite3.Connection]:
    """Yield a SQLite connection configured with row_factory."""
    db_path = resolve_db_path()
    if readonly:
        uri = f"file:{db_path.as_posix()}?mode=ro"
        conn = sqlite3.connect(uri, uri=True, check_same_thread=False)
    else:
        conn = sqlite3.connect(str(db_path), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
    finally:
        conn.close()


def _strip_sql_comments_and_strings(sql: str) -> str:
    """Remove SQL comments and single-quoted string literals for safe keyword inspection."""
    # Remove block comments and line comments
    no_block = re.sub(r"/\*.*?\*/", " ", sql, flags=re.DOTALL)
    no_line = re.sub(r"--[^\r\n]*", " ", no_block)
    # Replace single-quoted string literals with ''
    return re.sub(r"'(?:''|[^'])*'", "''", no_line)


def validate_readonly_sql(sql: str) -> str:
    """Validate that SQL is a single read-only SELECT or WITH statement."""
    cleaned = sql.strip()
    if not cleaned:
        raise ValueError("Only single-statement read-only SELECT or WITH queries are permitted.")

    # Allow at most one trailing semicolon
    if cleaned.endswith(";"):
        cleaned = cleaned[:-1].strip()

    sanitized_for_scan = _strip_sql_comments_and_strings(cleaned)
    if ";" in sanitized_for_scan:
        raise ValueError("Only single-statement read-only SELECT or WITH queries are permitted.")

    tokens = sanitized_for_scan.strip().split()
    if not tokens or tokens[0].upper() not in ("SELECT", "WITH"):
        raise ValueError("Only single-statement read-only SELECT or WITH queries are permitted.")

    if FORBIDDEN_SQL_KEYWORDS.search(sanitized_for_scan):
        raise ValueError("Only single-statement read-only SELECT or WITH queries are permitted.")

    return cleaned


def _readonly_authorizer(
    action: int,
    arg1: str | None,
    arg2: str | None,
    db_name: str | None,
    trigger_name: str | None,
) -> int:
    """SQLite engine-level authorizer allowing only SELECT and READ operations."""
    allowed = {
        sqlite3.SQLITE_SELECT,
        sqlite3.SQLITE_READ,
        sqlite3.SQLITE_FUNCTION,
    }
    return sqlite3.SQLITE_OK if action in allowed else sqlite3.SQLITE_DENY


def execute_readonly_sql(sql: str, limit: int = 200) -> dict[str, Any]:
    """Execute a validated read-only SQL query and return columns, rows, and timing."""
    validated_sql = validate_readonly_sql(sql)
    start = time.perf_counter()
    with get_connection(readonly=True) as conn:
        conn.set_authorizer(_readonly_authorizer)
        cursor = conn.execute(validated_sql)
        columns = [desc[0] for desc in (cursor.description or [])]
        fetched = cursor.fetchmany(limit + 1)
        truncated = len(fetched) > limit
        rows = [list(row) for row in fetched[:limit]]
    elapsed_ms = round((time.perf_counter() - start) * 1000.0, 2)
    return {
        "columns": columns,
        "rows": rows,
        "row_count": len(rows),
        "truncated": truncated,
        "execution_ms": elapsed_ms,
    }
