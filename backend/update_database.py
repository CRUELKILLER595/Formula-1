import requests
import firebase_admin
from fastf1.ergast import Ergast
from firebase_admin import credentials
from firebase_admin import firestore
from updates.update_news import update_news
cred=credentials.Certificate("../firebase_key.json")
firebase_admin.initialize_app(cred)
db=firestore.client()

ergast=Ergast(result_type="pandas")


   

def news():

    print("Updating News...")

    data = update_news.update_news()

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

    print("✓ News Updated!")

print("News Updated!")
def update_driver_standings():
 ergast= Ergast(result_type="pandas")
 for year in range(2022, 2027):
 
   response = ergast.get_driver_standings(season=year)

   standings = response.content[0]
   for row in standings.itertuples(index=False):
     firstName=row.givenName
     lastName=row.familyName
     Name=firstName+" "+lastName
     driver_id = row.driverId
     points = row.points
     position = row.position
     nationality=row.driverNationality
     wins=row.wins
     db.collection("driver_standings").document(f"{year}_{driver_id}").set({
        "year": year,
        "driver_id": driver_id,
        "points": points,
        "position": position,
        "nationality": nationality,
        "wins": wins,
        "name":Name

    })
def update_constructor_standings():
   ergast=Ergast(result_type="pandas")
   for year in range(2022,2027):
      response=ergast.get_constructor_standings(season=year)
      standings=response.content[0]
      for row in standings.itertuples(index=False):
         points=row.points
         Id=row.constructorId
         name=row.constructorName
         url=row.constructorUrl
         nat=row.constructorNationality
         db.collection("constructor_standings").document(f"{year}_{Id}").set({
         "year": year,
         "Constructor_id": Id,
        "Name": name,
        "url": url,
        "nationality": nat,
        "points":points,
        "position":0

        
    })
 
def update_elo():
    elo_history = {

    "VER": {
        "2021": 1850,
        "2022": 1920,
        "2023": 1990,
        "2024": 2040,
        "2025": 2070,
        "2026": 2050
    },

    "HAM": {
        "2021": 2100,
        "2022": 2050,
        "2023": 2020,
        "2024": 2010,
        "2025": 2080,
        "2026": 2100
    },

    "LEC": {
        "2021": 1750,
        "2022": 1840,
        "2023": 1850,
        "2024": 1870,
        "2025": 1890,
        "2026": 1900
    },

    "NOR": {
        "2021": 1700,
        "2022": 1740,
        "2023": 1780,
        "2024": 1840,
        "2025": 1870,
        "2026": 1880
    },

    "PIA": {
        "2021": 1500,
        "2022": 1500,
        "2023": 1680,
        "2024": 1780,
        "2025": 1840,
        "2026": 1860
    },

    "RUS": {
        "2021": 1720,
        "2022": 1780,
        "2023": 1810,
        "2024": 1820,
        "2025": 1830,
        "2026": 1840
    },

    "ALO": {
        "2021": 1880,
        "2022": 1900,
        "2023": 1940,
        "2024": 1930,
        "2025": 1940,
        "2026": 1950
    },

    "SAI": {
        "2021": 1720,
        "2022": 1770,
        "2023": 1780,
        "2024": 1790,
        "2025": 1800,
        "2026": 1800
    },

    "PER": {
        "2021": 1750,
        "2022": 1800,
        "2023": 1820,
        "2024": 1800,
        "2025": 1780,
        "2026": 1780
    },

    "GAS": {
        "2021": 1700,
        "2022": 1710,
        "2023": 1715,
        "2024": 1718,
        "2025": 1720,
        "2026": 1720
    },

    "ALB": {
        "2021": 1600,
        "2022": 1650,
        "2023": 1680,
        "2024": 1695,
        "2025": 1705,
        "2026": 1710
    },

    "OCO": {
        "2021": 1690,
        "2022": 1700,
        "2023": 1705,
        "2024": 1695,
        "2025": 1700,
        "2026": 1700
    },

    "HUL": {
        "2021": 1650,
        "2022": 1650,
        "2023": 1660,
        "2024": 1670,
        "2025": 1675,
        "2026": 1680
    },

    "TSU": {
        "2021": 1550,
        "2022": 1600,
        "2023": 1630,
        "2024": 1650,
        "2025": 1660,
        "2026": 1670
    },

    "ANT": {
        "2021": 1500,
        "2022": 1500,
        "2023": 1500,
        "2024": 1500,
        "2025": 1620,
        "2026": 1660
    },

    "LAW": {
        "2021": 1500,
        "2022": 1500,
        "2023": 1540,
        "2024": 1580,
        "2025": 1620,
        "2026": 1640
    },

    "BEA": {
        "2021": 1500,
        "2022": 1500,
        "2023": 1500,
        "2024": 1560,
        "2025": 1600,
        "2026": 1620
    },

    "BOR": {
        "2021": 1500,
        "2022": 1500,
        "2023": 1500,
        "2024": 1550,
        "2025": 1580,
        "2026": 1600
    },

    "HAD": {
        "2021": 1500,
        "2022": 1500,
        "2023": 1500,
        "2024": 1530,
        "2025": 1560,
        "2026": 1580
    },

    "STR": {
        "2021": 1600,
        "2022": 1580,
        "2023": 1570,
        "2024": 1565,
        "2025": 1560,
        "2026": 1560
    },

    "COL": {
        "2021": 1500,
        "2022": 1500,
        "2023": 1500,
        "2024": 1530,
        "2025": 1540,
        "2026": 1550
    },

    "LIN": {
        "2021": 1500,
        "2022": 1500,
        "2023": 1500,
        "2024": 1520,
        "2025": 1530,
        "2026": 1540
    }
}
    for driver_id, history in elo_history.items():
      doc_ref=db.collection("drivers").document(driver_id)
      if doc_ref.get().exists:
         doc_ref.update({
            "elo": history["2026"],

            "peak_elo": max(history.values()),

            "elo_history": history
         })
    else:
       print(f"skipping{driver_id}-document not found")
         
   
if __name__ == "__main__":

    update_driver_standings()
    update_constructor_standings()
    news()
    update_elo()
    print("Database updated successfully.")

    