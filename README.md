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

## Purpose

Built as a backend portfolio project to demonstrate Python, FastAPI, REST API development, OpenAI integration, Pydantic validation, service-layer architecture, and automated testing.
