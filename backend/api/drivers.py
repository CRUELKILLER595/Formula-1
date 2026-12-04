from flask import Blueprint, jsonify

from services.firestore_services import db
from services.profile_payload import without_gallery_fields

drivers_bp = Blueprint("drivers", __name__)


@drivers_bp.route("/api/drivers")
def drivers():
    records = []
    for doc in db.collection("drivers").stream():
        driver = without_gallery_fields(doc.to_dict() or {})
        driver["id"] = doc.id
        records.append(driver)
    return jsonify(records)
