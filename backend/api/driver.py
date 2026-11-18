from flask import Blueprint,jsonify
import requests
driver_bp=Blueprint("driver",__name__)
from services.firestore_services import db
from analytics.graphs import generate_elo_graph

@driver_bp.route("/api/drivers/<driver_id>")
def driver(driver_id):

 doc = db.collection(
    "drivers"
).document(driver_id).get()

 if not doc.exists:

    return "Driver not found", 404

 driver = doc.to_dict()

 if "elo_history" in driver:

    generate_elo_graph(

        driver["elo_history"],

        driver["name"],

        driver_id

    )


 return jsonify(driver)
