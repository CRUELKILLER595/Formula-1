import firebase_admin
from firebase_admin import credentials, firestore
import fastf1

# ----------------------------
# Firebase
# ----------------------------

cred = credentials.Certificate("../firebase_key.json")
firebase_admin.initialize_app(cred)

db = firestore.client()

# ----------------------------
# Update Schedule
# ----------------------------

for year in range(2022, 2027):

    schedule = fastf1.get_event_schedule(year)

    for row in schedule.itertuples(index=False):

        db.collection("schedule").document(
            f"{year}_{row.RoundNumber}"
        ).set({

            "year": year,
            "round": int(row.RoundNumber),

            "grand_prix": row.EventName,
            "official_name": row.OfficialEventName,

            "country": row.Country,
            "location": row.Location,

            "event_format": row.EventFormat,

            "race_date": row.EventDate.isoformat(),

            "session1": row.Session1,
            "session1_date": str(row.Session1Date),

            "session2": row.Session2,
            "session2_date": str(row.Session2Date),

            "session3": row.Session3,
            "session3_date": str(row.Session3Date),

            "session4": row.Session4,
            "session4_date": str(row.Session4Date),

            "session5": row.Session5,
            "session5_date": str(row.Session5Date),

            "f1_api_support": row.F1ApiSupport

        })

    print(f"✓ {year} uploaded")