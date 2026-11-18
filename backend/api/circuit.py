from flask import jsonify,Blueprint
from services.firestore_services import db
circuit_route=Blueprint("circuit",__name__)
@circuit_route.route("/api/circuits/<circuit_id>")
def circuit(circuit_id):


 doc = db.collection(
    "circuits"
).document(circuit_id).get()

 if not doc.exists:

    return "Circuit not found", 404

 circuit = doc.to_dict()

 return jsonify(circuit)
