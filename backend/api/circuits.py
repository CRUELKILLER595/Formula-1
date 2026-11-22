from flask import Blueprint, jsonify

from services.firestore_services import db

circuits_route = Blueprint("circuits", __name__)


@circuits_route.route("/api/circuits")
def circuits():
    circuits_data = []
    for doc in db.collection("circuits").stream():
        circuit = doc.to_dict() or {}
        # Alias documents remain in Firestore for backward compatibility but
        # only the canonical record appears in the circuit directory.
        if circuit.get("aliasOf"):
            continue
        circuit["id"] = doc.id
        circuits_data.append(circuit)
    return jsonify(circuits_data)
