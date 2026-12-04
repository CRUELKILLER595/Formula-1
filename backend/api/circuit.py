from flask import Blueprint, jsonify

from services.firestore_services import db
from services.profile_payload import without_gallery_fields

circuit_route = Blueprint("circuit", __name__)


@circuit_route.route("/api/circuits/<circuit_id>")
def circuit(circuit_id):
    doc = db.collection("circuits").document(circuit_id).get()
    if not doc.exists:
        return jsonify({"error": "Circuit not found", "circuit_id": circuit_id}), 404

    circuit_data = without_gallery_fields(doc.to_dict() or {})
    circuit_data["id"] = doc.id
    return jsonify(circuit_data)
