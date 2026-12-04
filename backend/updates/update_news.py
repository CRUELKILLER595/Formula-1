"""Fetch and upsert only Formula 1 news published within the last six months."""
import hashlib
from datetime import datetime, timezone

from services.firestore_services import db
from services.gnews_service import fetch_news
from services.news_retention import is_recent_news, retention_cutoff


def update_news():
    print("Fetching Formula 1 news from the six-month retention window...")
    cutoff = retention_cutoff(months=6)
    data = fetch_news(published_from=cutoff.isoformat())
    articles = data.get("articles", [])

    if not isinstance(articles, list):
        raise RuntimeError("News response articles field is not a list.")

    updated_count = 0
    skipped_outside_window = 0

    for article in articles:
        if not isinstance(article, dict):
            continue
        published = article.get("publishedAt") or article.get("published") or ""
        if not is_recent_news(published, cutoff):
            skipped_outside_window += 1
            continue

        url = (article.get("url") or "").strip()
        if not url:
            continue

        document_id = hashlib.sha256(url.encode("utf-8")).hexdigest()
        source = article.get("source") or {}
        if not isinstance(source, dict):
            source = {}

        payload = {
            "title": article.get("title") or "",
            "description": article.get("description") or "",
            "content": article.get("content") or "",
            "image": article.get("image") or "",
            "url": url,
            "published": published,
            "source": source.get("name") or "",
            "updated_at": datetime.now(timezone.utc).isoformat(),
        }

        db.collection("news").document(document_id).set(payload, merge=True)
        updated_count += 1

    print(
        f"News update completed: {updated_count} articles upserted; "
        f"{skipped_outside_window} outside the retention window skipped."
    )
    return {
        "updated": updated_count,
        "skipped_outside_window": skipped_outside_window,
        "retention_cutoff_utc": cutoff.isoformat(),
    }


if __name__ == "__main__":
    update_news()
