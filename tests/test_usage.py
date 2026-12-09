from unittest.mock import patch
from app.core.config import settings
from app.services.ai_service import AIServiceResult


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
