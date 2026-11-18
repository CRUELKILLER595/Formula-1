from services.firestore_services import db
from analytics.comparisions import compare_drivers
from flask import jsonify,Blueprint
compare_driver=Blueprint("compare",__name__)
@compare_driver.route(
"/api/compare/drivers/<id1>/<id2>"
)
def comparedriver(id1, id2):


 driver1 = db.collection(
    "drivers"
).document(id1).get().to_dict()

 driver2 = db.collection(
    "drivers"
).document(id2).get().to_dict()

 comparison_df = compare_drivers(

    driver1,

    driver2

)

 return jsonify({

    "driver1": driver1,

    "driver2": driver2,

    "comparison_df": comparison_df.to_dict(orient="records")

})