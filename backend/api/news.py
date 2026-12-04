from flask import Blueprint, jsonify

from services.firestore_services import db
from services.news_retention import is_recent_news, retention_cutoff

news_route = Blueprint("news", __name__)


@news_route.route("/api/news")
def news():
    cutoff = retention_cutoff(months=6)
    docs = db.collection("news").stream()
    articles = []

    for doc in docs:
        article = doc.to_dict() or {}
        # The API hides out-of-window and undated stories immediately, even
        # before the next scheduled Firestore cleanup has run.
        if not is_recent_news(article.get("published"), cutoff):
            continue
        article["id"] = doc.id
        articles.append(article)

    articles.sort(
        key=lambda article: str(article.get("published") or ""),
        reverse=True,
    )
    response = jsonify(articles)
    response.headers["Cache-Control"] = "public, max-age=300"
    return response
