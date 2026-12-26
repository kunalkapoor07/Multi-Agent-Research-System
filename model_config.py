"""Deployment settings for the model provider and token prices."""

import os
from decimal import Decimal, InvalidOperation


class ModelConfigurationError(ValueError):
    """The research provider cannot be used with the current settings."""


def research_provider() -> str:
    provider = os.getenv("RESEARCH_PROVIDER", "").strip().lower()
    if not provider:
        provider = "openai" if os.getenv("OPENAI_API_KEY", "").strip() else "anthropic"
    if provider not in {"openai", "anthropic"}:
        raise ModelConfigurationError("Set RESEARCH_PROVIDER to openai or anthropic.")
    key = f"{provider.upper()}_API_KEY"
    if not os.getenv(key, "").strip():
        raise ModelConfigurationError(f"Set {key} to use the configured research provider.")
    return provider


def estimated_cost(input_tokens: int, output_tokens: int) -> Decimal | None:
    """Estimate model-only USD using optional deployment-specific prices."""
    try:
        rates = [
            Decimal(os.getenv(f"RESEARCH_{kind}_USD_PER_MILLION", ""))
            for kind in ("INPUT", "OUTPUT")
        ]
        if not all(rate.is_finite() and rate >= 0 for rate in rates):
            return None
        return (input_tokens * rates[0] + output_tokens * rates[1]) / 1_000_000
    except InvalidOperation:
        return None
