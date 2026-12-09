import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
from app.core.config import settings


def get_connection():
    db_path = Path(settings.USAGE_DB_PATH)
    if db_path.parent != Path("."):
        db_path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(
        str(db_path),
        timeout=10,
    )
    connection.row_factory = sqlite3.Row
    return connection


def initialize_usage_db() -> None:
    with closing(get_connection()) as connection:
        with connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS usage_records (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    endpoint TEXT NOT NULL,
                    model TEXT NOT NULL,
                    input_tokens INTEGER NOT NULL,
                    output_tokens INTEGER NOT NULL,
                    total_tokens INTEGER NOT NULL,
                    created_at TEXT NOT NULL
                )
                """
            )


def record_usage(
    endpoint: str,
    model: str,
    input_tokens: int,
    output_tokens: int,
    total_tokens: int,
) -> None:
    initialize_usage_db()
    created_at = datetime.now(timezone.utc).isoformat()
    with closing(get_connection()) as connection:
        with connection:
            connection.execute(
                """
                INSERT INTO usage_records (
                    endpoint,
                    model,
                    input_tokens,
                    output_tokens,
                    total_tokens,
                    created_at
                )
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    endpoint,
                    model,
                    input_tokens,
                    output_tokens,
                    total_tokens,
                    created_at,
                ),
            )


def get_usage_summary() -> dict:
    initialize_usage_db()
    with closing(get_connection()) as connection:
        row = connection.execute(
            """
            SELECT
                COUNT(*) AS total_requests,
                COALESCE(SUM(input_tokens), 0) AS total_input_tokens,
                COALESCE(SUM(output_tokens), 0) AS total_output_tokens,
                COALESCE(SUM(total_tokens), 0) AS total_tokens
            FROM usage_records
            """
        ).fetchone()
    return dict(row)
