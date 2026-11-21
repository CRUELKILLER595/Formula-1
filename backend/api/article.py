from flask import Blueprint, jsonify

from services.firestore_services import db


article_route = Blueprint("article", __name__)


@article_route.route("/api/news/<article_id>")
def article(article_id):

    doc = db.collection(
        "news"
    ).document(article_id).get()

    if not doc.exists:

        return jsonify({
            "error": "Article not found",
            "article_id": article_id
        }), 404

    article_data = doc.to_dict() or {}

    article_data["id"] = doc.id

    return jsonify(article_data)