import sqlite3
from contextlib import closing
from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from app.core.config import settings

COST_COLUMNS = (
    "input_cost_usd",
    "output_cost_usd",
    "total_cost_usd",
)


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
                    created_at TEXT NOT NULL,
                    input_cost_usd TEXT NULL,
                    output_cost_usd TEXT NULL,
                    total_cost_usd TEXT NULL
                )
                """
            )
            existing_columns = {
                row["name"]
                for row in connection.execute(
                    "PRAGMA table_info(usage_records)"
                ).fetchall()
            }
            for column in COST_COLUMNS:
                if column not in existing_columns:
                    connection.execute(
                        f"ALTER TABLE usage_records ADD COLUMN {column} TEXT NULL"
                    )


def _serialize_cost(cost: Decimal | None) -> str | None:
    return format(cost, "f") if cost is not None else None


def record_usage(
    endpoint: str,
    model: str,
    input_tokens: int,
    output_tokens: int,
    total_tokens: int,
    input_cost_usd: Decimal | None = None,
    output_cost_usd: Decimal | None = None,
    total_cost_usd: Decimal | None = None,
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
                    created_at,
                    input_cost_usd,
                    output_cost_usd,
                    total_cost_usd
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    endpoint,
                    model,
                    input_tokens,
                    output_tokens,
                    total_tokens,
                    created_at,
                    _serialize_cost(input_cost_usd),
                    _serialize_cost(output_cost_usd),
                    _serialize_cost(total_cost_usd),
                ),
            )


def _sum_decimal_costs(rows: list[sqlite3.Row], column: str) -> Decimal:
    return sum(
        (Decimal(row[column]) for row in rows if row[column] is not None),
        Decimal("0"),
    )


def get_usage_summary() -> dict:
    initialize_usage_db()
    with closing(get_connection()) as connection:
        summary_row = connection.execute(
            """
            SELECT
                COUNT(*) AS total_requests,
                COALESCE(SUM(input_tokens), 0) AS total_input_tokens,
                COALESCE(SUM(output_tokens), 0) AS total_output_tokens,
                COALESCE(SUM(total_tokens), 0) AS total_tokens,
                COUNT(total_cost_usd) AS priced_requests,
                COALESCE(SUM(CASE WHEN total_cost_usd IS NULL THEN 1 ELSE 0 END), 0) AS unpriced_requests
            FROM usage_records
            """
        ).fetchone()
        cost_rows = connection.execute(
            """
            SELECT input_cost_usd, output_cost_usd, total_cost_usd
            FROM usage_records
            WHERE total_cost_usd IS NOT NULL
            """
        ).fetchall()

    priced_requests = summary_row["priced_requests"]
    if priced_requests == 0:
        total_input_cost_usd = None
        total_output_cost_usd = None
        total_cost_usd = None
    else:
        total_input_cost_usd = _sum_decimal_costs(cost_rows, "input_cost_usd")
        total_output_cost_usd = _sum_decimal_costs(cost_rows, "output_cost_usd")
        total_cost_usd = _sum_decimal_costs(cost_rows, "total_cost_usd")

    return {
        "total_requests": summary_row["total_requests"],
        "total_input_tokens": summary_row["total_input_tokens"],
        "total_output_tokens": summary_row["total_output_tokens"],
        "total_tokens": summary_row["total_tokens"],
        "priced_requests": priced_requests,
        "unpriced_requests": summary_row["unpriced_requests"],
        "total_input_cost_usd": total_input_cost_usd,
        "total_output_cost_usd": total_output_cost_usd,
        "total_cost_usd": total_cost_usd,
    }


@dataclass
class _UsageAccumulator:
    total_requests: int = 0
    total_input_tokens: int = 0
    total_output_tokens: int = 0
    total_tokens: int = 0
    priced_requests: int = 0
    unpriced_requests: int = 0
    total_input_cost_usd: Decimal = Decimal("0")
    total_output_cost_usd: Decimal = Decimal("0")
    total_cost_usd: Decimal = Decimal("0")

    def add_row(self, row: sqlite3.Row) -> None:
        self.total_requests += 1
        self.total_input_tokens += row["input_tokens"]
        self.total_output_tokens += row["output_tokens"]
        self.total_tokens += row["total_tokens"]

        if row["total_cost_usd"] is not None:
            self.priced_requests += 1
            if row["input_cost_usd"] is not None:
                self.total_input_cost_usd += Decimal(row["input_cost_usd"])
            if row["output_cost_usd"] is not None:
                self.total_output_cost_usd += Decimal(row["output_cost_usd"])
            self.total_cost_usd += Decimal(row["total_cost_usd"])
        else:
            self.unpriced_requests += 1

    def to_summary_dict(self) -> dict:
        has_priced = self.priced_requests > 0
        return {
            "total_requests": self.total_requests,
            "total_input_tokens": self.total_input_tokens,
            "total_output_tokens": self.total_output_tokens,
            "total_tokens": self.total_tokens,
            "priced_requests": self.priced_requests,
            "unpriced_requests": self.unpriced_requests,
            "total_input_cost_usd": self.total_input_cost_usd if has_priced else None,
            "total_output_cost_usd": self.total_output_cost_usd if has_priced else None,
            "total_cost_usd": self.total_cost_usd if has_priced else None,
        }


def _extract_utc_date(created_at: str) -> str:
    parsed = datetime.fromisoformat(created_at)
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    else:
        parsed = parsed.astimezone(timezone.utc)
    return parsed.date().isoformat()


def get_usage_analytics() -> dict:
    initialize_usage_db()
    with closing(get_connection()) as connection:
        rows = connection.execute(
            """
            SELECT
                endpoint,
                model,
                input_tokens,
                output_tokens,
                total_tokens,
                created_at,
                input_cost_usd,
                output_cost_usd,
                total_cost_usd
            FROM usage_records
            """
        ).fetchall()

    overall = _UsageAccumulator()
    by_model: dict[str, _UsageAccumulator] = {}
    by_endpoint: dict[str, _UsageAccumulator] = {}
    by_day: dict[str, _UsageAccumulator] = {}

    for row in rows:
        overall.add_row(row)

        model_key = row["model"]
        by_model.setdefault(model_key, _UsageAccumulator()).add_row(row)

        endpoint_key = row["endpoint"]
        by_endpoint.setdefault(endpoint_key, _UsageAccumulator()).add_row(row)

        utc_date = _extract_utc_date(row["created_at"])
        by_day.setdefault(utc_date, _UsageAccumulator()).add_row(row)

    return {
        "overall": overall.to_summary_dict(),
        "by_model": [
            {"model": model, **by_model[model].to_summary_dict()}
            for model in sorted(by_model)
        ],
        "by_endpoint": [
            {"endpoint": endpoint, **by_endpoint[endpoint].to_summary_dict()}
            for endpoint in sorted(by_endpoint)
        ],
        "daily": [
            {"date": day, **by_day[day].to_summary_dict()}
            for day in sorted(by_day)
        ],
    }
