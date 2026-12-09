# AI Content Assistant API

An AI-powered content processing REST API built with **Python, FastAPI, and OpenAI**.

This project provides endpoints for generating content, summarizing text, improving writing, changing tone, and extracting structured information.

## Features

- AI content generation
- Text summarization
- Grammar and clarity improvement
- Writing tone transformation
- Information extraction
- Request validation using Pydantic
- OpenAI API integration
- Configurable request timeout and retries
- Automated tests with mocked AI responses
- Interactive API documentation with Swagger UI

## Authentication

All `/ai` endpoints require an API access key.

The API key must be provided using the `X-API-Key` HTTP header.

### Configure API Access Key

Add the following setting to your local `.env` file:

```env
API_ACCESS_KEY=your-secure-api-key
```

Generate a secure key using:

```powershell
python -c "import secrets; print(secrets.token_urlsafe(32))"
```

Never commit your `.env` file or share your API access key publicly.

### Example Request

```http
POST /ai/generate
X-API-Key: your-secure-api-key
Content-Type: application/json
```

```json
{
  "prompt": "Write a short introduction about Python."
}
```

### Authentication Responses

| Status Code | Description |
|---|---|
| 200 | Authentication successful |
| 401 | Missing or invalid API key |

The `/health` endpoint remains publicly accessible and does not require authentication.

## Rate Limiting

The AI endpoints are protected by an IP-based rate limiter to help prevent
excessive requests.

Default configuration:

- Maximum requests: 10
- Time window: 60 seconds
- Exceeded limit: HTTP 429 Too Many Requests
- Retry information: `Retry-After` response header

Configure the limits using environment variables in your `.env` file:

```env
RATE_LIMIT_REQUESTS=10
RATE_LIMIT_WINDOW_SECONDS=60
```

The rate limiter applies to all `/ai` endpoints. The `/health` endpoint
is public and is not rate-limited.

**Implementation note:** This project currently uses an in-memory,
per-process rate limiter. Limits are not shared between multiple
application workers or server instances. For a production deployment
with multiple workers or instances, use shared storage such as Redis.

The limit is based on client IP address, not individual API keys or
users. Clients sharing an IP address also share the same limit.

## Usage Tracking

Successful AI requests are recorded in a local SQLite database to track API
usage and token consumption.

- Stored fields: `endpoint`, `model`, `input_tokens`, `output_tokens`,
  `total_tokens`, and UTC timestamp (`created_at`).
- User prompts and generated content are **not** stored.
- Failed AI requests (such as upstream errors or validation errors) are **not**
  recorded.

### Usage Database Configuration

Configure the SQLite database file path with `USAGE_DB_PATH` in your `.env`
file:

```env
USAGE_DB_PATH=usage.db
```

- Default value: `usage.db`
- The SQLite database file and `usage_records` table are created automatically.
- Local database files (`*.db`, `*.sqlite3`) are excluded from Git via
  `.gitignore`.

### Usage Summary Endpoint

- **Method:** `GET`
- **Path:** `/usage`
- **Authentication:** Requires `X-API-Key` header
- **Rate Limiting:** Does not consume the AI request rate limit

Example request:

```http
GET /usage
X-API-Key: your-secure-api-key
```

Example response:

```json
{
  "total_requests": 25,
  "total_input_tokens": 4500,
  "total_output_tokens": 2100,
  "total_tokens": 6600
}
```

## Tech Stack

- Python 3.11
- FastAPI
- OpenAI Python SDK
- Pydantic
- Pydantic Settings
- Uvicorn
- Pytest
- HTTPX
- Git and GitHub

## Project Structure

```text
AIContentAssistantAPI/
├── app/
│   ├── core/
│   │   └── config.py
│   ├── routes/
│   │   └── ai.py
│   ├── schemas/
│   │   └── ai.py
│   ├── services/
│   │   └── ai_service.py
│   └── main.py
├── tests/
│   ├── conftest.py
│   └── test_ai.py
├── .env.example
├── .gitignore
├── requirements.txt
└── README.md
```

## Installation

Clone the repository:

```bash
git clone YOUR_GITHUB_REPOSITORY_URL
cd AIContentAssistantAPI
```

Create and activate a virtual environment:

```bash
python -m venv .venv
```

Windows PowerShell:

```powershell
.\.venv\Scripts\Activate.ps1
```

Install dependencies:

```bash
pip install -r requirements.txt
```

## Environment Configuration

Create a `.env` file in the project root using `.env.example` as a template.

```env
APP_NAME=AI Content Assistant API
APP_VERSION=1.0.0
OPENAI_API_KEY=your-openai-api-key
OPENAI_MODEL=gpt-4.1-mini
USAGE_DB_PATH=usage.db
```

Replace the placeholder with your own API key.

**Never commit your `.env` file or expose your API key.**

## Run the Application

```bash
uvicorn app.main:app --reload
```

Application URL:

`http://127.0.0.1:8000`

Swagger documentation:

`http://127.0.0.1:8000/docs`

Health check:

`http://127.0.0.1:8000/health`

## API Endpoints

| Method | Endpoint | Description |
| ------ | ----------------- | ------------------- |
| GET | `/health` | Health check |
| POST | `/ai/generate` | Generate content |
| POST | `/ai/summarize` | Summarize text |
| POST | `/ai/rewrite` | Improve writing |
| POST | `/ai/change-tone` | Change writing tone |
| POST | `/ai/extract` | Extract information |
| GET | `/usage` | Aggregated AI usage and token consumption summary |

## Example Request

Generate content:

```json
{
  "prompt": "Write an article about Python programming",
  "max_tokens": 500
}
```

Example response:

```json
{
  "result": "Python is a versatile programming language..."
}
```

## Run Tests

```bash
python -m pytest -v
```

The automated tests use mocked OpenAI responses, so they do not require live API calls or consume API credits.

## Current Test Coverage

- Health check
- All five AI endpoints
- Simulated AI service failures
- Input validation
- Required field validation

Latest verified result: **11 tests passed**.

## Current Limitations

- Authentication is not implemented.
- Rate limiting is not implemented.
- Live OpenAI API behavior requires a valid API key.
- API usage and costs depend on the configured OpenAI model and requests.
- Usage tracking currently uses local SQLite storage, which is suitable for a single-instance application; production multi-instance deployments would need shared storage.

## Purpose

Built as a backend portfolio project to demonstrate Python, FastAPI, REST API development, OpenAI integration, Pydantic validation, service-layer architecture, and automated testing.
