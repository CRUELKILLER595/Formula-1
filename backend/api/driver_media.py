"""Read-only API for driver image URLs stored in Firestore's driver_media collection."""
import re

from flask import Blueprint, jsonify

from services.firestore_services import db


driver_media_bp = Blueprint("driver_media", __name__)


@driver_media_bp.route("/api/driver-media/<scope>/<driver_slug>", methods=["GET"])
def get_driver_media(scope: str, driver_slug: str):
    scope = str(scope or "").strip().lower()
    driver_slug = str(driver_slug or "").strip().lower()

    if scope not in {"current", "legacy"}:
        return jsonify({"error": "Invalid driver media scope."}), 400
    if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", driver_slug):
        return jsonify({"error": "Invalid driver identifier."}), 400

    document_id = f"{scope}-{driver_slug}"
    snapshot = db.collection("driver_media").document(document_id).get()
    if not snapshot.exists:
        return jsonify({"error": "Driver media not found", "driver_id": document_id}), 404

    payload = snapshot.to_dict() or {}
    payload["id"] = snapshot.id
    return jsonify(payload)
