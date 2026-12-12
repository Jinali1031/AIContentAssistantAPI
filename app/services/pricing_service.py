from dataclasses import dataclass
from decimal import Decimal
from app.core.config import settings

ONE_MILLION = Decimal("1000000")
MIN_COST_SCALE = Decimal("0.00000001")


@dataclass(frozen=True)
class ModelPricing:
    """Per-million-token pricing in USD for an AI model."""

    input_per_million: Decimal
    output_per_million: Decimal


@dataclass(frozen=True)
class CostResult:
    """Calculated USD costs for a single AI request."""

    input_cost_usd: Decimal
    output_cost_usd: Decimal
    total_cost_usd: Decimal


def _format_min_precision(value: Decimal) -> Decimal:
    exponent = value.as_tuple().exponent
    if isinstance(exponent, int) and exponent > -8:
        return value.quantize(MIN_COST_SCALE)
    return value


def get_model_pricing(model: str) -> ModelPricing | None:
    """Return pricing for an exact configured model name, or None if unavailable."""
    raw_pricing = settings.MODEL_PRICING.get(model)
    if not raw_pricing:
        return None
    return ModelPricing(
        input_per_million=Decimal(str(raw_pricing["input_per_million"])),
        output_per_million=Decimal(str(raw_pricing["output_per_million"])),
    )


def calculate_cost(
    model: str,
    input_tokens: int,
    output_tokens: int,
) -> CostResult | None:
    """Calculate USD input, output, and total costs using Decimal arithmetic."""
    if input_tokens < 0 or output_tokens < 0:
        raise ValueError("Token counts must be non-negative.")

    pricing = get_model_pricing(model)
    if pricing is None:
        return None

    input_cost = _format_min_precision(
        (Decimal(input_tokens) * pricing.input_per_million) / ONE_MILLION
    )
    output_cost = _format_min_precision(
        (Decimal(output_tokens) * pricing.output_per_million) / ONE_MILLION
    )
    total_cost = _format_min_precision(input_cost + output_cost)

    return CostResult(
        input_cost_usd=input_cost,
        output_cost_usd=output_cost,
        total_cost_usd=total_cost,
    )
