import pytest

from app.pricing import PRICING, cost_usd


def test_cost_known_model():
    m = "gemini-3.1-flash-lite"
    in_p, out_p = PRICING[m]
    assert cost_usd(m, 1_000_000, 1_000_000) == pytest.approx(in_p + out_p)
    assert cost_usd(m, 2000, 500) == pytest.approx(2000 * in_p / 1e6 + 500 * out_p / 1e6)


def test_cost_unknown_model_is_zero():
    assert cost_usd("nope", 10, 10) == 0.0
