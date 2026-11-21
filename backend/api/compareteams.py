from flask import Blueprint, jsonify

from services.firestore_services import db


compare_team = Blueprint(
    "teamcomparision",
    __name__
)


@compare_team.route(
    "/api/compare/teams/<id1>/<id2>"
)
def compareteam(id1, id2):

    team1_doc = db.collection(
        "teams"
    ).document(id1).get()

    team2_doc = db.collection(
        "teams"
    ).document(id2).get()

    missing = []

    if not team1_doc.exists:
        missing.append(id1)

    if not team2_doc.exists:
        missing.append(id2)

    if missing:

        return jsonify({
            "error": "One or more teams were not found",
            "missing_ids": missing
        }), 404

    team1 = team1_doc.to_dict() or {}
    team2 = team2_doc.to_dict() or {}

    team1["id"] = team1_doc.id
    team2["id"] = team2_doc.id

    return jsonify({

        "team1": team1,

        "team2": team2

    })