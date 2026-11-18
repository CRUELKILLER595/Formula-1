from flask import Blueprint
from flask import jsonify
from firebase_admin import firestore
from flask_cors import CORS
from services.firestore_services import db
from updates.update_standings import update_constructor_standings,update_driver_standings
driver_standings=Blueprint("driverstandings",__name__)
constructor_standings=Blueprint("constructorstandings",__name__)
@driver_standings.route("/api/standings/drivers/<int:year>")
def GetDriverStandings(year):

    standings = []

    docs = (
        db.collection("driver_standings")
        .where("year", "==", year)
        .order_by("position")
        .stream()
    )

    for doc in docs:
        standing = doc.to_dict()
        standing["id"] = doc.id
        standings.append(standing)

    return jsonify(standings)
    ...
@constructor_standings.route("/api/standings/constructors/<int:year>")
def GetTeamStandings(year):

    standings = []

    docs = (
        db.collection("constructor_standings")
        .where("year", "==", year)
        .order_by("points",direction=firestore.Query.DESCENDING)
        .stream()
    )
    position=1
    for doc in docs:
        standing = doc.to_dict()
        standing["position"]=position
        position+=1
        standing["id"] = doc.id
        standings.append(standing)
        print("Constructor updated")
    return jsonify(standings)

    ...      