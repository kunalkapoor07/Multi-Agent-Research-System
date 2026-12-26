import os
import unittest
from decimal import Decimal
from unittest.mock import patch

from model_config import ModelConfigurationError, estimated_cost, research_provider


class ModelConfigTest(unittest.TestCase):
    def test_selects_explicit_provider_with_both_keys_present(self):
        settings = {"OPENAI_API_KEY": "fake", "ANTHROPIC_API_KEY": "fake", "RESEARCH_PROVIDER": "Anthropic"}
        with patch.dict(os.environ, settings, clear=True):
            self.assertEqual(research_provider(), "anthropic")

    def test_auto_selection_prefers_openai(self):
        with patch.dict(os.environ, {"OPENAI_API_KEY": "fake", "ANTHROPIC_API_KEY": "fake"}, clear=True):
            self.assertEqual(research_provider(), "openai")

    def test_rejects_provider_without_its_key(self):
        with patch.dict(os.environ, {"RESEARCH_PROVIDER": "openai", "ANTHROPIC_API_KEY": "fake"}, clear=True):
            with self.assertRaisesRegex(ModelConfigurationError, "OPENAI_API_KEY"):
                research_provider()

    def test_cost_uses_both_rates(self):
        settings = {"RESEARCH_INPUT_USD_PER_MILLION": "1.25", "RESEARCH_OUTPUT_USD_PER_MILLION": "4"}
        with patch.dict(os.environ, settings, clear=True):
            self.assertEqual(estimated_cost(10_000, 2_000), Decimal("0.0205"))

    def test_cost_unavailable_for_missing_or_invalid_rates(self):
        with patch.dict(os.environ, {}, clear=True):
            self.assertIsNone(estimated_cost(1, 1))
        with patch.dict(os.environ, {"RESEARCH_INPUT_USD_PER_MILLION": "NaN", "RESEARCH_OUTPUT_USD_PER_MILLION": "1"}, clear=True):
            self.assertIsNone(estimated_cost(1, 1))
