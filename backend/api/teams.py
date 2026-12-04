from flask import Blueprint, jsonify

from services.firestore_services import db
from services.profile_payload import without_gallery_fields

teams_route = Blueprint("teams", __name__)


@teams_route.route("/api/teams")
def teams():
    records = []
    for doc in db.collection("teams").stream():
        team = without_gallery_fields(doc.to_dict() or {})
        team["id"] = doc.id
        records.append(team)
    return jsonify(records)
