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
from app.services.pricing_service import calculate_cost
from app.services.usage_service import record_usage

router = APIRouter(
    prefix="/ai",
    tags=["AI"],
    dependencies=[
        Depends(verify_api_key),
        Depends(rate_limit),
    ],
)


def run_ai_request(
    endpoint: str,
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
    except (OpenAIError, ValueError):
        raise HTTPException(
            status_code=502,
            detail="AI service failed to generate a response.",
        )

    cost = calculate_cost(
        model=result.model,
        input_tokens=result.input_tokens,
        output_tokens=result.output_tokens,
    )
    record_usage(
        endpoint=endpoint,
        model=result.model,
        input_tokens=result.input_tokens,
        output_tokens=result.output_tokens,
        total_tokens=result.total_tokens,
        input_cost_usd=cost.input_cost_usd if cost else None,
        output_cost_usd=cost.output_cost_usd if cost else None,
        total_cost_usd=cost.total_cost_usd if cost else None,
    )
    return AIResponse(result=result.content)


@router.post("/generate", response_model=AIResponse)
def generate_content(request: GenerateRequest):
    return run_ai_request(
        endpoint="/ai/generate",
        system_prompt="You are a helpful content generation assistant.",
        user_prompt=request.prompt,
        max_tokens=request.max_tokens,
    )


@router.post("/summarize", response_model=AIResponse)
def summarize_text(request: TextRequest):
    return run_ai_request(
        endpoint="/ai/summarize",
        system_prompt="Summarize the provided text clearly and accurately.",
        user_prompt=request.text,
    )


@router.post("/rewrite", response_model=AIResponse)
def rewrite_text(request: TextRequest):
    return run_ai_request(
        endpoint="/ai/rewrite",
        system_prompt=(
            "Rewrite the provided text with improved grammar, "
            "clarity, and readability while preserving its meaning."
        ),
        user_prompt=request.text,
    )


@router.post("/change-tone", response_model=AIResponse)
def change_tone(request: ChangeToneRequest):
    return run_ai_request(
        endpoint="/ai/change-tone",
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
        endpoint="/ai/extract",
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
