import json
import logging
import sqlite3
import time
from contextlib import contextmanager
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

LOG_DIR = Path("logs")
LOG_DIR.mkdir(exist_ok=True)
JSONL_PATH = LOG_DIR / "requests.jsonl"
SQLITE_PATH = LOG_DIR / "metrics.db"

_SCHEMA = """
CREATE TABLE IF NOT EXISTS requests (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ts TEXT NOT NULL,
    question TEXT,
    model TEXT,
    sql TEXT,
    status TEXT,           -- success | empty | error
    error_type TEXT,       -- model_unavailable | model_response | sql_execution | network | unknown
    error_message TEXT,
    count_attempt INTEGER,
    rows INTEGER,
    latency_ms INTEGER,
    prompt_tokens INTEGER,
    completion_tokens INTEGER
);
"""


def _init_db():
    with sqlite3.connect(SQLITE_PATH) as con:
        con.execute(_SCHEMA)
        con.commit()


_init_db()


def record_request(
    *,
    question: str,
    status: str,
    model: str | None = None,
    sql: str | None = None,
    error_type: str | None = None,
    error_message: str | None = None,
    count_attempt: int | None = None,
    rows: int | None = None,
    latency_ms: int | None = None,
    prompt_tokens: int | None = None,
    completion_tokens: int | None = None,
) -> None:
    ts = time.strftime("%Y-%m-%dT%H:%M:%S%z")
    record = {
        "ts": ts,
        "question": question,
        "model": model,
        "sql": sql,
        "status": status,
        "error_type": error_type,
        "error_message": error_message,
        "count_attempt": count_attempt,
        "rows": rows,
        "latency_ms": latency_ms,
        "prompt_tokens": prompt_tokens,
        "completion_tokens": completion_tokens,
    }

    # JSONL
    try:
        with JSONL_PATH.open("a", encoding="utf-8") as f:
            f.write(json.dumps(record, ensure_ascii=False) + "\n")
    except Exception as e:
        logger.warning("Failed to write JSONL metric: %s", e)

    # SQLite
    try:
        with sqlite3.connect(SQLITE_PATH) as con:
            con.execute(
                """
                INSERT INTO requests
                (ts, question, model, sql, status, error_type, error_message,
                 count_attempt, rows, latency_ms, prompt_tokens, completion_tokens)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    ts, question, model, sql, status, error_type, error_message,
                    count_attempt, rows, latency_ms, prompt_tokens, completion_tokens,
                ),
            )
            con.commit()
    except Exception as e:
        logger.warning("Failed to write SQLite metric: %s", e)


@contextmanager
def timed():
    """Замер времени: with timed() as t: ...; t['ms']."""
    start = time.perf_counter()
    holder: dict[str, Any] = {}
    try:
        yield holder
    finally:
        holder["ms"] = int((time.perf_counter() - start) * 1000)