from flask import Blueprint, jsonify

from services.firestore_services import db

circuit_route = Blueprint("circuit", __name__)


@circuit_route.route("/api/circuits/<circuit_id>")
def circuit(circuit_id):
    collection = db.collection("circuits")
    doc = collection.document(circuit_id).get()

    if not doc.exists:
        return jsonify({"error": "Circuit not found", "circuit_id": circuit_id}), 404

    circuit_data = doc.to_dict() or {}
    canonical_id = circuit_data.get("aliasOf")
    if canonical_id:
        canonical_doc = collection.document(str(canonical_id)).get()
        if not canonical_doc.exists:
            return jsonify({"error": "Canonical circuit not found", "circuit_id": circuit_id}), 404
        circuit_data = canonical_doc.to_dict() or {}
        circuit_data["id"] = canonical_doc.id
        circuit_data["resolvedFromAlias"] = circuit_id
        return jsonify(circuit_data)

    circuit_data["id"] = doc.id
    return jsonify(circuit_data)
