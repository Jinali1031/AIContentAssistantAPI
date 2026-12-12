from decimal import Decimal
from app.core.config import Settings, settings
from app.services.pricing_service import (
    CostResult,
    ModelPricing,
    calculate_cost,
    get_model_pricing,
)


def test_default_gpt_4_1_mini_pricing():
    pricing = get_model_pricing("gpt-4.1-mini")
    assert pricing == ModelPricing(
        input_per_million=Decimal("0.40"),
        output_per_million=Decimal("1.60"),
    )


def test_calculate_cost_for_known_model():
    cost = calculate_cost("gpt-4.1-mini", input_tokens=1500, output_tokens=500)
    assert isinstance(cost, CostResult)
    assert cost.input_cost_usd == Decimal("0.00060000")
    assert cost.output_cost_usd == Decimal("0.00080000")
    assert cost.total_cost_usd == Decimal("0.00140000")


def test_calculate_cost_zero_tokens():
    cost = calculate_cost("gpt-4.1-mini", input_tokens=0, output_tokens=0)
    assert cost is not None
    assert cost.input_cost_usd == Decimal("0.00000000")
    assert cost.output_cost_usd == Decimal("0.00000000")
    assert cost.total_cost_usd == Decimal("0.00000000")


def test_unknown_model_returns_none():
    assert get_model_pricing("unknown-model") is None
    assert calculate_cost("unknown-model", input_tokens=100, output_tokens=50) is None


def test_exact_model_matching_does_not_match_dated_snapshot():
    assert get_model_pricing("gpt-4.1-mini-2025-04-14") is None
    assert (
        calculate_cost(
            "gpt-4.1-mini-2025-04-14",
            input_tokens=1000,
            output_tokens=500,
        )
        is None
    )


def test_configurable_pricing_override_via_monkeypatch(monkeypatch):
    monkeypatch.setattr(
        settings,
        "MODEL_PRICING",
        {
            "custom-model": {
                "input_per_million": "2.50",
                "output_per_million": "10.00",
            }
        },
    )
    assert get_model_pricing("gpt-4.1-mini") is None
    cost = calculate_cost("custom-model", input_tokens=2000, output_tokens=1000)
    assert cost == CostResult(
        input_cost_usd=Decimal("0.00500000"),
        output_cost_usd=Decimal("0.01000000"),
        total_cost_usd=Decimal("0.01500000"),
    )


def test_configurable_pricing_override_via_env_json(monkeypatch):
    monkeypatch.setenv(
        "MODEL_PRICING",
        '{"gpt-4.1-mini": {"input_per_million": "0.50", "output_per_million": "2.00"}}',
    )
    custom_settings = Settings(
        OPENAI_API_KEY="test-key",
        API_ACCESS_KEY="test-access-key",
    )
    assert custom_settings.MODEL_PRICING["gpt-4.1-mini"] == {
        "input_per_million": "0.50",
        "output_per_million": "2.00",
    }


def test_small_token_costs_retain_precision(monkeypatch):
    cost = calculate_cost("gpt-4.1-mini", input_tokens=1, output_tokens=1)
    assert cost is not None
    assert cost.input_cost_usd == Decimal("0.00000040")
    assert cost.output_cost_usd == Decimal("0.00000160")
    assert cost.total_cost_usd == Decimal("0.00000200")
    assert cost.input_cost_usd > Decimal("0")

    monkeypatch.setattr(
        settings,
        "MODEL_PRICING",
        {
            "micro-model": {
                "input_per_million": "0.005",
                "output_per_million": "0.005",
            }
        },
    )
    micro_cost = calculate_cost("micro-model", input_tokens=1, output_tokens=1)
    assert micro_cost is not None
    assert micro_cost.input_cost_usd == Decimal("0.000000005")
    assert micro_cost.output_cost_usd == Decimal("0.000000005")
    assert micro_cost.total_cost_usd == Decimal("0.000000010")
    assert micro_cost.total_cost_usd > Decimal("0")
