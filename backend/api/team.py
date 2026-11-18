from flask import jsonify,Blueprint
from services.firestore_services import db
team_route=Blueprint("Team",__name__)
@team_route.route("/api/teams/<team_id>")
def team(team_id):
 doc = db.collection(
    "teams"
).document(team_id).get()

 if not doc.exists:

    return "Team not found", 404

 team = doc.to_dict()

 return jsonify(team)
