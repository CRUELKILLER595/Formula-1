"""One-off, conservative Firestore enrichment for incomplete F1 profiles.

Run from C:\\F1\\backend:
    python scripts\\repair_missing_profiles.py --audit
    python scripts\\repair_missing_profiles.py --apply

The script only fills blank/missing fields on four known records. It never
replaces non-empty values. Image downloads are best-effort; a failed download
will not write a broken image path to Firestore.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from urllib.parse import quote, unquote, urlparse

# When a script is launched as `python scripts\repair_missing_profiles.py`,
# Python places the scripts directory (not its parent) at sys.path[0]. Add the
# backend root explicitly so `services.firestore_services` can be imported.
BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

try:
    import requests
except ImportError:
    requests = None

try:
    from services.firestore_services import db
except Exception as exc:  # pragma: no cover - environment-specific import
    print("Could not import Firestore client.")
    print(f"Backend root added to Python path: {BACKEND_ROOT}")
    print(f"Current working directory: {Path.cwd()}")
    print(f"Import error: {exc}")
    raise SystemExit(1)

STATIC_ROOT = BACKEND_ROOT / "static" / "images"

# Curated from Formula1.com / FIA sources. Existing fields are never overwritten.
# Note: the `team` fields are intentionally not included; the project may use a
# season-specific assignment that should be preserved as stored.
PATCHES = {
    "drivers": {
        "CAM": {
            "fields": {
                "name": "Rafael Câmara",
                "nationality": "Brazilian",
                "date_of_birth": "2005-05-05",
                "number": "51",
                "summary": (
                    "Rafael Câmara is a Brazilian racing driver from Recife and a member "
                    "of the Ferrari Driver Academy. He won the 2024 Formula Regional "
                    "European Championship and the 2025 FIA Formula 3 Championship. "
                    "He competed in Formula 2 with Invicta Racing in 2026 and signed a "
                    "multi-year agreement to join Haas in Formula 1 for the 2027 season. "
                    "His Formula 1 profile records one Grand Prix entry, with no wins, "
                    "podiums, pole positions or World Championships at the time of the "
                    "profile snapshot."
                ),
                "championships": 0,
                "wins": 0,
                "podiums": 0,
                "pole_positions": 0,
                "fastest_laps": 0,
                "points": 0,
                "grand_prix_entered": 1,
                "url": "https://www.formula1.com/en/drivers/rafael-camara",
            },
            "wiki_title": "Rafael_C%C3%A2mara",
            "image_relpath": "drivers/Rafael_Camara.jpg",
            "image_field": "imageurl",
        },
        "TSU": {
            "fields": {
                "name": "Yuki Tsunoda",
                "nationality": "Japanese",
                "date_of_birth": "2000-05-11",
                "number": "22",
                "summary": (
                    "Yuki Tsunoda is a Japanese racing driver who made his Formula 1 "
                    "debut with AlphaTauri at the 2021 Bahrain Grand Prix. He later "
                    "raced for AlphaTauri, RB/Racing Bulls and Red Bull. His best "
                    "Formula 1 race finish is fourth place, achieved at the 2021 Abu "
                    "Dhabi Grand Prix. He has recorded no Grand Prix wins, podiums, "
                    "pole positions or World Drivers' Championship titles. His "
                    "career profile and season-by-season record can be used to trace "
                    "his progression through the sport since 2021."
                ),
                "championships": 0,
                "wins": 0,
                "podiums": 0,
                "pole_positions": 0,
                "fastest_laps": 1,
                "url": "https://www.formula1.com/en/latest/article/daring-driving-radio-rants-and-paddock-pals-yuki-tsunodas-f1-career-so-far.5idYRq13u9wPoy3Kv75auv",
            },
            "wiki_title": "Yuki_Tsunoda",
            "image_relpath": "drivers/Yuki_Tsunoda.jpg",
            "image_field": "imageurl",
        },
    },
    "circuits": {
        "madring": {
            "fields": {
                "name": "Madring",
                "country": "Spain",
                "location": "Madrid",
                "firstGrandPrix": "2026 Spanish Grand Prix",
                "length": "5.414 km",
                "laps": 57,
                "turns": 22,
                "raceDistance": "308.399 km",
                "lapRecord": "1:35.587 - George Russell (2026)",
                "currentChampion": "Kimi Antonelli",
                "mostWinsDriver": "Kimi Antonelli (1)",
                "summary": (
                    "Madring is a 5.414-kilometre, 22-turn motor-racing circuit in "
                    "Madrid, Spain. It hosted its inaugural Formula 1 Spanish Grand "
                    "Prix on 13 September 2026 over 57 laps. Kimi Antonelli won the "
                    "first Formula 1 race at the circuit. George Russell set the first "
                    "Grand Prix fastest lap with a time of 1:35.587."
                ),
                "url": "https://www.formula1.com/en/latest/article/circuit-guide-everything-you-need-to-know-about-the-madring.NF7Mh3iag3w9GUPlihwJA.NF7Mh3iag3w9GUPlihwJA",
            },
            "wiki_title": "Madring",
            "image_relpath": "circuits/madring.jpg",
            "image_field": "imageUrl",
        },
        "albert_park": {
            "fields": {
                "name": "Albert Park Grand Prix Circuit",
                "country": "Australia",
                "location": "Melbourne",
                "firstGrandPrix": 1996,
                "length": "5.278 km",
                "laps": 58,
                "turns": 14,
                "raceDistance": "306.124 km",
                "lapRecord": "1:19.813 - Charles Leclerc (2024)",
                "currentChampion": "George Russell",
                "mostWinsDriver": "Michael Schumacher (4)",
                "summary": (
                    "The Albert Park Grand Prix Circuit is a semi-permanent street "
                    "circuit around Albert Park Lake in Melbourne, Australia. It has "
                    "hosted the Australian Grand Prix since 1996. The 2026 Formula 1 "
                    "circuit guide lists a 5.278-kilometre layout with 14 turns and "
                    "58 race laps. George Russell won the 2026 Australian Grand Prix; "
                    "Michael Schumacher holds the record for the most wins at the venue, "
                    "with four."
                ),
                "url": "https://www.formula1.com/en/latest/article/circuit-guide-2026-australian-grand-prix-albert-park.19zPlhKhMbTaVNFIPKAAMa.19zPlhKhMbTaVNFIPKAAMa",
            },
            "wiki_title": "Melbourne_Grand_Prix_Circuit",
            "image_relpath": "circuits/albert_park.jpg",
            "image_field": "imageUrl",
        },
    },
}

REQUIRED_FOR_AUDIT = {
    "drivers": ["name", "nationality", "team", "summary", "imageurl"],
    "circuits": ["name", "country", "location", "summary", "imageUrl", "length", "laps"],
}


def is_blank(value) -> bool:
    return value is None or value == "" or value == [] or value == {}


def normalize_existing_image(value):
    if not isinstance(value, str):
        return value
    # Treat whitespace and accidental JSON-style quote wrapping as malformed.
    return value.strip().strip('"').strip()


def collection_records(collection_name):
    records = []
    for snap in db.collection(collection_name).stream():
        records.append((snap.id, snap.to_dict() or {}))
    return records


def audit():
    print("\n=== INCOMPLETE PROFILE AUDIT ===")
    for collection_name, required_fields in REQUIRED_FOR_AUDIT.items():
        print(f"\n[{collection_name}]")
        missing_count = 0
        for doc_id, data in collection_records(collection_name):
            missing = []
            for field in required_fields:
                value = data.get(field)
                if field in ("imageurl", "imageUrl"):
                    value = normalize_existing_image(value)
                if is_blank(value):
                    missing.append(field)
            if missing:
                missing_count += 1
                print(f"  {doc_id}: {', '.join(missing)} | {data.get('name', '(no name)')}")
        if not missing_count:
            print("  No missing fields found for the audited fields.")

    print("\nKnown targeted records in this repair:")
    print("  Drivers: CAM (Rafael Câmara), TSU (Yuki Tsunoda)")
    print("  Circuits: madring, albert_park")
    print("Audit is read-only. No Firestore documents were changed.")


def resolve_doc(collection_name: str, preferred_id: str):
    direct = db.collection(collection_name).document(preferred_id).get()
    if direct.exists:
        return direct.reference, direct.to_dict() or {}

    # Fallback: find matching code/circuit_id if the Firestore doc ID differs.
    id_field = "code" if collection_name == "drivers" else "circuit_id"
    for snap in db.collection(collection_name).stream():
        data = snap.to_dict() or {}
        if str(data.get(id_field, "")).lower() == preferred_id.lower():
            return snap.reference, data
    return None, None


def download_wikipedia_image(title: str, destination: Path) -> bool:
    if requests is None:
        print("    requests is unavailable; skipping image download.")
        return False

    endpoint = f"https://en.wikipedia.org/api/rest_v1/page/summary/{quote(unquote(title), safe='')}"
    try:
        response = requests.get(
            endpoint,
            headers={"User-Agent": "TrackSide-F1-profile-repair/1.0 (personal project)"},
            timeout=20,
        )
        response.raise_for_status()
        payload = response.json()
        image_url = (
            (payload.get("originalimage") or {}).get("source")
            or (payload.get("thumbnail") or {}).get("source")
        )
        if not image_url:
            print(f"    No Wikipedia thumbnail found for {title}; image field left unchanged.")
            return False

        image_response = requests.get(image_url, timeout=30)
        image_response.raise_for_status()
        content_type = image_response.headers.get("content-type", "")
        if not content_type.startswith("image/"):
            print(f"    Thumbnail response was not an image ({content_type}); skipped.")
            return False

        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(image_response.content)
        print(f"    Downloaded image: {destination}")
        return True
    except Exception as exc:
        print(f"    Image download failed for {title}: {exc}")
        return False


def apply_patch(collection_name: str, record_id: str, config: dict, apply: bool):
    ref, existing = resolve_doc(collection_name, record_id)
    if ref is None:
        print(f"  [SKIP] {collection_name}/{record_id}: document not found")
        return

    patch = {}
    for field, value in config["fields"].items():
        if is_blank(existing.get(field)):
            patch[field] = value

    image_field = config["image_field"]
    existing_image = normalize_existing_image(existing.get(image_field))
    if is_blank(existing_image):
        local_image = STATIC_ROOT / config["image_relpath"]
        if local_image.exists():
            patch[image_field] = "/static/images/" + config["image_relpath"].replace("\\", "/")
        else:
            title = config.get("wiki_title")
            if title and download_wikipedia_image(title, local_image):
                patch[image_field] = "/static/images/" + config["image_relpath"].replace("\\", "/")

    if not patch:
        print(f"  [OK] {collection_name}/{ref.id}: no blank targeted fields")
        return

    print(f"  [{ 'WRITE' if apply else 'DRY RUN' }] {collection_name}/{ref.id}")
    for key, value in patch.items():
        preview = value if len(str(value)) < 160 else str(value)[:157] + "..."
        print(f"      {key}: {preview}")

    if apply:
        ref.set(patch, merge=True)
        print("      Firestore merge write complete.")


def main():
    parser = argparse.ArgumentParser(description="Audit or fill blank F1 driver/circuit profile fields.")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--audit", action="store_true", help="Read-only report of missing profile fields.")
    mode.add_argument("--apply", action="store_true", help="Fill blank fields for the four curated records.")
    args = parser.parse_args()

    audit()
    if args.audit:
        return

    print("\n=== TARGETED REPAIR ===")
    print("Only blank fields will be written. Existing non-empty values are preserved.")
    for collection_name, entries in PATCHES.items():
        for record_id, config in entries.items():
            apply_patch(collection_name, record_id, config, apply=True)

    print("\nRepair run finished. Restart Flask and refresh the Drivers/Circuits pages.")


if __name__ == "__main__":
    main()
