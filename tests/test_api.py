"""Integration tests for SmogShield Flask API endpoints and security headers."""

import unittest

from src.server import create_app


class TestSmogShieldAPI(unittest.TestCase):
    def setUp(self):
        self.app = create_app()
        self.app.config["TESTING"] = True
        self.client = self.app.test_client()

    def test_index_and_security_headers(self):
        for route in ("/", "/dashboard"):
            res = self.client.get(route)
            self.assertEqual(res.status_code, 200)
            self.assertEqual(res.headers.get("X-Content-Type-Options"), "nosniff")
            self.assertEqual(res.headers.get("X-Frame-Options"), "DENY")
            self.assertIn("Content-Security-Policy", res.headers)

    def test_health_and_cities_endpoints(self):
        health = self.client.get("/api/health")
        self.assertEqual(health.status_code, 200)
        self.assertEqual(health.get_json()["status"], "ok")

        cities = self.client.get("/api/cities")
        self.assertEqual(cities.status_code, 200)
        city_names = [c["name"] for c in cities.get_json()["cities"]]
        self.assertIn("Delhi NCR, India", city_names)

    def test_plan_endpoint(self):
        res = self.client.post(
            "/api/plan",
            json={
                "location": "Salt Lake City, USA",
                "aqi": 145,
                "budget_tier": "standard",
                "sensitive_groups": ["elderly"],
            },
        )
        self.assertEqual(res.status_code, 200)
        data = res.get_json()
        self.assertEqual(data["air_quality"]["aqi"], 145)
        self.assertEqual(data["air_quality"]["severity_tier"], "Poor")
        self.assertGreater(len(data["recommendations"]), 2)

    def test_chat_endpoint_validation_and_response(self):
        bad_res = self.client.post("/api/chat", json={"question": "   "})
        self.assertEqual(bad_res.status_code, 400)

        good_res = self.client.post(
            "/api/chat",
            json={
                "question": "What can our school community do together?",
                "profile": {"location": "Delhi NCR, India", "aqi": 330},
            },
        )
        self.assertEqual(good_res.status_code, 200)
        data = good_res.get_json()
        self.assertTrue(data["grounded"])
        self.assertIn("Delhi NCR", data["reply"])

    def test_community_impact_endpoint(self):
        res = self.client.post(
            "/api/community-impact",
            json={"households": 100, "profile": {"location": "Delhi NCR, India"}},
        )
        self.assertEqual(res.status_code, 200)
        data = res.get_json()
        self.assertEqual(data["households"], 100)
        self.assertGreater(data["seasonal_co2_saved_tonnes"], 0)


if __name__ == "__main__":
    unittest.main()
