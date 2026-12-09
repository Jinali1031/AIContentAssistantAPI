from fastapi import APIRouter, Depends
from app.core.security import verify_api_key
from app.schemas.usage import UsageSummaryResponse
from app.services.usage_service import get_usage_summary

usage_router = APIRouter(
    tags=["Usage"],
    dependencies=[Depends(verify_api_key)],
)


@usage_router.get("/usage", response_model=UsageSummaryResponse)
def read_usage_summary() -> UsageSummaryResponse:
    return UsageSummaryResponse(**get_usage_summary())
