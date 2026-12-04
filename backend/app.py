import os
from pathlib import Path

from dotenv import load_dotenv

BACKEND_DIR = Path(__file__).resolve().parent
load_dotenv(BACKEND_DIR / ".env")

from flask import Flask, jsonify
from flask_cors import CORS

from api.drivers import drivers_bp
from api.driver import driver_bp
from api.analytics import analytics_bp

from api.teams import teams_route
from api.team import team_route

from api.comparedrivers import compare_driver
from api.compareteams import compare_team

from api.circuits import circuits_route
from api.circuit import circuit_route

from api.schedule import schedule_route
from api.standings import (
    driver_standings,
    constructor_standings
)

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
        "http://localhost:5173,http://127.0.0.1:5173"
    )

    origins = [
        origin.strip()
        for origin in allowed_origins.split(",")
        if origin.strip()
    ]

    CORS(
        app,
        resources={
            r"/api/*": {
                "origins": origins
            }
        }
    )

    blueprints = [
        drivers_bp,
        driver_bp,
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
        translate_bp
    ]

    for blueprint in blueprints:
        app.register_blueprint(blueprint)
    app.register_blueprint(analytics_bp)

    @app.route("/")
    @app.route("/home")
    def index():
        return jsonify({
            "message": "Formula 1 Analytics Backend is running"
        })

    @app.route("/health")
    def health():
        return jsonify({
            "status": "ok"
        })

    @app.route("/test")
    def test():

        docs = db.collection(
            "constructor_standings"
        ).stream()

        standings = [
            doc.to_dict()
            for doc in docs
        ]

        return jsonify(standings)

    return app


app = create_app()


if __name__ == "__main__":

    app.run(
        host=os.getenv("HOST", "127.0.0.1"),
        port=int(os.getenv("PORT", "5000")),
        debug=os.getenv("FLASK_DEBUG", "false").lower() == "true"
    )