from flask import Blueprint
from flask import jsonify
from flask_cors import CORS
from services.firestore_services import db
news_route=Blueprint("news",__name__)
@news_route.route("/api/news")
def news():

    docs = db.collection("news").stream()

    articles = []

    for doc in docs:

        article = doc.to_dict()
        article["id"] = doc.id

        articles.append(article)

    return jsonify(articles)