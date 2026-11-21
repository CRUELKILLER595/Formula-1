"""Synchronize active-season Formula 1 drivers, constructors and circuits.

Uses the full Jolpica standings endpoints (no position filter). Firestore writes
use merge=True and preserve the project's existing document IDs when possible.
"""
import os
import re
import time
from datetime import date, datetime, timezone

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
        "Formula1Analytics/1.0 (weekly data synchronization)"
    ),
    "Accept": "application/json",
}


def normalize(value):
    return re.sub(r"[^a-z0-9]", "", str(value or "").lower())


def fetch_jolpica(path, params=None):
    url = f"{BASE_URL}/{path.lstrip('/')}"
    last_error = None

    for attempt in range(4):
        try:
            response = requests.get(
                url,
                params=params or {"limit": 100},
                headers=HEADERS,
                timeout=30,
            )

            if response.status_code == 429:
                wait_seconds = min(2 ** attempt, 15)
                print(
                    f"Jolpica rate limit reached. "
                    f"Retrying in {wait_seconds}s..."
                )
                time.sleep(wait_seconds)
                continue

            response.raise_for_status()
            payload = response.json()

            if not isinstance(payload, dict) or "MRData" not in payload:
                raise RuntimeError(
                    f"Unexpected Jolpica response from {url}"
                )

            time.sleep(0.25)
            return payload["MRData"]

        except Exception as exc:
            last_error = exc
            if attempt < 3:
                time.sleep(min(2 ** attempt, 10))

    raise RuntimeError(
        f"Jolpica request failed for {path}: {last_error}"
    )


def get_collection_docs(collection_name):
    return list(db.collection(collection_name).stream())


def match_existing_doc(docs, candidate_ids, candidate_names):
    id_keys = {
        normalize(value)
        for value in candidate_ids
        if value
    }
    name_keys = {
        normalize(value)
        for value in candidate_names
        if value
    }

    # First match stable identifiers already present in Firestore.
    for doc in docs:
        data = doc.to_dict() or {}

        possible_ids = {
            normalize(doc.id),
            normalize(data.get("code")),
            normalize(data.get("driver_id")),
            normalize(data.get("api_id")),
            normalize(data.get("constructor_id")),
            normalize(data.get("team_id")),
            normalize(data.get("circuit_id")),
        }

        if id_keys.intersection(possible_ids):
            return doc.reference

    # Fall back to exact normalized display names.
    for doc in docs:
        data = doc.to_dict() or {}

        possible_names = {
            normalize(data.get("name")),
            normalize(data.get("Name")),
            normalize(data.get("team")),
            normalize(data.get("circuitName")),
        }
        possible_names.discard("")

        if name_keys.intersection(possible_names):
            return doc.reference

    return None


def sync_current_drivers(year, driver_docs):
    # IMPORTANT: no trailing /1. That would filter to position 1 only.
    mrdata = fetch_jolpica(
        f"{year}/driverStandings.json",
        {"limit": 100},
    )

    table = mrdata.get("StandingsTable", {})
    lists = table.get("StandingsLists", [])

    if not lists:
        raise RuntimeError(
            f"No driver standings list returned for {year}; "
            "existing driver profiles were retained."
        )

    rows = lists[0].get("DriverStandings", [])

    if not rows:
        raise RuntimeError(
            f"Empty driver roster returned for {year}; "
            "existing driver profiles were retained."
        )

    updated = 0
    team_drivers = {}
    now = datetime.now(timezone.utc).isoformat()

    for row in rows:
        driver = row.get("Driver") or {}
        driver_id = driver.get("driverId")

        if not driver_id:
            continue

        code = driver.get("code") or driver_id[:3].upper()
        name = " ".join(
            part for part in (
                driver.get("givenName"),
                driver.get("familyName"),
            ) if part
        ).strip()

        constructors = row.get("Constructors") or []
        current_constructor = constructors[-1] if constructors else {}
        current_team = current_constructor.get("name", "")

        ref = match_existing_doc(
            driver_docs,
            [code, driver_id],
            [name],
        )

        if ref is None:
            # Preserve the existing project's usual three-letter driver ID
            # convention for profiles newly discovered from the API.
            ref = db.collection("drivers").document(code.upper())

        ref.set(
            {
                "driver_id": driver_id,
                "code": code.upper(),
                "number": driver.get("permanentNumber", ""),
                "name": name,
                "nationality": driver.get("nationality", ""),
                "date_of_birth": driver.get("dateOfBirth", ""),
                "url": driver.get("url", ""),
                "team": current_team,
                "last_synced_at": now,
            },
            merge=True,
        )

        updated += 1

        constructor_id = current_constructor.get("constructorId")
        if constructor_id:
            team_drivers.setdefault(constructor_id, [])
            team_drivers[constructor_id].append(name)

    if updated == 0:
        raise RuntimeError(
            f"No driver documents were synchronized for {year}."
        )

    return updated, team_drivers


def sync_current_teams(year, team_docs, team_drivers):
    # IMPORTANT: no trailing /1. That would filter to position 1 only.
    mrdata = fetch_jolpica(
        f"{year}/constructorStandings.json",
        {"limit": 100},
    )

    table = mrdata.get("StandingsTable", {})
    lists = table.get("StandingsLists", [])

    if not lists:
        raise RuntimeError(
            f"No constructor standings list returned for {year}; "
            "existing team profiles were retained."
        )

    rows = lists[0].get("ConstructorStandings", [])

    if not rows:
        raise RuntimeError(
            f"Empty constructor roster returned for {year}; "
            "existing team profiles were retained."
        )

    updated = 0
    now = datetime.now(timezone.utc).isoformat()

    for row in rows:
        constructor = row.get("Constructor") or {}
        constructor_id = constructor.get("constructorId")

        if not constructor_id:
            continue

        name = constructor.get("name") or constructor_id

        ref = match_existing_doc(
            team_docs,
            [constructor_id],
            [name],
        )

        if ref is None:
            ref = db.collection("teams").document(constructor_id)

        ref.set(
            {
                "constructor_id": constructor_id,
                "name": name,
                "nationality": constructor.get("nationality", ""),
                "url": constructor.get("url", ""),
                "currentDrivers": team_drivers.get(constructor_id, []),
                "last_synced_at": now,
            },
            merge=True,
        )

        updated += 1

    if updated == 0:
        raise RuntimeError(
            f"No constructor documents were synchronized for {year}."
        )

    return updated


def safe_float(value):
    try:
        if value in (None, ""):
            return None
        return float(value)
    except (TypeError, ValueError):
        return None


def sync_current_circuits(year, circuit_docs):
    mrdata = fetch_jolpica(
        f"{year}/circuits.json",
        {"limit": 100},
    )

    circuits = (
        mrdata.get("CircuitTable", {})
        .get("Circuits", [])
    )

    if not circuits:
        raise RuntimeError(
            f"No circuits returned for {year}; "
            "existing circuit profiles were retained."
        )

    updated = 0
    now = datetime.now(timezone.utc).isoformat()

    for circuit in circuits:
        circuit_id = circuit.get("circuitId")

        if not circuit_id:
            continue

        location = circuit.get("Location") or {}
        name = circuit.get("circuitName") or circuit_id

        ref = match_existing_doc(
            circuit_docs,
            [circuit_id],
            [name],
        )

        if ref is None:
            ref = db.collection("circuits").document(circuit_id)

        ref.set(
            {
                "circuit_id": circuit_id,
                "name": name,
                "location": location.get("locality", ""),
                "country": location.get("country", ""),
                "latitude": safe_float(location.get("lat")),
                "longitude": safe_float(location.get("long")),
                "url": circuit.get("url", ""),
                "last_synced_at": now,
            },
            merge=True,
        )

        updated += 1

    if updated == 0:
        raise RuntimeError(
            f"No circuit documents were synchronized for {year}."
        )

    return updated


def sync_reference_data(year=None):
    if year is None:
        year = date.today().year

    print(f"Synchronizing current-season reference data for {year}...")

    driver_docs = get_collection_docs("drivers")
    team_docs = get_collection_docs("teams")
    circuit_docs = get_collection_docs("circuits")

    drivers_updated, team_drivers = sync_current_drivers(
        year,
        driver_docs,
    )

    teams_updated = sync_current_teams(
        year,
        team_docs,
        team_drivers,
    )

    circuits_updated = sync_current_circuits(
        year,
        circuit_docs,
    )

    result = {
        "drivers": drivers_updated,
        "teams": teams_updated,
        "circuits": circuits_updated,
        "year": year,
    }

    print(
        f"Reference data synchronized: {drivers_updated} drivers, "
        f"{teams_updated} teams, {circuits_updated} circuits."
    )

    return result


if __name__ == "__main__":
    sync_reference_data()
