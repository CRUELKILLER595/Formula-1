from services.firestore_services import db
from services.gnews_service import fetch_news


def update_news():

    print("Updating News...")

    data = fetch_news()

    for article in data["articles"]:

        db.collection("news").add({

            "title": article["title"],
            "description": article["description"],
            "content": article["content"],
            "image": article["image"],
            "url": article["url"],
            "published": article["publishedAt"],
            "source": article["source"]["name"]

        })

    print("✓ News Updated")


if __name__ == "__main__":
    update_news()