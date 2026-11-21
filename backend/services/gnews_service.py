"""GNews client configured for a rolling weekly news refresh."""
import os
from pathlib import Path

import requests
from dotenv import load_dotenv

BACKEND_DIR = Path(__file__).resolve().parents[1]
load_dotenv(BACKEND_DIR / ".env")

BASE_URL = "https://gnews.io/api/v4/search"


def fetch_news(
    query=None,
    language="en",
    country=None,
    max_results=10,
    published_from=None,
    published_to=None,
):
    api_key = os.getenv("NEWS_API_KEY")
    if not api_key:
        raise RuntimeError(
            "NEWS_API_KEY is missing from backend/.env. "
            "Add your GNews API key before running the weekly update."
        )

    if query is None:
        query = os.getenv(
            "GNEWS_QUERY",
            '"Formula 1" OR F1 OR "Grand Prix"'
        )

    params = {
        "q": query,
        "lang": language,
        "max": int(max_results),
        "sortby": "publishedAt",
        "apikey": api_key,
    }

    # Do not specify country by default: GNews country filters the source's
    # origin, not the country that the article is about.
    if country:
        params["country"] = country

    if published_from:
        params["from"] = published_from

    if published_to:
        params["to"] = published_to

    response = requests.get(
        BASE_URL,
        params=params,
        timeout=30,
    )
    response.raise_for_status()

    payload = response.json()
    if not isinstance(payload, dict):
        raise RuntimeError("GNews returned a non-object response.")

    if payload.get("errors"):
        raise RuntimeError(f"GNews API error: {payload['errors']}")

    if not isinstance(payload.get("articles"), list):
        raise RuntimeError("GNews response is missing its articles list.")

    return payload
