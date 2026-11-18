from flask import jsonify,Blueprint
from services.firestore_services import db
teams_route=Blueprint("teams",__name__)
@teams_route.route("/api/teams")
def teams():

 teams = []

 for doc in db.collection("teams").stream():

    team = doc.to_dict()

    team["id"] = doc.id

    teams.append(team)

 return jsonify(teams)
