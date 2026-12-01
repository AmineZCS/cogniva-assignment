"""List-price equivalent (USD per 1M tokens). The free tier bills $0; we report list price."""

AS_OF = "2026-12-01"

# model -> (input price, output price) per 1M tokens
PRICING: dict[str, tuple[float, float]] = {
    "gemini-3.1-flash-lite": (0.25, 1.50),
}


def cost_usd(model: str, input_tokens: int, output_tokens: int) -> float:
    """output_tokens must include thinking tokens (billed as output)."""
    in_price, out_price = PRICING.get(model, (0.0, 0.0))
    return input_tokens * in_price / 1e6 + output_tokens * out_price / 1e6
