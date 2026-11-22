import re
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from flask import Blueprint, jsonify

from services.firestore_services import db

news_route = Blueprint("news", __name__)


def normalize_text(value):
    text = str(value or "").casefold()
    text = re.sub(r"https?://\S+", " ", text)
    text = re.sub(r"[^a-z0-9]+", " ", text)
    return " ".join(text.split())


def normalize_url(value):
    if not isinstance(value, str) or not value.strip():
        return ""
    try:
        parsed = urlsplit(value.strip())
        host = (parsed.hostname or "").casefold().removeprefix("www.")
        port = f":{parsed.port}" if parsed.port else ""
        ignored = {"fbclid", "gclid", "ocid", "ref", "source"}
        query = [
            (key, val)
            for key, val in parse_qsl(parsed.query, keep_blank_values=True)
            if not key.casefold().startswith("utm_") and key.casefold() not in ignored
        ]
        return urlunsplit((parsed.scheme.casefold() or "https", host + port,
                           parsed.path.rstrip("/"), urlencode(sorted(query)), ""))
    except Exception:
        return value.strip().casefold().rstrip("/")


def article_quality(article):
    description = str(article.get("description") or "").strip()
    content = str(article.get("content") or "").strip()
    return (
        min(len(description), 500)
        + min(len(content), 1200) * 0.35
        + (80 if article.get("image") else 0)
        + (35 if article.get("source") else 0)
        + (20 if article.get("url") else 0)
    )


def deduplicate_articles(articles):
    """Hide exact URL duplicates and same-day syndicated headlines at read time.

    This is a presentation filter; it never deletes Firestore records. Explicitly
    marked duplicate records are hidden, while the article endpoint resolves
    existing links to their canonical record.
    """
    candidates = sorted(articles, key=article_quality, reverse=True)
    seen_urls = set()
    seen_headlines = set()
    unique = []

    for article in candidates:
        if article.get("duplicateOf"):
            continue
        title = normalize_text(article.get("title") or article.get("headline"))
        url = normalize_url(article.get("url") or article.get("link"))
        published = str(article.get("published") or article.get("publishedAt") or "")
        day = published[:10] or "undated"
        headline_key = (title, day) if len(title) >= 35 else None

        if (url and url in seen_urls) or (headline_key and headline_key in seen_headlines):
            continue
        if url:
            seen_urls.add(url)
        if headline_key:
            seen_headlines.add(headline_key)
        unique.append(article)

    unique.sort(
        key=lambda article: str(article.get("published") or article.get("publishedAt") or ""),
        reverse=True,
    )
    return unique


@news_route.route("/api/news")
def news():
    articles = []
    for doc in db.collection("news").stream():
        article = doc.to_dict() or {}
        if article.get("duplicateOf"):
            continue
        article["id"] = doc.id
        articles.append(article)
    return jsonify(deduplicate_articles(articles))
