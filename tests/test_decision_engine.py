"""Unit tests for air quality resolution and household decision engine."""

import unittest

from src.air_quality import aqi_to_pm25, classify_aqi_severity, pm25_to_aqi
from src.decision_engine import (
    calculate_community_impact,
    generate_tailored_plan,
)
from src.models import HouseholdProfile


class TestAirQualityAndDecisionEngine(unittest.TestCase):
    def test_aqi_pm25_round_trip_and_severity(self):
        self.assertEqual(classify_aqi_severity(35), "Good")
        self.assertEqual(classify_aqi_severity(85), "Moderate")
        self.assertEqual(classify_aqi_severity(165), "Poor")
        self.assertEqual(classify_aqi_severity(250), "Very Poor")
        self.assertEqual(classify_aqi_severity(360), "Severe")

        pm25 = aqi_to_pm25(150)
        self.assertGreater(pm25, 50.0)
        self.assertLessEqual(pm25, 60.0)
        self.assertEqual(pm25_to_aqi(pm25), 150)

    def test_severe_smog_with_biomass_and_sensitive_groups(self):
        profile = HouseholdProfile.from_dict(
            {
                "location": "Delhi NCR, India",
                "aqi": 350,
                "household_size": 5,
                "sensitive_groups": ["children", "respiratory", "elderly"],
                "budget_tier": "budget_diy",
                "commute_mode": "diesel_car",
                "cooking_fuel": "biomass_wood",
                "heating_source": "biomass_coal",
            }
        )
        plan = generate_tailored_plan(profile)
        self.assertGreaterEqual(plan.impact_summary.household_risk_score, 80)
        self.assertEqual(plan.impact_summary.risk_label, "Critical Exposure Risk")
        self.assertGreater(
            plan.impact_summary.baseline_daily_pm25_inhaled_ug,
            plan.impact_summary.projected_daily_pm25_inhaled_ug,
        )
        rec_ids = {r.id for r in plan.recommendations}
        self.assertIn("iaq_corsi_rosenthal", rec_ids)
        self.assertIn("alt_clean_cooking_urgent", rec_ids)
        self.assertIn("alt_clean_heating", rec_ids)
        self.assertIn("alt_commute_swap", rec_ids)

    def test_zero_cost_budget_selects_wet_towel_seal(self):
        profile = HouseholdProfile.from_dict(
            {
                "location": "London, UK",
                "aqi": 80,
                "budget_tier": "zero_cost",
                "commute_mode": "wfh",
                "cooking_fuel": "induction_electric",
                "heating_source": "heat_pump",
            }
        )
        plan = generate_tailored_plan(profile)
        rec_ids = {r.id for r in plan.recommendations}
        self.assertIn("iaq_wet_towel_seal", rec_ids)
        self.assertNotIn("iaq_corsi_rosenthal", rec_ids)
        self.assertEqual(len(plan.daily_schedule), 5)

    def test_input_sanitization_and_clamping(self):
        profile = HouseholdProfile.from_dict(
            {
                "location": "My\nCity\x00Test",
                "aqi": 5000,
                "household_size": -3,
                "sensitive_groups": ["children", "invalid_group"],
                "budget_tier": "not_a_tier",
            }
        )
        self.assertEqual(profile.location, "MyCityTest")
        self.assertEqual(profile.aqi, 999)
        self.assertEqual(profile.household_size, 1)
        self.assertEqual(profile.sensitive_groups, ["children"])
        self.assertEqual(profile.budget_tier, "budget_diy")

    def test_community_impact_scaling(self):
        scaled = calculate_community_impact(
            num_households=100,
            weekly_co2_per_household_kg=20.0,
            weekly_pm25_per_household_g=50.0,
        )
        self.assertEqual(scaled["households"], 100)
        self.assertEqual(scaled["seasonal_co2_saved_tonnes"], 25.6)
        self.assertEqual(scaled["seasonal_pm25_avoided_kg"], 64.0)
        self.assertGreater(scaled["equivalent_car_free_days"], 5000)


if __name__ == "__main__":
    unittest.main()
