from flask import Blueprint, jsonify

from services.firestore_services import db


schedule_route = Blueprint("schedule", __name__)


@schedule_route.route("/api/schedule/<int:year>")
def get_schedule(year):

    docs = (
        db.collection("schedule")
        .where("year", "==", year)
        .stream()
    )

    races = []

    for doc in docs:

        race = doc.to_dict() or {}
        race["id"] = doc.id

        races.append(race)

    races.sort(
        key=lambda race: (
            int(race.get("round") or 9999),
            race.get("grand_prix") or ""
        )
    )

    return jsonify(races)