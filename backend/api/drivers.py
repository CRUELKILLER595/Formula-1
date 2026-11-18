import flask
from flask import Blueprint
from flask import jsonify
from flask_cors import CORS
from services.firestore_services import db
drivers_bp=Blueprint("drivers",__name__)
@drivers_bp.route('/api/drivers')
def drivers():
 drivers = []

 for doc in db.collection("drivers").stream():

    driver = doc.to_dict()

    driver["id"] = doc.id

    drivers.append(driver)

 return jsonify(drivers)