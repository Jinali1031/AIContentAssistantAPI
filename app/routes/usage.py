from fastapi import APIRouter, Depends
from app.core.security import verify_api_key
from app.schemas.usage import UsageAnalyticsResponse, UsageSummaryResponse
from app.services.usage_service import get_usage_analytics, get_usage_summary

usage_router = APIRouter(
    tags=["Usage"],
    dependencies=[Depends(verify_api_key)],
)


@usage_router.get("/usage", response_model=UsageSummaryResponse)
def read_usage_summary() -> UsageSummaryResponse:
    """Return aggregated AI token usage and estimated USD cost totals."""
    return UsageSummaryResponse(**get_usage_summary())


@usage_router.get("/analytics/usage", response_model=UsageAnalyticsResponse)
def read_usage_analytics() -> UsageAnalyticsResponse:
    """Return overall, per-model, per-endpoint, and daily AI usage analytics."""
    return UsageAnalyticsResponse(**get_usage_analytics())
