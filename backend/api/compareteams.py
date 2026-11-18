from services.firestore_services import db
from flask import jsonify,Blueprint
compare_team=Blueprint("teamcomparision",__name__)
@compare_team.route(
"/api/compare/teams/<id1>/<id2>"
)
def compareteam(id1, id2):


 team1 = db.collection(
    "teams"
).document(id1).get().to_dict()

 team2 = db.collection(
    "teams"
).document(id2).get().to_dict()

 return jsonify({

    "team1": team1,

    "team2": team2

})