from flask import Blueprint, jsonify

from services.firestore_services import db

article_route = Blueprint("article", __name__)


@article_route.route("/api/news/<article_id>")
def article(article_id):
    collection = db.collection("news")
    doc = collection.document(article_id).get()

    if not doc.exists:
        return jsonify({"error": "Article not found", "article_id": article_id}), 404

    article_data = doc.to_dict() or {}
    canonical_id = article_data.get("duplicateOf")
    if canonical_id:
        canonical_doc = collection.document(str(canonical_id)).get()
        if not canonical_doc.exists:
            return jsonify({"error": "Canonical article not found", "article_id": article_id}), 404
        article_data = canonical_doc.to_dict() or {}
        article_data["id"] = canonical_doc.id
        article_data["resolvedFromDuplicate"] = article_id
        return jsonify(article_data)

    article_data["id"] = doc.id
    return jsonify(article_data)
