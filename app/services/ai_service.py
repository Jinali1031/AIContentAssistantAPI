from dataclasses import dataclass
from openai import OpenAI
from app.core.config import settings

client = OpenAI(
    api_key=settings.OPENAI_API_KEY,
    timeout=30.0,
    max_retries=1,
)


@dataclass
class AIServiceResult:
    content: str
    model: str
    input_tokens: int
    output_tokens: int
    total_tokens: int


def generate_ai_response(
    system_prompt: str,
    user_prompt: str,
    max_tokens: int = 500,
) -> AIServiceResult:
    response = client.chat.completions.create(
        model=settings.OPENAI_MODEL,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        max_completion_tokens=max_tokens,
    )
    result = response.choices[0].message.content
    if not result:
        raise ValueError("AI service returned an empty response.")
    usage = response.usage
    return AIServiceResult(
        content=result.strip(),
        model=response.model or settings.OPENAI_MODEL,
        input_tokens=usage.prompt_tokens if usage else 0,
        output_tokens=usage.completion_tokens if usage else 0,
        total_tokens=usage.total_tokens if usage else 0,
    )
