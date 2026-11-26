"""Unit tests for GenAI prompt grounding and local contextual synthesizer."""

import json
import os
import unittest
from unittest.mock import patch

from src.decision_engine import generate_tailored_plan
from src.genai_client import ask_assistant, build_grounded_context
from src.models import HouseholdProfile


class TestGenAIClient(unittest.TestCase):
    def setUp(self):
        self.profile = HouseholdProfile.from_dict(
            {
                "location": "Lahore, Pakistan",
                "aqi": 310,
                "sensitive_groups": ["children", "elderly"],
                "budget_tier": "budget_diy",
                "commute_mode": "petrol_car",
                "cooking_fuel": "lpg_gas",
            }
        )
        self.plan = generate_tailored_plan(self.profile)

    def test_grounded_context_contains_verified_metrics(self):
        ctx = json.loads(build_grounded_context(self.plan))
        self.assertEqual(ctx["location"], "Lahore, Pakistan")
        self.assertEqual(ctx["aqi"], 310)
        self.assertIn("exposure_reduction_pct", ctx)
        self.assertGreater(len(ctx["top_actions"]), 0)

    def test_local_fallback_answers_purifier_and_ventilation_questions(self):
        with patch.dict(os.environ, {"GEMINI_API_KEY": "", "OPENAI_API_KEY": ""}, clear=False):
            res_purifier = ask_assistant("How do I build a DIY purifier?", self.plan)
            self.assertEqual(res_purifier["engine"], "local_contextual_engine")
            self.assertTrue(res_purifier["grounded"])
            self.assertIn("Corsi-Rosenthal", res_purifier["reply"])
            self.assertIn("Lahore", res_purifier["reply"])

            res_window = ask_assistant("When should we open windows?", self.plan)
            self.assertIn("Best Ventilation Window", res_window["reply"])
            self.assertIn("310", str(self.plan.air_quality.aqi))

    def test_gemini_integration_uses_mocked_live_response(self):
        with patch.dict(os.environ, {"GEMINI_API_KEY": "fake-test-key"}, clear=False):
            with patch("src.genai_client._call_gemini", return_value="Mocked Gemini grounded reply.") as mock_gem:
                res = ask_assistant("What should we do tonight?", self.plan)
                self.assertEqual(res["engine"], "gemini")
                self.assertEqual(res["reply"], "Mocked Gemini grounded reply.")
                mock_gem.assert_called_once()


if __name__ == "__main__":
    unittest.main()
