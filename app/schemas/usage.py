from pydantic import BaseModel


class UsageSummaryResponse(BaseModel):
    """Aggregated AI usage and token consumption statistics."""

    total_requests: int
    total_input_tokens: int
    total_output_tokens: int
    total_tokens: int
