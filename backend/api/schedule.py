from flask import Blueprint
from flask import jsonify
from flask_cors import CORS
from services.firestore_services import db
schedule_route=Blueprint("schedule",__name__)
@schedule_route.route("/api/schedule/<int:year>")
def get_schedule(year):

    races = []

    docs = (
        db.collection("schedule")
        .where("year", "==", year)
        .order_by("round")
        .stream()
    )

    for doc in docs:
        race = doc.to_dict()
        race["id"] = doc.id
        races.append(race)

    return jsonify(races) 