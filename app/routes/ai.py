from fastapi import APIRouter, Depends, HTTPException
from openai import OpenAIError
from app.core.security import verify_api_key
from app.core.rate_limit import rate_limit
from app.schemas.ai import (
    GenerateRequest,
    TextRequest,
    ChangeToneRequest,
    ExtractRequest,
    AIResponse,
)
from app.services.ai_service import generate_ai_response

router = APIRouter(
    prefix="/ai",
    tags=["AI"],
    dependencies=[
        Depends(verify_api_key),
        Depends(rate_limit),
    ],
)


def run_ai_request(
    system_prompt: str,
    user_prompt: str,
    max_tokens: int = 500,
) -> AIResponse:
    try:
        result = generate_ai_response(
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            max_tokens=max_tokens,
        )
        return AIResponse(result=result)
    except (OpenAIError, ValueError):
        raise HTTPException(
            status_code=502,
            detail="AI service failed to generate a response.",
        )


@router.post("/generate", response_model=AIResponse)
def generate_content(request: GenerateRequest):
    return run_ai_request(
        system_prompt="You are a helpful content generation assistant.",
        user_prompt=request.prompt,
        max_tokens=request.max_tokens,
    )


@router.post("/summarize", response_model=AIResponse)
def summarize_text(request: TextRequest):
    return run_ai_request(
        system_prompt="Summarize the provided text clearly and accurately.",
        user_prompt=request.text,
    )


@router.post("/rewrite", response_model=AIResponse)
def rewrite_text(request: TextRequest):
    return run_ai_request(
        system_prompt=(
            "Rewrite the provided text with improved grammar, "
            "clarity, and readability while preserving its meaning."
        ),
        user_prompt=request.text,
    )


@router.post("/change-tone", response_model=AIResponse)
def change_tone(request: ChangeToneRequest):
    return run_ai_request(
        system_prompt=(
            f"Rewrite the provided text using a {request.tone} tone. "
            "Preserve the original meaning."
        ),
        user_prompt=request.text,
    )


@router.post("/extract", response_model=AIResponse)
def extract_information(request: ExtractRequest):
    requested_fields = ", ".join(request.fields)
    return run_ai_request(
        system_prompt=(
            "Extract the requested information from the supplied text. "
            "Return only information supported by the text. "
            "Clearly indicate when a field is not available."
        ),
        user_prompt=(
            f"Extract these fields: {requested_fields}\n\n"
            f"Text:\n{request.text}"
        ),
    )
