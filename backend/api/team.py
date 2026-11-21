from flask import Blueprint, jsonify

from services.firestore_services import db


team_route = Blueprint("Team", __name__)


@team_route.route("/api/teams/<team_id>")
def team(team_id):

    doc = db.collection(
        "teams"
    ).document(team_id).get()

    if not doc.exists:

        return jsonify({
            "error": "Team not found",
            "team_id": team_id
        }), 404

    team_data = doc.to_dict() or {}

    team_data["id"] = doc.id

    return jsonify(team_data)