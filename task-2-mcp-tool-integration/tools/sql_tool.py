"""Safe, read-only SQL query tool for the OpsFlo MCP Server.

Security guards enforced here:
1. Opens SQLite in strict read-only URI mode (?mode=ro).
2. Strips comments and rejects multiple statements (semicolon chaining).
3. Allows only SELECT (or WITH ... SELECT) statements.
4. Blocks mutating / schema / pragma keywords anywhere in the query.
5. Enforces a table allowlist and a maximum returned row limit.
"""

from __future__ import annotations

import re
import sqlite3
from pathlib import Path
from typing import Any

DEFAULT_DB_PATH = Path(__file__).resolve().parent.parent / "database" / "sample.db"
ALLOWED_TABLES = frozenset({"equipment", "maintenance_complaints", "downtime_logs"})
MAX_ROWS = 50

FORBIDDEN_KEYWORDS = re.compile(
    r"\b(INSERT|UPDATE|DELETE|DROP|ALTER|CREATE|REPLACE|TRUNCATE|ATTACH|DETACH|PRAGMA|VACUUM|REINDEX|EXEC|EXECUTE)\b",
    re.IGNORECASE,
)
TABLE_REF_PATTERN = re.compile(r"\b(?:FROM|JOIN)\s+[`\"\[]?([A-Za-z_][A-Za-z0-9_]*)[`\"\]]?", re.IGNORECASE)


def _strip_sql_comments(sql: str) -> str:
    """Remove -- single-line and /* ... */ block comments before validation."""
    without_block = re.sub(r"/\*.*?\*/", " ", sql, flags=re.DOTALL)
    return re.sub(r"--[^\n]*", " ", without_block)


def validate_select_query(query: str) -> tuple[bool, str]:
    """Validate that a SQL query is a single safe SELECT against allowed tables."""
    if not query or not query.strip():
        return False, "SQL query cannot be empty."

    cleaned = _strip_sql_comments(query).strip()
    # Allow a single trailing semicolon, reject any other semicolon (multi-statement).
    if cleaned.endswith(";"):
        cleaned = cleaned[:-1].strip()
    if ";" in cleaned:
        return False, "Blocked: multiple SQL statements are not permitted."

    upper = cleaned.upper()
    if not (upper.startswith("SELECT") or upper.startswith("WITH")):
        return False, "Blocked: only read-only SELECT queries are allowed."

    forbidden_match = FORBIDDEN_KEYWORDS.search(cleaned)
    if forbidden_match:
        return False, f"Blocked: forbidden SQL keyword '{forbidden_match.group(1).upper()}' detected."

    referenced_tables = {m.lower() for m in TABLE_REF_PATTERN.findall(cleaned)}
    disallowed = sorted(referenced_tables - ALLOWED_TABLES)
    if disallowed:
        return False, (
            f"Blocked: access to table(s) {disallowed} is not allowed. "
            f"Allowed tables: {sorted(ALLOWED_TABLES)}."
        )

    return True, cleaned


def _connect_readonly(db_path: Path) -> sqlite3.Connection:
    """Open an SQLite connection in strict read-only mode."""
    resolved = db_path.resolve()
    if not resolved.exists():
        raise FileNotFoundError(f"Database not found at {resolved}. Run database/init_db.py first.")
    uri = f"file:{resolved.as_posix()}?mode=ro"
    conn = sqlite3.connect(uri, uri=True, timeout=5.0)
    conn.row_factory = sqlite3.Row
    return conn


def get_database_schema(db_path: Path = DEFAULT_DB_PATH) -> dict[str, Any]:
    """Return schema information for all allowlisted tables."""
    with _connect_readonly(db_path) as conn:
        schema: dict[str, list[dict[str, str]]] = {}
        for table in sorted(ALLOWED_TABLES):
            rows = conn.execute(f"PRAGMA table_info({table})").fetchall()
            schema[table] = [
                {"column": row["name"], "type": row["type"], "nullable": "NO" if row["notnull"] else "YES"}
                for row in rows
            ]
    return {"allowed_tables": sorted(ALLOWED_TABLES), "schema": schema}


def run_sql_query(query: str, max_rows: int = MAX_ROWS, db_path: Path = DEFAULT_DB_PATH) -> dict[str, Any]:
    """Execute a validated read-only SELECT query and return structured JSON data."""
    is_valid, result_or_error = validate_select_query(query)
    if not is_valid:
        return {"ok": False, "error": result_or_error, "query": query}

    limit = max(1, min(int(max_rows), MAX_ROWS))
    safe_query = result_or_error

    try:
        with _connect_readonly(db_path) as conn:
            cursor = conn.execute(safe_query)
            raw_rows = cursor.fetchmany(limit + 1)
            truncated = len(raw_rows) > limit
            rows = [dict(row) for row in raw_rows[:limit]]
            columns = [desc[0] for desc in cursor.description] if cursor.description else []
            return {
                "ok": True,
                "query": safe_query,
                "columns": columns,
                "row_count": len(rows),
                "truncated": truncated,
                "rows": rows,
            }
    except sqlite3.Error as exc:
        return {"ok": False, "error": f"SQLite error: {exc}", "query": safe_query}
    except FileNotFoundError as exc:
        return {"ok": False, "error": str(exc), "query": safe_query}
