
import json
from google.cloud import firestore

db = firestore.Client(project="f1-info-87b20")

collections = [
    "schedule",
    "circuits",
    "drivers",
    "teams",
    "race_results",
    "driver_standings",
    "constructor_standings",
]

output = {}

for collection in collections:
    docs = db.collection(collection).stream()
    output[collection] = {
        doc.id: doc.to_dict()
        for doc in docs
    }
    print(f"{collection}: {len(output[collection])} documents")

with open("trackside_firestore_export.json", "w", encoding="utf-8") as f:
    json.dump(output, f, indent=2, ensure_ascii=False, default=str)

print("Export complete.")
