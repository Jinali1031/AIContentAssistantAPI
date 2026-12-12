from contextlib import closing
from decimal import Decimal
import sqlite3
from unittest.mock import patch
from app.core.config import settings
from app.services.ai_service import AIServiceResult
from app.services.usage_service import (
    get_connection,
    get_usage_summary,
    initialize_usage_db,
    record_usage,
)


def _mock_ai_result(
    content: str = "Mock AI response",
    input_tokens: int = 10,
    output_tokens: int = 5,
    total_tokens: int = 15,
) -> AIServiceResult:
    return AIServiceResult(
        content=content,
        model="gpt-4.1-mini",
        input_tokens=input_tokens,
        output_tokens=output_tokens,
        total_tokens=total_tokens,
    )


def test_usage_summary_starts_empty(client):
    response = client.get("/usage")
    assert response.status_code == 200
    assert response.json() == {
        "total_requests": 0,
        "total_input_tokens": 0,
        "total_output_tokens": 0,
        "total_tokens": 0,
        "priced_requests": 0,
        "unpriced_requests": 0,
        "total_input_cost_usd": None,
        "total_output_cost_usd": None,
        "total_cost_usd": None,
    }


@patch("app.routes.ai.generate_ai_response")
def test_usage_recorded_after_successful_ai_request(mock_ai, client):
    mock_ai.return_value = _mock_ai_result(
        content="Generated content",
        input_tokens=20,
        output_tokens=10,
        total_tokens=30,
    )
    ai_response = client.post(
        "/ai/generate",
        json={"prompt": "Write a short summary about Python."},
    )
    assert ai_response.status_code == 200

    usage_response = client.get("/usage")
    assert usage_response.status_code == 200
    assert usage_response.json() == {
        "total_requests": 1,
        "total_input_tokens": 20,
        "total_output_tokens": 10,
        "total_tokens": 30,
        "priced_requests": 1,
        "unpriced_requests": 0,
        "total_input_cost_usd": "0.00000800",
        "total_output_cost_usd": "0.00001600",
        "total_cost_usd": "0.00002400",
    }


@patch("app.routes.ai.generate_ai_response")
def test_usage_aggregates_multiple_requests(mock_ai, client):
    mock_ai.side_effect = [
        _mock_ai_result(
            content="First response",
            input_tokens=15,
            output_tokens=5,
            total_tokens=20,
        ),
        _mock_ai_result(
            content="Second response",
            input_tokens=30,
            output_tokens=12,
            total_tokens=42,
        ),
    ]

    first = client.post(
        "/ai/generate",
        json={"prompt": "Write an intro about FastAPI."},
    )
    second = client.post(
        "/ai/summarize",
        json={"text": "FastAPI is a modern web framework for Python APIs."},
    )
    assert first.status_code == 200
    assert second.status_code == 200

    usage_response = client.get("/usage")
    assert usage_response.status_code == 200
    assert usage_response.json() == {
        "total_requests": 2,
        "total_input_tokens": 45,
        "total_output_tokens": 17,
        "total_tokens": 62,
        "priced_requests": 2,
        "unpriced_requests": 0,
        "total_input_cost_usd": "0.00001800",
        "total_output_cost_usd": "0.00002720",
        "total_cost_usd": "0.00004520",
    }


@patch("app.routes.ai.generate_ai_response")
def test_failed_ai_request_does_not_record_usage(mock_ai, client):
    mock_ai.side_effect = ValueError("AI service returned an empty response.")
    ai_response = client.post(
        "/ai/generate",
        json={"prompt": "Write a short introduction about Python."},
    )
    assert ai_response.status_code == 502

    usage_response = client.get("/usage")
    assert usage_response.status_code == 200
    assert usage_response.json() == {
        "total_requests": 0,
        "total_input_tokens": 0,
        "total_output_tokens": 0,
        "total_tokens": 0,
        "priced_requests": 0,
        "unpriced_requests": 0,
        "total_input_cost_usd": None,
        "total_output_cost_usd": None,
        "total_cost_usd": None,
    }


def test_usage_rejects_missing_api_key(unauthenticated_client):
    response = unauthenticated_client.get("/usage")
    assert response.status_code == 401
    assert response.json()["detail"] == "Invalid or missing API key."


def test_usage_rejects_invalid_api_key(unauthenticated_client):
    response = unauthenticated_client.get(
        "/usage",
        headers={"X-API-Key": "invalid-api-key"},
    )
    assert response.status_code == 401
    assert response.json()["detail"] == "Invalid or missing API key."


@patch("app.routes.ai.generate_ai_response")
def test_usage_endpoint_does_not_consume_ai_rate_limit(mock_ai, client):
    mock_ai.return_value = _mock_ai_result()
    for _ in range(settings.RATE_LIMIT_REQUESTS):
        response = client.post(
            "/ai/generate",
            json={"prompt": "Write a short introduction about Python."},
        )
        assert response.status_code == 200

    usage_response = client.get("/usage")
    assert usage_response.status_code == 200
    assert usage_response.json()["total_requests"] == settings.RATE_LIMIT_REQUESTS

    blocked_response = client.post(
        "/ai/generate",
        json={"prompt": "Write a short introduction about Python."},
    )
    assert blocked_response.status_code == 429


def test_initialize_usage_db_creates_all_ten_columns():
    initialize_usage_db()
    with closing(get_connection()) as connection:
        columns = [
            row["name"]
            for row in connection.execute(
                "PRAGMA table_info(usage_records)"
            ).fetchall()
        ]
    assert columns == [
        "id",
        "endpoint",
        "model",
        "input_tokens",
        "output_tokens",
        "total_tokens",
        "created_at",
        "input_cost_usd",
        "output_cost_usd",
        "total_cost_usd",
    ]


def test_initialize_usage_db_migrates_legacy_table_idempotently():
    with closing(sqlite3.connect(settings.USAGE_DB_PATH)) as connection:
        with connection:
            connection.execute(
                """
                CREATE TABLE usage_records (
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
            connection.execute(
                """
                INSERT INTO usage_records (
                    endpoint, model, input_tokens, output_tokens, total_tokens, created_at
                )
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    "/ai/generate",
                    "gpt-4.1-mini",
                    120,
                    40,
                    160,
                    "2026-12-01T00:00:00+00:00",
                ),
            )

    initialize_usage_db()
    initialize_usage_db()

    with closing(get_connection()) as connection:
        columns = [
            row["name"]
            for row in connection.execute(
                "PRAGMA table_info(usage_records)"
            ).fetchall()
        ]
        rows = connection.execute("SELECT * FROM usage_records").fetchall()

    assert len(columns) == 10
    assert "input_cost_usd" in columns
    assert "output_cost_usd" in columns
    assert "total_cost_usd" in columns
    assert len(rows) == 1
    row = dict(rows[0])
    assert row["endpoint"] == "/ai/generate"
    assert row["model"] == "gpt-4.1-mini"
    assert row["input_tokens"] == 120
    assert row["output_tokens"] == 40
    assert row["total_tokens"] == 160
    assert row["created_at"] == "2026-12-01T00:00:00+00:00"
    assert row["input_cost_usd"] is None
    assert row["output_cost_usd"] is None
    assert row["total_cost_usd"] is None


def test_record_usage_stores_decimal_costs_and_null_when_unavailable():
    record_usage(
        endpoint="/ai/generate",
        model="gpt-4.1-mini",
        input_tokens=1500,
        output_tokens=500,
        total_tokens=2000,
        input_cost_usd=Decimal("0.00060000"),
        output_cost_usd=Decimal("0.00080000"),
        total_cost_usd=Decimal("0.00140000"),
    )
    record_usage(
        endpoint="/ai/summarize",
        model="unknown-model",
        input_tokens=100,
        output_tokens=50,
        total_tokens=150,
    )

    with closing(get_connection()) as connection:
        rows = connection.execute(
            "SELECT * FROM usage_records ORDER BY id ASC"
        ).fetchall()

    assert len(rows) == 2
    first = dict(rows[0])
    assert first["input_cost_usd"] == "0.00060000"
    assert first["output_cost_usd"] == "0.00080000"
    assert first["total_cost_usd"] == "0.00140000"

    second = dict(rows[1])
    assert second["input_cost_usd"] is None
    assert second["output_cost_usd"] is None
    assert second["total_cost_usd"] is None

    assert get_usage_summary() == {
        "total_requests": 2,
        "total_input_tokens": 1600,
        "total_output_tokens": 550,
        "total_tokens": 2150,
        "priced_requests": 1,
        "unpriced_requests": 1,
        "total_input_cost_usd": Decimal("0.00060000"),
        "total_output_cost_usd": Decimal("0.00080000"),
        "total_cost_usd": Decimal("0.00140000"),
    }


@patch("app.routes.ai.generate_ai_response")
def test_ai_request_records_costs_for_known_model(mock_ai, client):
    mock_ai.return_value = AIServiceResult(
        content="Generated content",
        model="gpt-4.1-mini",
        input_tokens=1500,
        output_tokens=500,
        total_tokens=2000,
    )
    response = client.post(
        "/ai/generate",
        json={"prompt": "Write a short introduction about Python."},
    )
    assert response.status_code == 200
    assert response.json()["result"] == "Generated content"

    with closing(get_connection()) as connection:
        row = dict(
            connection.execute("SELECT * FROM usage_records").fetchone()
        )
    assert row["endpoint"] == "/ai/generate"
    assert row["model"] == "gpt-4.1-mini"
    assert row["input_tokens"] == 1500
    assert row["output_tokens"] == 500
    assert row["total_tokens"] == 2000
    assert row["input_cost_usd"] == "0.00060000"
    assert row["output_cost_usd"] == "0.00080000"
    assert row["total_cost_usd"] == "0.00140000"


@patch("app.routes.ai.generate_ai_response")
def test_ai_request_with_unknown_model_succeeds_with_null_costs(mock_ai, client):
    mock_ai.return_value = AIServiceResult(
        content="Summary text",
        model="unpriced-custom-model",
        input_tokens=200,
        output_tokens=80,
        total_tokens=280,
    )
    response = client.post(
        "/ai/summarize",
        json={"text": "FastAPI makes building modern Python APIs fast and clean."},
    )
    assert response.status_code == 200
    assert response.json()["result"] == "Summary text"

    with closing(get_connection()) as connection:
        row = dict(
            connection.execute("SELECT * FROM usage_records").fetchone()
        )
    assert row["endpoint"] == "/ai/summarize"
    assert row["model"] == "unpriced-custom-model"
    assert row["input_tokens"] == 200
    assert row["output_tokens"] == 80
    assert row["total_tokens"] == 280
    assert row["input_cost_usd"] is None
    assert row["output_cost_usd"] is None
    assert row["total_cost_usd"] is None


@patch("app.routes.ai.generate_ai_response")
def test_usage_summary_aggregates_mixed_priced_and_unpriced_requests(
    mock_ai, client
):
    mock_ai.side_effect = [
        AIServiceResult(
            content="First",
            model="gpt-4.1-mini",
            input_tokens=1000,
            output_tokens=500,
            total_tokens=1500,
        ),
        AIServiceResult(
            content="Second",
            model="unknown-model",
            input_tokens=300,
            output_tokens=100,
            total_tokens=400,
        ),
        AIServiceResult(
            content="Third",
            model="gpt-4.1-mini",
            input_tokens=500,
            output_tokens=250,
            total_tokens=750,
        ),
    ]

    assert (
        client.post("/ai/generate", json={"prompt": "First prompt"}).status_code
        == 200
    )
    assert (
        client.post(
            "/ai/summarize",
            json={"text": "Sufficiently long text for summarize endpoint."},
        ).status_code
        == 200
    )
    assert (
        client.post(
            "/ai/rewrite",
            json={"text": "Sufficiently long text for rewrite endpoint."},
        ).status_code
        == 200
    )

    usage_response = client.get("/usage")
    assert usage_response.status_code == 200
    assert usage_response.json() == {
        "total_requests": 3,
        "total_input_tokens": 1800,
        "total_output_tokens": 850,
        "total_tokens": 2650,
        "priced_requests": 2,
        "unpriced_requests": 1,
        "total_input_cost_usd": "0.00060000",
        "total_output_cost_usd": "0.00120000",
        "total_cost_usd": "0.00180000",
    }


@patch("app.routes.ai.generate_ai_response")
def test_usage_summary_all_unpriced_requests_returns_none_costs(
    mock_ai, client
):
    mock_ai.side_effect = [
        AIServiceResult(
            content="First",
            model="unknown-a",
            input_tokens=100,
            output_tokens=40,
            total_tokens=140,
        ),
        AIServiceResult(
            content="Second",
            model="unknown-b",
            input_tokens=250,
            output_tokens=60,
            total_tokens=310,
        ),
    ]

    assert (
        client.post("/ai/generate", json={"prompt": "First prompt"}).status_code
        == 200
    )
    assert (
        client.post("/ai/generate", json={"prompt": "Second prompt"}).status_code
        == 200
    )

    usage_response = client.get("/usage")
    assert usage_response.status_code == 200
    assert usage_response.json() == {
        "total_requests": 2,
        "total_input_tokens": 350,
        "total_output_tokens": 100,
        "total_tokens": 450,
        "priced_requests": 0,
        "unpriced_requests": 2,
        "total_input_cost_usd": None,
        "total_output_cost_usd": None,
        "total_cost_usd": None,
    }


def test_usage_summary_preserves_historical_null_costs_as_unpriced(client):
    with closing(sqlite3.connect(settings.USAGE_DB_PATH)) as connection:
        with connection:
            connection.execute(
                """
                CREATE TABLE usage_records (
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
            connection.execute(
                """
                INSERT INTO usage_records (
                    endpoint, model, input_tokens, output_tokens, total_tokens, created_at
                )
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    "/ai/generate",
                    "gpt-4.1-mini",
                    400,
                    100,
                    500,
                    "2026-12-01T00:00:00+00:00",
                ),
            )

    initial_summary = client.get("/usage")
    assert initial_summary.status_code == 200
    assert initial_summary.json() == {
        "total_requests": 1,
        "total_input_tokens": 400,
        "total_output_tokens": 100,
        "total_tokens": 500,
        "priced_requests": 0,
        "unpriced_requests": 1,
        "total_input_cost_usd": None,
        "total_output_cost_usd": None,
        "total_cost_usd": None,
    }

    with patch(
        "app.routes.ai.generate_ai_response",
        return_value=AIServiceResult(
            content="New response",
            model="gpt-4.1-mini",
            input_tokens=1000,
            output_tokens=500,
            total_tokens=1500,
        ),
    ):
        assert (
            client.post("/ai/generate", json={"prompt": "New prompt"}).status_code
            == 200
        )

    updated_summary = client.get("/usage")
    assert updated_summary.status_code == 200
    assert updated_summary.json() == {
        "total_requests": 2,
        "total_input_tokens": 1400,
        "total_output_tokens": 600,
        "total_tokens": 2000,
        "priced_requests": 1,
        "unpriced_requests": 1,
        "total_input_cost_usd": "0.00040000",
        "total_output_cost_usd": "0.00080000",
        "total_cost_usd": "0.00120000",
    }


def _insert_usage_row(
    *,
    endpoint: str,
    model: str,
    input_tokens: int,
    output_tokens: int,
    total_tokens: int,
    created_at: str,
    input_cost_usd: str | None = None,
    output_cost_usd: str | None = None,
    total_cost_usd: str | None = None,
) -> None:
    initialize_usage_db()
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
                    input_cost_usd,
                    output_cost_usd,
                    total_cost_usd,
                ),
            )


def test_analytics_usage_empty_db(client):
    response = client.get("/analytics/usage")
    assert response.status_code == 200
    assert response.json() == {
        "overall": {
            "total_requests": 0,
            "total_input_tokens": 0,
            "total_output_tokens": 0,
            "total_tokens": 0,
            "priced_requests": 0,
            "unpriced_requests": 0,
            "total_input_cost_usd": None,
            "total_output_cost_usd": None,
            "total_cost_usd": None,
        },
        "by_model": [],
        "by_endpoint": [],
        "daily": [],
    }


def test_analytics_usage_groups_by_model_and_endpoint(client):
    _insert_usage_row(
        endpoint="/ai/summarize",
        model="gpt-4.1-mini",
        input_tokens=1000,
        output_tokens=500,
        total_tokens=1500,
        created_at="2026-12-09T10:00:00+00:00",
        input_cost_usd="0.00040000",
        output_cost_usd="0.00080000",
        total_cost_usd="0.00120000",
    )
    _insert_usage_row(
        endpoint="/ai/generate",
        model="custom-alpha",
        input_tokens=200,
        output_tokens=100,
        total_tokens=300,
        created_at="2026-12-09T11:00:00+00:00",
    )
    _insert_usage_row(
        endpoint="/ai/generate",
        model="gpt-4.1-mini",
        input_tokens=500,
        output_tokens=250,
        total_tokens=750,
        created_at="2026-12-09T12:00:00+00:00",
        input_cost_usd="0.00020000",
        output_cost_usd="0.00040000",
        total_cost_usd="0.00060000",
    )

    response = client.get("/analytics/usage")
    assert response.status_code == 200
    data = response.json()

    assert data["overall"] == {
        "total_requests": 3,
        "total_input_tokens": 1700,
        "total_output_tokens": 850,
        "total_tokens": 2550,
        "priced_requests": 2,
        "unpriced_requests": 1,
        "total_input_cost_usd": "0.00060000",
        "total_output_cost_usd": "0.00120000",
        "total_cost_usd": "0.00180000",
    }
    assert [item["model"] for item in data["by_model"]] == [
        "custom-alpha",
        "gpt-4.1-mini",
    ]
    assert data["by_model"][0] == {
        "model": "custom-alpha",
        "total_requests": 1,
        "total_input_tokens": 200,
        "total_output_tokens": 100,
        "total_tokens": 300,
        "priced_requests": 0,
        "unpriced_requests": 1,
        "total_input_cost_usd": None,
        "total_output_cost_usd": None,
        "total_cost_usd": None,
    }
    assert data["by_model"][1] == {
        "model": "gpt-4.1-mini",
        "total_requests": 2,
        "total_input_tokens": 1500,
        "total_output_tokens": 750,
        "total_tokens": 2250,
        "priced_requests": 2,
        "unpriced_requests": 0,
        "total_input_cost_usd": "0.00060000",
        "total_output_cost_usd": "0.00120000",
        "total_cost_usd": "0.00180000",
    }
    assert [item["endpoint"] for item in data["by_endpoint"]] == [
        "/ai/generate",
        "/ai/summarize",
    ]
    assert data["by_endpoint"][0] == {
        "endpoint": "/ai/generate",
        "total_requests": 2,
        "total_input_tokens": 700,
        "total_output_tokens": 350,
        "total_tokens": 1050,
        "priced_requests": 1,
        "unpriced_requests": 1,
        "total_input_cost_usd": "0.00020000",
        "total_output_cost_usd": "0.00040000",
        "total_cost_usd": "0.00060000",
    }
    assert data["by_endpoint"][1] == {
        "endpoint": "/ai/summarize",
        "total_requests": 1,
        "total_input_tokens": 1000,
        "total_output_tokens": 500,
        "total_tokens": 1500,
        "priced_requests": 1,
        "unpriced_requests": 0,
        "total_input_cost_usd": "0.00040000",
        "total_output_cost_usd": "0.00080000",
        "total_cost_usd": "0.00120000",
    }


def test_analytics_usage_groups_by_daily_dates(client):
    _insert_usage_row(
        endpoint="/ai/generate",
        model="gpt-4.1-mini",
        input_tokens=100,
        output_tokens=50,
        total_tokens=150,
        created_at="2026-12-09T15:00:00+00:00",
        input_cost_usd="0.00004000",
        output_cost_usd="0.00008000",
        total_cost_usd="0.00012000",
    )
    _insert_usage_row(
        endpoint="/ai/summarize",
        model="gpt-4.1-mini",
        input_tokens=200,
        output_tokens=100,
        total_tokens=300,
        created_at="2026-12-07T09:00:00+00:00",
        input_cost_usd="0.00008000",
        output_cost_usd="0.00016000",
        total_cost_usd="0.00024000",
    )

    response = client.get("/analytics/usage")
    assert response.status_code == 200
    daily = response.json()["daily"]
    assert [entry["date"] for entry in daily] == ["2026-12-07", "2026-12-09"]
    assert daily[0]["total_tokens"] == 300
    assert daily[0]["total_cost_usd"] == "0.00024000"
    assert daily[1]["total_tokens"] == 150
    assert daily[1]["total_cost_usd"] == "0.00012000"


def test_analytics_usage_normalizes_timezone_offsets_to_utc(client):
    # 2026-12-09 01:00+05:30 -> 2026-12-08 19:30 UTC
    _insert_usage_row(
        endpoint="/ai/generate",
        model="gpt-4.1-mini",
        input_tokens=100,
        output_tokens=50,
        total_tokens=150,
        created_at="2026-12-09T01:00:00+05:30",
        input_cost_usd="0.00004000",
        output_cost_usd="0.00008000",
        total_cost_usd="0.00012000",
    )
    # Naive timestamp treated as UTC -> 2026-12-09
    _insert_usage_row(
        endpoint="/ai/generate",
        model="gpt-4.1-mini",
        input_tokens=200,
        output_tokens=100,
        total_tokens=300,
        created_at="2026-12-09T12:00:00",
        input_cost_usd="0.00008000",
        output_cost_usd="0.00016000",
        total_cost_usd="0.00024000",
    )
    # 2026-12-09 23:30-02:00 -> 2026-12-10 01:30 UTC
    _insert_usage_row(
        endpoint="/ai/generate",
        model="gpt-4.1-mini",
        input_tokens=300,
        output_tokens=150,
        total_tokens=450,
        created_at="2026-12-09T23:30:00-02:00",
        input_cost_usd="0.00012000",
        output_cost_usd="0.00024000",
        total_cost_usd="0.00036000",
    )

    response = client.get("/analytics/usage")
    assert response.status_code == 200
    daily = response.json()["daily"]
    assert [entry["date"] for entry in daily] == [
        "2026-12-08",
        "2026-12-09",
        "2026-12-10",
    ]


def test_analytics_usage_aggregates_decimal_costs_precisely(client):
    _insert_usage_row(
        endpoint="/ai/generate",
        model="gpt-4.1-mini",
        input_tokens=1,
        output_tokens=1,
        total_tokens=2,
        created_at="2026-12-09T10:00:00+00:00",
        input_cost_usd="0.00000010",
        output_cost_usd="0.00000020",
        total_cost_usd="0.00000030",
    )
    _insert_usage_row(
        endpoint="/ai/generate",
        model="gpt-4.1-mini",
        input_tokens=2,
        output_tokens=2,
        total_tokens=4,
        created_at="2026-12-09T11:00:00+00:00",
        input_cost_usd="0.00000020",
        output_cost_usd="0.00000040",
        total_cost_usd="0.00000060",
    )

    response = client.get("/analytics/usage")
    assert response.status_code == 200
    overall = response.json()["overall"]
    assert overall["total_input_cost_usd"] == "0.00000030"
    assert overall["total_output_cost_usd"] == "0.00000060"
    assert overall["total_cost_usd"] == "0.00000090"


def test_analytics_usage_unpriced_only_group_returns_none_costs(client):
    _insert_usage_row(
        endpoint="/ai/rewrite",
        model="unpriced-model",
        input_tokens=150,
        output_tokens=50,
        total_tokens=200,
        created_at="2026-12-09T10:00:00+00:00",
    )
    _insert_usage_row(
        endpoint="/ai/rewrite",
        model="unpriced-model",
        input_tokens=50,
        output_tokens=25,
        total_tokens=75,
        created_at="2026-12-09T11:00:00+00:00",
    )

    response = client.get("/analytics/usage")
    assert response.status_code == 200
    data = response.json()
    for section in (data["overall"], data["by_model"][0], data["by_endpoint"][0], data["daily"][0]):
        assert section["total_requests"] == 2
        assert section["total_tokens"] == 275
        assert section["priced_requests"] == 0
        assert section["unpriced_requests"] == 2
        assert section["total_input_cost_usd"] is None
        assert section["total_output_cost_usd"] is None
        assert section["total_cost_usd"] is None


def test_analytics_usage_preserves_historical_null_costs(client):
    with closing(sqlite3.connect(settings.USAGE_DB_PATH)) as connection:
        with connection:
            connection.execute(
                """
                CREATE TABLE usage_records (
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
            connection.execute(
                """
                INSERT INTO usage_records (
                    endpoint, model, input_tokens, output_tokens, total_tokens, created_at
                )
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    "/ai/generate",
                    "gpt-4.1-mini",
                    400,
                    100,
                    500,
                    "2026-12-01T00:00:00+00:00",
                ),
            )

    response = client.get("/analytics/usage")
    assert response.status_code == 200
    data = response.json()
    assert data["overall"]["priced_requests"] == 0
    assert data["overall"]["unpriced_requests"] == 1
    assert data["overall"]["total_cost_usd"] is None
    assert data["by_model"] == [
        {
            "model": "gpt-4.1-mini",
            "total_requests": 1,
            "total_input_tokens": 400,
            "total_output_tokens": 100,
            "total_tokens": 500,
            "priced_requests": 0,
            "unpriced_requests": 1,
            "total_input_cost_usd": None,
            "total_output_cost_usd": None,
            "total_cost_usd": None,
        }
    ]
    assert data["daily"][0]["date"] == "2026-12-01"
    assert data["daily"][0]["total_cost_usd"] is None


def test_analytics_usage_rejects_missing_api_key(unauthenticated_client):
    response = unauthenticated_client.get("/analytics/usage")
    assert response.status_code == 401
    assert response.json()["detail"] == "Invalid or missing API key."


def test_analytics_usage_rejects_invalid_api_key(unauthenticated_client):
    response = unauthenticated_client.get(
        "/analytics/usage",
        headers={"X-API-Key": "invalid-api-key"},
    )
    assert response.status_code == 401
    assert response.json()["detail"] == "Invalid or missing API key."


@patch("app.routes.ai.generate_ai_response")
def test_analytics_usage_does_not_consume_ai_rate_limit(mock_ai, client):
    mock_ai.return_value = AIServiceResult(
        content="Response",
        model="gpt-4.1-mini",
        input_tokens=10,
        output_tokens=5,
        total_tokens=15,
    )
    for _ in range(settings.RATE_LIMIT_REQUESTS):
        assert (
            client.post(
                "/ai/generate",
                json={"prompt": "Write a short introduction about Python."},
            ).status_code
            == 200
        )

    analytics_response = client.get("/analytics/usage")
    assert analytics_response.status_code == 200
    assert (
        analytics_response.json()["overall"]["total_requests"]
        == settings.RATE_LIMIT_REQUESTS
    )

    blocked_response = client.post(
        "/ai/generate",
        json={"prompt": "Write a short introduction about Python."},
    )
    assert blocked_response.status_code == 429
