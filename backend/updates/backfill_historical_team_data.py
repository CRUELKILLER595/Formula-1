"""Backfill season-aware team history into two derived Firestore collections.

Default mode is read-only. Add --apply to write `driver_team_history` and
`constructor_season_history`. Existing source collections are never changed.
"""

from __future__ import annotations

import argparse
import json
from collections import Counter
from datetime import date
from pathlib import Path
from typing import Any

from services.historical_team_history import build_historical_team_data

BATCH_LIMIT = 450
TARGET_COLLECTIONS = (
    "driver_team_history",
    "constructor_season_history",
)


def load_export_races(path: str) -> list[dict[str, Any]]:
    export_path = Path(path).expanduser().resolve()
    if not export_path.is_file():
        raise FileNotFoundError(f"Firestore export not found: {export_path}")

    with export_path.open("r", encoding="utf-8") as handle:
        export = json.load(handle)

    race_collection = export.get("race_results", {}) if isinstance(export, dict) else {}
    if isinstance(race_collection, dict):
        return [
            {**(payload or {}), "_document_id": str(document_id)}
            for document_id, payload in race_collection.items()
            if isinstance(payload, dict)
        ]
    if isinstance(race_collection, list):
        return [row for row in race_collection if isinstance(row, dict)]
    raise ValueError("The export must contain a race_results object or array.")


def load_live_races() -> list[dict[str, Any]]:
    # Import Firebase only for the live Firestore mode. Offline export preview
    # and the pure unit tests do not need Firebase credentials installed.
    from services.firestore_services import db

    races: list[dict[str, Any]] = []
    for snapshot in db.collection("race_results").stream():
        payload = snapshot.to_dict() or {}
        payload["_document_id"] = snapshot.id
        races.append(payload)
    return races


def write_derived_collection(collection_name: str, documents: dict[str, dict[str, Any]]) -> int:
    from services.firestore_services import db

    if not documents:
        print(f"{collection_name}: no documents; nothing written.")
        return 0

    collection = db.collection(collection_name)
    batch = db.batch()
    pending = 0
    written = 0

    for document_id, payload in sorted(documents.items()):
        # These collections are fully derived from race_results. Replace each
        # generated document so a corrected source race also corrects its
        # stints, while leaving all source and unrelated documents untouched.
        batch.set(collection.document(document_id), payload, merge=False)
        pending += 1
        written += 1

        if pending >= BATCH_LIMIT:
            batch.commit()
            batch = db.batch()
            pending = 0

    if pending:
        batch.commit()

    return written


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Build historical driver/team affiliations from TrackSide race_results."
    )
    parser.add_argument("--start-year", type=int, default=2018)
    parser.add_argument("--end-year", type=int, default=date.today().year)
    parser.add_argument(
        "--input-json",
        help="Use a local Firestore export for an offline preview (cannot be combined with --apply).",
    )
    parser.add_argument(
        "--apply",
        action="store_true",
        help="Write the two derived collections. Default is a read-only preview.",
    )
    args = parser.parse_args()

    if args.start_year < 1950 or args.end_year < args.start_year:
        parser.error("Use a start year >= 1950 and an end year >= start year.")
    if args.input_json and args.apply:
        parser.error("--input-json is preview-only. Use live Firestore input with --apply.")

    print("TrackSide historical team data backfill")
    print("MODE:", "APPLY" if args.apply else "DRY RUN (no Firestore writes)")
    print(f"Season range: {args.start_year}-{args.end_year}")

    races = load_export_races(args.input_json) if args.input_json else load_live_races()
    driver_docs, constructor_docs = build_historical_team_data(
        races,
        start_year=args.start_year,
        end_year=args.end_year,
    )

    if not driver_docs or not constructor_docs:
        print("No usable driver/constructor history was found in race_results.")
        print("No Firestore writes were performed.")
        return 1

    driver_years = Counter(doc["year"] for doc in driver_docs.values())
    constructor_years = Counter(doc["year"] for doc in constructor_docs.values())
    print(f"Race documents read: {len(races)}")
    print(f"Driver-season documents: {len(driver_docs)}")
    print(f"Constructor-season documents: {len(constructor_docs)}")
    print("Driver-season coverage:", dict(sorted(driver_years.items())))
    print("Constructor-season coverage:", dict(sorted(constructor_years.items())))

    # A useful sanity check for the exact regression reported in Trackside.
    for sample_id in ("2021_hamilton", "2025_hamilton"):
        sample = driver_docs.get(sample_id)
        if sample:
            print(
                f"CHECK {sample_id}: {sample.get('team')} "
                f"({sample.get('races_recorded')} race entries)"
            )

    if not args.apply:
        print("Preview only. No Firestore collections were changed.")
        print("Review the season counts and sample affiliations, then rerun with --apply.")
        return 0

    written_drivers = write_derived_collection("driver_team_history", driver_docs)
    written_constructors = write_derived_collection(
        "constructor_season_history",
        constructor_docs,
    )
    print(
        "Backfill complete: "
        f"{written_drivers} driver-season records and "
        f"{written_constructors} constructor-season records written."
    )
    print("Source collections were not modified; no documents were deleted.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
