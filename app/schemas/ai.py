from pydantic import BaseModel, Field, field_validator


class GenerateRequest(BaseModel):
    prompt: str = Field(
        ...,
        min_length=3,
        max_length=5000,
        description="Instructions for generating content",
    )
    max_tokens: int = Field(default=500, ge=50, le=2000)


class TextRequest(BaseModel):
    text: str = Field(
        ...,
        min_length=10,
        max_length=10000,
        description="Text to process",
    )


class ChangeToneRequest(TextRequest):
    tone: str = Field(
        ...,
        min_length=3,
        max_length=50,
        description="Desired writing tone",
    )


class ExtractRequest(TextRequest):
    fields: list[str] = Field(
        ...,
        min_length=1,
        max_length=20,
    )

    @field_validator("fields")
    @classmethod
    def validate_fields(cls, fields):
        for field in fields:
            if not field.strip() or len(field) > 100:
                raise ValueError(
                    "Each field must contain 1–100 characters."
                )
        return fields


class AIResponse(BaseModel):
    result: str
