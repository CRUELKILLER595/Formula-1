"""Refresh Formula 1 race schedules directly from Jolpica-F1.

This does not use FastF1's live-timing schedule endpoint or request F1 account
credentials. It preserves the Firestore collection and frontend field names.
"""
import os
import time
from datetime import date

import requests
from dotenv import load_dotenv

from services.firestore_services import db

BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
load_dotenv(os.path.join(BACKEND_DIR, ".env"))

BASE_URL = os.getenv(
    "JOLPICA_BASE_URL",
    "https://api.jolpi.ca/ergast/f1"
).rstrip("/")

HEADERS = {
    "User-Agent": os.getenv(
        "JOLPICA_USER_AGENT",
        "Formula1Analytics/1.0"
    ),
    "Accept": "application/json",
}

SESSION_FIELDS = [
    ("FirstPractice", "Practice 1"),
    ("SecondPractice", "Practice 2"),
    ("ThirdPractice", "Practice 3"),
    ("SprintQualifying", "Sprint Qualifying"),
    ("SprintShootout", "Sprint Shootout"),
    ("Sprint", "Sprint"),
    ("Qualifying", "Qualifying"),
]


def fetch_season_schedule(year):
    url = f"{BASE_URL}/{year}.json"

    response = requests.get(
        url,
        params={"limit": 100},
        headers=HEADERS,
        timeout=30,
    )
    response.raise_for_status()

    payload = response.json()

    races = (
        payload.get("MRData", {})
        .get("RaceTable", {})
        .get("Races", [])
    )

    if not races:
        raise RuntimeError(
            f"Jolpica returned no races for {year}. "
            "Existing Firestore schedule was not changed."
        )

    return races


def build_sessions(race):
    sessions = []

    for field, label in SESSION_FIELDS:
        value = race.get(field)

        if not isinstance(value, dict) or not value.get("date"):
            continue

        sessions.append({
            "name": label,
            "date": value.get("date", ""),
            "time": value.get("time", ""),
        })

    # Race itself is a separate top-level field in Jolpica.
    if race.get("date"):
        sessions.append({
            "name": "Race",
            "date": race.get("date", ""),
            "time": race.get("time", ""),
        })

    sessions.sort(
        key=lambda item: (
            item.get("date") or "",
            item.get("time") or "",
        )
    )

    return sessions


def update_schedule(start_year=2022, end_year=None):
    if end_year is None:
        end_year = date.today().year

    total_updated = 0

    for year in range(start_year, end_year + 1):
        print(f"\nFetching {year} F1 schedule from Jolpica...")

        try:
            races = fetch_season_schedule(year)
        except Exception as exc:
            print(
                f"Schedule fetch failed for {year}: {exc}. "
                "Existing Firestore documents retained."
            )
            # Current-season refresh should not silently report success.
            raise

        desired_ids = set()
        records = []

        for race in races:
            round_number = int(race.get("round", 0))

            if round_number <= 0:
                continue

            document_id = f"{year}_{round_number}"
            desired_ids.add(document_id)

            circuit = race.get("Circuit") or {}
            location = circuit.get("Location") or {}
            sessions = build_sessions(race)

            payload = {
                "year": int(year),
                "round": round_number,
                "grand_prix": race.get("raceName", ""),
                "official_name": race.get("raceName", ""),
                "country": location.get("country", ""),
                "location": location.get("locality", ""),
                "event_format": (
                    "sprint"
                    if any(
                        key in race
                        for key in ("Sprint", "SprintQualifying", "SprintShootout")
                    )
                    else "conventional"
                ),
                "race_date": race.get("date", ""),
                "race_time": race.get("time", ""),
                "circuit_id": circuit.get("circuitId", ""),
                "circuit_name": circuit.get("circuitName", ""),
                "sessions": sessions,
                "f1_api_support": False,
            }

            # Preserve fields used by the Phase 1/2 frontend.
            for index in range(1, 6):
                if index <= len(sessions):
                    payload[f"session{index}"] = sessions[index - 1]["name"]
                    payload[f"session{index}_date"] = sessions[index - 1]["date"]
                else:
                    payload[f"session{index}"] = ""
                    payload[f"session{index}_date"] = ""

            records.append((document_id, payload))

        if not records:
            raise RuntimeError(
                f"No valid Grand Prix rounds found for {year}; "
                "existing schedule retained."
            )

        # Write new data before deleting stale records.
        batch = db.batch()
        pending = 0

        for document_id, payload in records:
            ref = db.collection("schedule").document(document_id)
            batch.set(ref, payload, merge=True)
            pending += 1

            if pending >= 450:
                batch.commit()
                batch = db.batch()
                pending = 0

        if pending:
            batch.commit()

        # Query only this season's documents. No next-season probing.
        stale_refs = []

        for doc in db.collection("schedule").where(
            "year", "==", year
        ).stream():
            if doc.id not in desired_ids:
                stale_refs.append(doc.reference)

        batch = db.batch()
        pending = 0

        for ref in stale_refs:
            batch.delete(ref)
            pending += 1

            if pending >= 450:
                batch.commit()
                batch = db.batch()
                pending = 0

        if pending:
            batch.commit()

        total_updated += len(records)

        print(
            f"Successfully updated {year}: {len(records)} races. "
            f"Removed {len(stale_refs)} stale records."
        )

        time.sleep(0.25)

    return total_updated


if __name__ == "__main__":
    update_schedule()
