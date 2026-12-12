from decimal import Decimal
from typing import Annotated
from pydantic import BaseModel, PlainSerializer

CostDecimal = Annotated[
    Decimal,
    PlainSerializer(
        lambda value: format(value, "f"),
        return_type=str,
        when_used="json",
    ),
]


class UsageSummaryResponse(BaseModel):
    """Aggregated AI usage, token consumption, and USD cost statistics."""

    total_requests: int
    total_input_tokens: int
    total_output_tokens: int
    total_tokens: int
    priced_requests: int
    unpriced_requests: int
    total_input_cost_usd: CostDecimal | None = None
    total_output_cost_usd: CostDecimal | None = None
    total_cost_usd: CostDecimal | None = None


class ModelUsageAnalytics(UsageSummaryResponse):
    """Usage, token consumption, and USD cost statistics for a single model."""

    model: str


class EndpointUsageAnalytics(UsageSummaryResponse):
    """Usage, token consumption, and USD cost statistics for a single endpoint."""

    endpoint: str


class DailyUsageAnalytics(UsageSummaryResponse):
    """Usage, token consumption, and USD cost statistics for a single UTC date."""

    date: str


class UsageAnalyticsResponse(BaseModel):
    """Detailed AI usage analytics across overall, model, endpoint, and daily views."""

    overall: UsageSummaryResponse
    by_model: list[ModelUsageAnalytics]
    by_endpoint: list[EndpointUsageAnalytics]
    daily: list[DailyUsageAnalytics]
