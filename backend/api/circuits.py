from flask import jsonify,Blueprint
from services.firestore_services import db
circuits_route=Blueprint("circuits",__name__)
@circuits_route.route('/api/circuits')
def circuits():


 circuits = []

 for doc in db.collection(
    "circuits"
).stream():

    circuit = doc.to_dict()

    circuit["id"] = doc.id

    circuits.append(circuit)

 return jsonify(circuits)
