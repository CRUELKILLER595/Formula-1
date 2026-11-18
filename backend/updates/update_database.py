import requests
import firebase_admin
from firebase_admin import credentials
from firebase_admin import firestore
from update_news import update_news
from update_standings import update_driver_standings
from update_standings import update_constructor_standings
from update_elo import update_elo
cred=credentials.Certificate("../firebase_key.json")
firebase_admin.initialize_app(cred)
db=firestore.client()
if __name__ == "__main__":

    update_driver_standings()
    update_constructor_standings()
    update_news()
    update_elo()
    print("Database updated successfully.")

    