
import os
from pathlib import Path

from dotenv import load_dotenv
from flask import Flask, jsonify
from flask_cors import CORS

# Load backend environment first.
BACKEND_DIR = Path(__file__).resolve().parent
load_dotenv(BACKEND_DIR / ".env")

# Current-driver APIs.
from api.drivers import drivers_bp
from api.driver import driver_bp

# Driver media and legacy statistics.
from api.driver_media import driver_media_bp
from api.legacy_driver_stats import legacy_driver_stats_bp

# Other TrackSide APIs.
from api.analytics import analytics_bp
from api.teams import teams_route
from api.team import team_route
from api.comparedrivers import compare_driver
from api.compareteams import compare_team
from api.circuits import circuits_route
from api.circuit import circuit_route
from api.schedule import schedule_route
from api.standings import driver_standings, constructor_standings
from api.news import news_route
from api.article import article_route
from api.ai import ai_bp
from api.voice import voice_bp
from api.translate import translate_bp
from services.firestore_services import db


def create_app():
    app = Flask(__name__)

    allowed_origins = os.getenv(
        "CORS_ORIGINS",
        "http://localhost:5173,http://127.0.0.1:5173",
    )

    origins = [
        origin.strip()
        for origin in allowed_origins.split(",")
        if origin.strip()
    ]

    CORS(
        app,
        resources={r"/api/*": {"origins": origins}},
    )

    # Current and Legacy frontend pages use separate React routes,
    # but share the existing backend API and Firestore collections.
    api_blueprints = (
        # Current drivers.
        drivers_bp,
        driver_bp,

        # Current driver galleries and legacy statistics.
        driver_media_bp,
        legacy_driver_stats_bp,

        # Remaining TrackSide APIs.
        teams_route,
        team_route,
        compare_driver,
        compare_team,
        circuits_route,
        circuit_route,
        schedule_route,
        driver_standings,
        constructor_standings,
        news_route,
        article_route,
        ai_bp,
        voice_bp,
        translate_bp,
        analytics_bp,
    )

    for blueprint in api_blueprints:
        app.register_blueprint(blueprint)

    @app.route("/")
    @app.route("/home")
    def index():
        return jsonify({
            "message": "Formula 1 Analytics Backend is running"
        })

    @app.route("/health")
    def health():
        return jsonify({"status": "ok"})

    @app.route("/test")
    def test():
        docs = db.collection("constructor_standings").stream()
        standings = [doc.to_dict() for doc in docs]
        return jsonify(standings)

    return app


app = create_app()


if __name__ == "__main__":
    app.run(
        host=os.getenv("HOST", "127.0.0.1"),
        port=int(os.getenv("PORT", "5000")),
        debug=os.getenv("FLASK_DEBUG", "false").lower() == "true",
    )
