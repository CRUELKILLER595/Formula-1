from flask import Blueprint, jsonify

from services.firestore_services import db
from services.profile_payload import without_gallery_fields

circuits_route = Blueprint("circuits", __name__)


@circuits_route.route("/api/circuits")
def circuits():
    records = []
    for doc in db.collection("circuits").stream():
        circuit = without_gallery_fields(doc.to_dict() or {})
        circuit["id"] = doc.id
        records.append(circuit)
    return jsonify(records)
