"""Flask application and REST API for SmogShield."""

import os
from pathlib import Path
from typing import Any, Dict, Tuple

from flask import Flask, Response, jsonify, render_template, request

from src import __version__
from src.air_quality import list_city_presets
from src.decision_engine import calculate_community_impact, generate_tailored_plan
from src.genai_client import ask_assistant
from src.models import HouseholdProfile, clamp_int


BASE_DIR = Path(__file__).resolve().parent.parent


def _active_engine_label() -> str:
    if os.environ.get("GEMINI_API_KEY", "").strip():
        return "gemini"
    if os.environ.get("OPENAI_API_KEY", "").strip():
        return "openai"
    return "local_contextual_engine"


def create_app() -> Flask:
    """Create and configure the SmogShield Flask application."""
    app = Flask(
        __name__,
        template_folder=str(BASE_DIR / "templates"),
        static_folder=str(BASE_DIR / "static"),
    )
    app.config["MAX_CONTENT_LENGTH"] = 64 * 1024  # 64 KB max request payload
    app.config["JSON_SORT_KEYS"] = False

    @app.after_request
    def apply_security_headers(response: Response) -> Response:
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; "
            "script-src 'self'; "
            "style-src 'self'; "
            "img-src 'self' data:; "
            "connect-src 'self'; "
            "frame-ancestors 'none';"
        )
        return response

    def _parse_json_body() -> Tuple[Dict[str, Any], Any]:
        if not request.is_json:
            return {}, (jsonify({"error": "Content-Type must be application/json."}), 400)
        data = request.get_json(silent=True)
        if not isinstance(data, dict):
            return {}, (jsonify({"error": "Request body must be a JSON object."}), 400)
        return data, None

    @app.get("/")
    def landing() -> str:
        return render_template("landing.html")

    @app.get("/dashboard")
    def dashboard() -> str:
        return render_template("index.html")

    @app.get("/api/health")
    def health() -> Response:
        return jsonify(
            {
                "status": "ok",
                "version": __version__,
                "ai_engine": _active_engine_label(),
            }
        )

    @app.get("/api/cities")
    def cities() -> Response:
        return jsonify({"cities": list_city_presets()})

    @app.post("/api/plan")
    def plan_endpoint() -> Any:
        payload, err = _parse_json_body()
        if err is not None:
            return err

        profile = HouseholdProfile.from_dict(payload)
        plan = generate_tailored_plan(profile)
        return jsonify(plan.to_dict())

    @app.post("/api/chat")
    def chat_endpoint() -> Any:
        payload, err = _parse_json_body()
        if err is not None:
            return err

        question = payload.get("question", "")
        if not isinstance(question, str) or not question.strip():
            return jsonify({"error": "A non-empty 'question' string is required."}), 400

        profile_payload = payload.get("profile", {})
        profile = HouseholdProfile.from_dict(profile_payload)
        plan = generate_tailored_plan(profile)
        assistant_reply = ask_assistant(question=question, plan=plan)

        return jsonify(
            {
                "reply": assistant_reply["reply"],
                "engine": assistant_reply["engine"],
                "grounded": assistant_reply["grounded"],
                "air_quality": plan.air_quality.to_dict(),
                "impact_summary": plan.impact_summary.to_dict(),
            }
        )

    @app.post("/api/community-impact")
    def community_impact_endpoint() -> Any:
        payload, err = _parse_json_body()
        if err is not None:
            return err

        num_households = clamp_int(payload.get("households"), 1, 100000, 50)
        profile = HouseholdProfile.from_dict(payload.get("profile", {}))
        plan = generate_tailored_plan(profile)
        scaled = calculate_community_impact(
            num_households=num_households,
            weekly_co2_per_household_kg=plan.impact_summary.weekly_co2_saved_kg,
            weekly_pm25_per_household_g=plan.impact_summary.weekly_pm25_emissions_avoided_g,
        )
        return jsonify(scaled)

    @app.errorhandler(413)
    def payload_too_large(_err: Any) -> Any:
        return jsonify({"error": "Request payload exceeds 64 KB limit."}), 413

    return app


app = create_app()
