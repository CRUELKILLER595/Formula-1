from flask import jsonify,Blueprint
from services.firestore_services import db
article_route=Blueprint("article",__name__)
@article_route.route("/api/news/<id>")
def article(id):
   doc=db.collection("news").document(id).get()
   article=doc.to_dict()
   article["id"]=doc.id
   return jsonify(article)
