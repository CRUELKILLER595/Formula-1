"""Refresh F1 schedules from Jolpica without deleting Firestore documents by default.

The optional prune_stale=True mode removes current-season schedule docs that no
longer appear in the upstream response. Weekly automation leaves this disabled.
"""
from __future__ import annotations

import os
import time
from datetime import date

import requests
from dotenv import load_dotenv

from services.firestore_services import db

BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
load_dotenv(os.path.join(BACKEND_DIR, ".env"))

BASE_URL = os.getenv("JOLPICA_BASE_URL", "https://api.jolpi.ca/ergast/f1").rstrip("/")
HEADERS = {
    "User-Agent": os.getenv("JOLPICA_USER_AGENT", "TrackSide/1.0 weekly schedule sync"),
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


def fetch_season_schedule(year: int, retries: int = 4) -> list[dict]:
    url = f"{BASE_URL}/{int(year)}.json"
    last_error = None
    for attempt in range(retries):
        try:
            response = requests.get(
                url, params={"limit": 100}, headers=HEADERS, timeout=30
            )
            if response.status_code == 429:
                wait = min(2 ** attempt, 15)
                print(f"Jolpica rate limit reached; retrying in {wait}s")
                time.sleep(wait)
                continue
            response.raise_for_status()
            payload = response.json()
            races = (
                payload.get("MRData", {})
                .get("RaceTable", {})
                .get("Races", [])
            )
            if not races:
                raise RuntimeError(f"Jolpica returned no races for {year}.")
            time.sleep(0.25)
            return races
        except Exception as exc:
            last_error = exc
            if attempt + 1 < retries:
                time.sleep(min(2 ** attempt, 10))
    raise RuntimeError(f"Schedule fetch failed for {year}: {last_error}")


def build_sessions(race: dict) -> list[dict]:
    sessions = []
    for field, label in SESSION_FIELDS:
        value = race.get(field)
        if isinstance(value, dict) and value.get("date"):
            sessions.append({
                "name": label,
                "date": value.get("date", ""),
                "time": value.get("time", ""),
            })
    if race.get("date"):
        sessions.append({
            "name": "Race",
            "date": race.get("date", ""),
            "time": race.get("time", ""),
        })
    sessions.sort(key=lambda item: (item.get("date") or "", item.get("time") or ""))
    return sessions


def update_schedule(start_year: int = 2022, end_year: int | None = None,
                    prune_stale: bool = False) -> int:
    if end_year is None:
        end_year = date.today().year
    if start_year < 1950 or end_year < start_year:
        raise ValueError("Invalid schedule year range.")

    total_updated = 0
    for year in range(int(start_year), int(end_year) + 1):
        print(f"\nFetching {year} F1 schedule from Jolpica...")
        races = fetch_season_schedule(year)
        records = []
        desired_ids = set()

        for race in races:
            try:
                round_number = int(race.get("round", 0))
            except (TypeError, ValueError):
                continue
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
                    "sprint" if any(k in race for k in ("Sprint", "SprintQualifying", "SprintShootout"))
                    else "conventional"
                ),
                "race_date": race.get("date", ""),
                "race_time": race.get("time", ""),
                "circuit_id": circuit.get("circuitId", ""),
                "circuit_name": circuit.get("circuitName", ""),
                "sessions": sessions,
                "f1_api_support": False,
            }
            for index in range(1, 6):
                if index <= len(sessions):
                    payload[f"session{index}"] = sessions[index - 1]["name"]
                    payload[f"session{index}_date"] = sessions[index - 1]["date"]
                else:
                    payload[f"session{index}"] = ""
                    payload[f"session{index}_date"] = ""
            records.append((document_id, payload))

        if not records:
            raise RuntimeError(f"No valid rounds for {year}; existing schedule retained.")

        batch = db.batch()
        pending = 0
        for document_id, payload in records:
            batch.set(db.collection("schedule").document(document_id), payload, merge=True)
            pending += 1
            if pending >= 450:
                batch.commit()
                batch = db.batch()
                pending = 0
        if pending:
            batch.commit()

        stale_count = 0
        if prune_stale:
            stale_refs = [
                doc.reference
                for doc in db.collection("schedule").where("year", "==", year).stream()
                if doc.id not in desired_ids
            ]
            batch = db.batch()
            pending = 0
            for ref in stale_refs:
                batch.delete(ref)
                pending += 1
                stale_count += 1
                if pending >= 450:
                    batch.commit()
                    batch = db.batch()
                    pending = 0
            if pending:
                batch.commit()

        total_updated += len(records)
        print(
            f"Updated {len(records)} schedule documents for {year}; "
            f"stale documents removed: {stale_count}."
        )
        time.sleep(0.25)
    return total_updated


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Refresh F1 schedules from Jolpica.")
    parser.add_argument("--start-year", type=int, default=2022)
    parser.add_argument("--end-year", type=int, default=date.today().year)
    parser.add_argument("--prune-stale", action="store_true",
                        help="Delete stale schedule docs; off by default.")
    args = parser.parse_args()
    update_schedule(args.start_year, args.end_year, prune_stale=args.prune_stale)
