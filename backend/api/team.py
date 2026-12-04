from flask import Blueprint, jsonify

from services.firestore_services import db
from services.profile_payload import without_gallery_fields

team_route = Blueprint("Team", __name__)


@team_route.route("/api/teams/<team_id>")
def team(team_id):
    doc = db.collection("teams").document(team_id).get()
    if not doc.exists:
        return jsonify({"error": "Team not found", "team_id": team_id}), 404

    team_data = without_gallery_fields(doc.to_dict() or {})
    team_data["id"] = doc.id
    return jsonify(team_data)
