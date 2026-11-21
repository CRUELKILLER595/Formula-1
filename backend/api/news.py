from flask import Blueprint, jsonify

from services.firestore_services import db


news_route = Blueprint("news", __name__)


@news_route.route("/api/news")
def news():

    docs = db.collection("news").stream()

    articles = []

    for doc in docs:

        article = doc.to_dict() or {}
        article["id"] = doc.id

        articles.append(article)

    articles.sort(
        key=lambda article: str(
            article.get("published") or ""
        ),
        reverse=True
    )

    return jsonify(articles)