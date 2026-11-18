import os
import requests
from dotenv import load_dotenv
load_dotenv()
BASE_URL = "https://gnews.io/api/v4/search"
def fetch_news(
        query="Formula 1",
        language="en",
        country="us",
        max_results=10

):
    api_key=os.getenv("NEWS_API_KEY")
    params = {
        "q": query,
        "lang": language,
        "country": country,
        "max": max_results,
        "apikey": api_key
    }

    response = requests.get(
        BASE_URL,
        params=params,
        timeout=15
    )
    return response.json()