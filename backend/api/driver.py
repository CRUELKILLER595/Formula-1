from flask import Blueprint, jsonify

from services.firestore_services import db
from services.profile_payload import without_gallery_fields

driver_bp = Blueprint("driver", __name__)


@driver_bp.route("/api/drivers/<driver_id>")
def driver(driver_id):
    doc = db.collection("drivers").document(driver_id).get()
    if not doc.exists:
        return jsonify({"error": "Driver not found", "driver_id": driver_id}), 404

    driver_data = without_gallery_fields(doc.to_dict() or {})
    driver_data["id"] = doc.id
    return jsonify(driver_data)
