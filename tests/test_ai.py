from unittest.mock import patch
from openai import OpenAIError
from app.core.config import settings
from app.services.ai_service import AIServiceResult


def _mock_result(content: str) -> AIServiceResult:
    return AIServiceResult(
        content=content,
        model="gpt-4.1-mini",
        input_tokens=10,
        output_tokens=5,
        total_tokens=15,
    )


def test_health_check(client):
    response = client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "healthy"
    assert data["app_name"] == "AI Content Assistant API"
    assert data["version"] == "1.0.0"


@patch("app.routes.ai.generate_ai_response")
def test_generate_content(mock_ai, client):
    mock_ai.return_value = _mock_result("Generated article content")
    response = client.post(
        "/ai/generate",
        json={"prompt": "Write an article about Python"},
    )
    assert response.status_code == 200
    assert response.json()["result"] == "Generated article content"


@patch("app.routes.ai.generate_ai_response")
def test_summarize_text(mock_ai, client):
    mock_ai.return_value = _mock_result("Short summary")
    response = client.post(
        "/ai/summarize",
        json={"text": "This is a sufficiently long text to summarize."},
    )
    assert response.status_code == 200
    assert response.json()["result"] == "Short summary"


@patch("app.routes.ai.generate_ai_response")
def test_rewrite_text(mock_ai, client):
    mock_ai.return_value = _mock_result("Improved text")
    response = client.post(
        "/ai/rewrite",
        json={"text": "this sentence needs better grammar and clarity."},
    )
    assert response.status_code == 200
    assert response.json()["result"] == "Improved text"


@patch("app.routes.ai.generate_ai_response")
def test_change_tone(mock_ai, client):
    mock_ai.return_value = _mock_result("Dear Sir, I hope you are doing well.")
    response = client.post(
        "/ai/change-tone",
        json={
            "text": "Hey, how are you?",
            "tone": "professional",
        },
    )
    assert response.status_code == 200
    assert response.json()["result"] == (
        "Dear Sir, I hope you are doing well."
    )


@patch("app.routes.ai.generate_ai_response")
def test_extract_information(mock_ai, client):
    mock_ai.return_value = _mock_result("Name: John, Age: 30")
    response = client.post(
        "/ai/extract",
        json={
            "text": "John is 30 years old.",
            "fields": ["name", "age"],
        },
    )
    assert response.status_code == 200
    assert response.json()["result"] == "Name: John, Age: 30"


@patch("app.routes.ai.generate_ai_response")
def test_ai_service_failure(mock_ai, client):
    mock_ai.side_effect = OpenAIError("Simulated API failure")
    response = client.post(
        "/ai/generate",
        json={"prompt": "Write about Python"},
    )
    assert response.status_code == 502
    assert response.json()["detail"] == (
        "AI service failed to generate a response."
    )


@patch("app.routes.ai.generate_ai_response")
def test_generate_rejects_short_prompt(mock_ai, client):
    response = client.post(
        "/ai/generate",
        json={"prompt": "Hi"},
    )
    assert response.status_code == 422
    mock_ai.assert_not_called()


@patch("app.routes.ai.generate_ai_response")
def test_summarize_rejects_short_text(mock_ai, client):
    response = client.post(
        "/ai/summarize",
        json={"text": "Too short"},
    )
    assert response.status_code == 422
    mock_ai.assert_not_called()


@patch("app.routes.ai.generate_ai_response")
def test_change_tone_requires_tone(mock_ai, client):
    response = client.post(
        "/ai/change-tone",
        json={"text": "This is a sufficiently long text."},
    )
    assert response.status_code == 422
    mock_ai.assert_not_called()


@patch("app.routes.ai.generate_ai_response")
def test_extract_requires_fields(mock_ai, client):
    response = client.post(
        "/ai/extract",
        json={"text": "John is 30 years old."},
    )
    assert response.status_code == 422
    mock_ai.assert_not_called()


def test_ai_endpoint_rejects_missing_api_key(unauthenticated_client):
    response = unauthenticated_client.post(
        "/ai/generate",
        json={
            "prompt": "Write a short introduction about Python.",
        },
    )
    assert response.status_code == 401
    assert response.json()["detail"] == "Invalid or missing API key."


def test_ai_endpoint_rejects_invalid_api_key(unauthenticated_client):
    response = unauthenticated_client.post(
        "/ai/generate",
        headers={"X-API-Key": "invalid-api-key"},
        json={
            "prompt": "Write a short introduction about Python.",
        },
    )
    assert response.status_code == 401
    assert response.json()["detail"] == "Invalid or missing API key."


def test_ai_endpoint_accepts_valid_api_key(client):
    from unittest.mock import patch

    with patch(
        "app.routes.ai.generate_ai_response",
        return_value=_mock_result("Python is a programming language."),
    ):
        response = client.post(
            "/ai/generate",
            json={
                "prompt": "Write a short introduction about Python.",
            },
        )
    assert response.status_code == 200
    assert response.json()["result"] == "Python is a programming language."


def test_health_endpoint_does_not_require_api_key(unauthenticated_client):
    response = unauthenticated_client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "healthy"


def test_ai_endpoint_allows_requests_within_rate_limit(client):
    with patch(
        "app.routes.ai.generate_ai_response",
        return_value=_mock_result("Python is a programming language."),
    ):
        for _ in range(settings.RATE_LIMIT_REQUESTS):
            response = client.post(
                "/ai/generate",
                json={
                    "prompt": "Write a short introduction about Python.",
                },
            )
            assert response.status_code == 200


def test_ai_endpoint_blocks_requests_over_rate_limit(client):
    with patch(
        "app.routes.ai.generate_ai_response",
        return_value=_mock_result("Python is a programming language."),
    ):
        for _ in range(settings.RATE_LIMIT_REQUESTS):
            response = client.post(
                "/ai/generate",
                json={
                    "prompt": "Write a short introduction about Python.",
                },
            )
            assert response.status_code == 200

        response = client.post(
            "/ai/generate",
            json={
                "prompt": "Write a short introduction about Python.",
            },
        )
    assert response.status_code == 429
    assert response.json()["detail"] == (
        "Rate limit exceeded. Try again later."
    )
    assert "Retry-After" in response.headers


def test_health_endpoint_works_after_rate_limit_is_exceeded(client):
    with patch(
        "app.routes.ai.generate_ai_response",
        return_value=_mock_result("Python is a programming language."),
    ):
        for _ in range(settings.RATE_LIMIT_REQUESTS + 1):
            client.post(
                "/ai/generate",
                json={
                    "prompt": "Write a short introduction about Python.",
                },
            )
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "healthy"
