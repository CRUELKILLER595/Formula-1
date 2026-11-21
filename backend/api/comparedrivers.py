from flask import Blueprint, jsonify

from services.firestore_services import db
from analytics.comparisions import compare_drivers


compare_driver = Blueprint("compare", __name__)


@compare_driver.route(
    "/api/compare/drivers/<id1>/<id2>"
)
def comparedriver(id1, id2):

    driver1_doc = db.collection(
        "drivers"
    ).document(id1).get()

    driver2_doc = db.collection(
        "drivers"
    ).document(id2).get()

    missing = []

    if not driver1_doc.exists:
        missing.append(id1)

    if not driver2_doc.exists:
        missing.append(id2)

    if missing:

        return jsonify({
            "error": "One or more drivers were not found",
            "missing_ids": missing
        }), 404

    driver1 = driver1_doc.to_dict() or {}
    driver2 = driver2_doc.to_dict() or {}

    driver1["id"] = driver1_doc.id
    driver2["id"] = driver2_doc.id

    comparison_df = compare_drivers(
        driver1,
        driver2
    )

    return jsonify({

        "driver1": driver1,

        "driver2": driver2,

        "comparison_df": comparison_df.to_dict(
            orient="records"
        )

    })