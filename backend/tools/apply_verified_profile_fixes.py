"""Apply only the reviewed 2026 profile corrections listed in this file.

Default mode is DRY RUN. Add --apply to write the listed fields to existing
Firestore documents. It never creates or deletes documents.
"""
from __future__ import annotations

import argparse
import re
from services.firestore_services import db

VERIFIED_DATE = "2026-11-22"

TEAM_FIXES = {
    "alpine": {
        "nationality": "French",
        "currentDrivers": ["Pierre Gasly", "Franco Colapinto"],
    },
    "aston martin": {
        "nationality": "British",
        "currentDrivers": ["Fernando Alonso", "Lance Stroll"],
        "identitySince": 2021,
        "joinedF1": 2018,
        "firstTeamEntry": 2018,
        "summary": (
            "Aston Martin returned to Formula One under its current name in 2021. "
            "The present team entry dates to 2018 and continues the Silverstone-based "
            "Force India/Racing Point lineage. The team is based at Silverstone in the UK."
        ),
    },
    "audi": {
        "nationality": "German",
        "currentDrivers": ["Nico Hulkenberg", "Gabriel Bortoleto"],
    },
    "cadillac": {
        "nationality": "American",
        "currentDrivers": ["Sergio Perez", "Valtteri Bottas"],
    },
    "ferrari": {
        "nationality": "Italian",
        "currentDrivers": ["Charles Leclerc", "Lewis Hamilton"],
    },
    "haas f1 team": {
        "nationality": "American",
        "currentDrivers": ["Oliver Bearman", "Rafael Camara"],
        "currentDriversNote": (
            "Rafael Câmara raced alongside Oliver Bearman at the 2026 Las Vegas Grand Prix. "
            "Haas had not confirmed its driver for the final two rounds as of 22 November 2026."
        ),
    },
    "mclaren": {
        "nationality": "British",
        "currentDrivers": ["Lando Norris", "Oscar Piastri"],
    },
    "mercedes": {
        "nationality": "German",
        "currentDrivers": ["George Russell", "Andrea Kimi Antonelli"],
    },
    "red bull racing": {
        "nationality": "Austrian",
        "currentDrivers": ["Max Verstappen", "Isack Hadjar"],
    },
    "racing bulls": {
        "nationality": "Italian",
        "currentDrivers": ["Liam Lawson", "Arvid Lindblad"],
    },
    "williams": {
        "nationality": "British",
        "currentDrivers": ["Carlos Sainz", "Alexander Albon"],
    },
}

RUSSELL_FIX = {
    "nationality": "British",
    "team": "Mercedes",
    "wins": 8,
    "podiums": 32,
    "pole_positions": 13,
    "fastest_laps": 13,
    "championships": 0,
    "summary": (
        "George Russell is a British Formula One driver who made his Grand Prix debut "
        "with Williams in 2019. He joined Mercedes as a race driver in 2022 and took "
        "his first Grand Prix victory at the 2022 São Paulo Grand Prix. He races for "
        "Mercedes in the 2026 season."
    ),
}

SOURCES = {
    "season_roster": "https://www.formula1.com/en/drivers",
    "team_nationalities_crosscheck": "https://www.motorsport.com/f1/teams/",
    "aston_martin_profile": "https://www.formula1.com/en/teams/aston-martin",
    "russell_profile": "https://www.formula1.com/en/drivers/george-russell",
    "russell_fastest_laps_crosscheck": "https://f1online.news/drivers/george-russell/stats",
    "haas_las_vegas_lineup": "https://www.formula1.com/en/latest/article/haas-confirm-camara-to-race-for-the-team-in-las-vegas-as-hirakawa-returns-for-fp1-appearance.2as7TuSF4UHgXczZlu4245",
    "haas_final_rounds_status": "https://www.formula1.com/en/latest/article/camara-looks-ahead-to-second-f1-outing-and-offers-update-on-plans-for-final-races.75aokJ7GXrP44nJ1p7NZbv",
}


def norm(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", str(value or "").casefold()).strip()


def find_team_documents():
    matches = {}
    for snapshot in db.collection("teams").stream():
        data = snapshot.to_dict() or {}
        name = norm(data.get("name") or data.get("Name") or snapshot.id)
        if name in TEAM_FIXES:
            matches[name] = snapshot.reference
    return matches


def find_russell_document():
    for snapshot in db.collection("drivers").stream():
        data = snapshot.to_dict() or {}
        name = norm(data.get("name") or data.get("Name"))
        code = norm(data.get("code") or data.get("driver_id") or snapshot.id)
        if name == "george russell" or code == "rus" or snapshot.id.upper() == "RUS":
            return snapshot.reference
    return None


def main():
    parser = argparse.ArgumentParser(description="Dry-run or apply verified TrackSide profile corrections.")
    parser.add_argument("--apply", action="store_true", help="Write the listed field updates to existing documents.")
    args = parser.parse_args()

    print("TrackSide verified profile corrections")
    print("MODE:", "APPLY" if args.apply else "DRY RUN (no writes)")
    print("Verification date:", VERIFIED_DATE)

    team_refs = find_team_documents()
    for team_name, fields in TEAM_FIXES.items():
        ref = team_refs.get(team_name)
        if not ref:
            print(f"[NOT FOUND] teams/{team_name}: no exact name match; skipped")
            continue
        payload = {
            **fields,
            "dataVerifiedAt": VERIFIED_DATE,
            "dataSources": {
                "official_2026_driver_roster": SOURCES["season_roster"],
                "team_nationalities_crosscheck": SOURCES["team_nationalities_crosscheck"],
            },
        }
        if team_name == "aston martin":
            payload["dataSources"]["team_history"] = SOURCES["aston_martin_profile"]
        if team_name == "haas f1 team":
            payload["dataSources"]["las_vegas_lineup"] = SOURCES["haas_las_vegas_lineup"]
            payload["dataSources"]["final_rounds_status"] = SOURCES["haas_final_rounds_status"]
        print(f"[TEAM] {ref.path}: {payload}")
        if args.apply:
            ref.set(payload, merge=True)

    russell_ref = find_russell_document()
    if russell_ref:
        payload = {
            **RUSSELL_FIX,
            "dataVerifiedAt": VERIFIED_DATE,
            "dataSources": {
                "official_f1_profile": SOURCES["russell_profile"],
                "fastest_laps_crosscheck": SOURCES["russell_fastest_laps_crosscheck"],
            },
        }
        print(f"[DRIVER] {russell_ref.path}: {payload}")
        if args.apply:
            russell_ref.set(payload, merge=True)
    else:
        print("[NOT FOUND] George Russell driver document: skipped")

    if args.apply:
        print("\nUpdates applied to existing documents only. No records were created or deleted.")
    else:
        print("\nReview the proposed values. Re-run with --apply only when you approve them.")


if __name__ == "__main__":
    main()
