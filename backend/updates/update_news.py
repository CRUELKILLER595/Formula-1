import hashlib

from services.firestore_services import db
from services.gnews_service import fetch_news


def update_news():

    print("Fetching Formula 1 news...")

    data = fetch_news()

    articles = data.get("articles", [])

    if not isinstance(articles, list):
        raise RuntimeError(
            "News response articles field is not a list."
        )

    updated_count = 0

    for article in articles:

        if not isinstance(article, dict):
            continue

        url = (article.get("url") or "").strip()

        if not url:
            continue

        document_id = hashlib.sha256(
            url.encode("utf-8")
        ).hexdigest()

        source = article.get("source") or {}

        if not isinstance(source, dict):
            source = {}

        payload = {
            "title": article.get("title") or "",
            "description": article.get("description") or "",
            "content": article.get("content") or "",
            "image": article.get("image") or "",
            "url": url,
            "published": article.get("publishedAt") or "",
            "source": source.get("name") or ""
        }

        db.collection("news").document(
            document_id
        ).set(
            payload,
            merge=True
        )

        updated_count += 1

    print(
        f"News update completed: {updated_count} articles processed."
    )

    return updated_count


if __name__ == "__main__":
    update_news()