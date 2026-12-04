#!/usr/bin/env python3
"""Backfill career fastest-lap counts for existing TrackSide drivers.

Uses the documented Jolpica/Ergast-compatible results filter:
  /ergast/f1/drivers/{driverId}/fastest/1/results.json
Dry-run by default. Use --apply to merge counts into existing Firestore driver docs.
"""
from __future__ import annotations
import argparse
from datetime import datetime, timezone
import sys
import time
from urllib.parse import quote

import requests

API = "https://api.jolpi.ca/ergast/f1"
PROJECT_ID = "f1-info-87b20"


def get_firestore(args):
    try:
        import firebase_admin
        from firebase_admin import credentials, firestore
    except ImportError as exc:
        raise RuntimeError("firebase-admin is not installed in this Python environment") from exc
    if args.service_account:
        cred = credentials.Certificate(str(args.service_account))
    else:
        cred = credentials.ApplicationDefault()
    options = {"projectId": args.project_id} if args.project_id else None
    try:
        app = firebase_admin.get_app()
    except ValueError:
        app = firebase_admin.initialize_app(cred, options=options)
    return firestore.client(app=app)


def fastest_lap_count(driver_id: str, timeout: int) -> tuple[int, str]:
    safe_id = quote(driver_id.strip(), safe="")
    url = f"{API}/drivers/{safe_id}/fastest/1/results.json"
    response = requests.get(
        url,
        params={"limit": 1},
        headers={"User-Agent": "TrackSide-Data-Maintenance/1.0"},
        timeout=timeout,
    )
    response.raise_for_status()
    payload = response.json()
    mrdata = payload.get("MRData") or payload.get("MRData", {})
    total = mrdata.get("total")
    if total is None:
        raise ValueError(f"Jolpica response did not include MRData.total for {driver_id}")
    return int(total), response.url


def main() -> int:
    parser = argparse.ArgumentParser(description="Backfill career fastest-lap counts from Jolpica F1 API")
    parser.add_argument("--project-id", default=PROJECT_ID)
    parser.add_argument("--service-account", help="Optional service-account JSON path; ADC is used by default")
    parser.add_argument("--apply", action="store_true", help="Write counts to Firestore; default is dry-run")
    parser.add_argument("--overwrite", action="store_true", help="Refresh existing numeric fastest_laps values")
    parser.add_argument("--timeout", type=int, default=25)
    args = parser.parse_args()

    if args.apply:
        try:
            db = get_firestore(args)
        except Exception as exc:
            print(f"ERROR connecting to Firestore: {exc}", file=sys.stderr)
            return 2
    else:
        db = None

    # Read driver metadata from Firestore only in apply mode; dry-run can use the CSV/export mapping.
    # To avoid guessing IDs, this script requires an authenticated read even for preview.
    if db is None:
        print("Dry-run requires Firebase read access to retrieve canonical driver_id values.")
        try:
            db = get_firestore(args)
        except Exception as exc:
            print(f"ERROR connecting to Firestore: {exc}", file=sys.stderr)
            return 2

    docs = list(db.collection("drivers").stream())
    if not docs:
        print("No documents found in drivers collection.")
        return 0

    pending = []
    errors = []
    already = 0
    print(f"Project: {args.project_id} | mode: {'APPLY' if args.apply else 'DRY RUN'}")
    for snapshot in docs:
        data = snapshot.to_dict() or {}
        driver_id = str(data.get("driver_id") or "").strip()
        if not driver_id:
            errors.append(f"{snapshot.id}: missing driver_id; skipped")
            continue
        existing = data.get("fastest_laps")
        if existing is not None and not args.overwrite:
            already += 1
            print(f"[KEEP] {snapshot.id:8s} {data.get('name','?')}: existing fastest_laps={existing}")
            continue
        try:
            count, source_url = fastest_lap_count(driver_id, args.timeout)
            pending.append((snapshot.reference, snapshot.id, data.get("name", driver_id), count, source_url))
            print(f"[READY] {snapshot.id:8s} {data.get('name',driver_id)}: {count}")
        except Exception as exc:
            errors.append(f"{snapshot.id} ({driver_id}): {exc}")
            print(f"[ERROR] {snapshot.id}: {exc}")
        time.sleep(0.25)

    if not args.apply:
        print(f"\nDRY RUN: {len(pending)} new counts; {already} existing values kept; {len(errors)} errors.")
        print("No Firestore writes were made. Re-run with --apply after reviewing the values.")
        return 1 if errors else 0

    batch = db.batch()
    for ref, doc_id, name, count, source_url in pending:
        batch.set(ref, {
            "fastest_laps": count,
            "fastest_laps_source": source_url,
            "fastest_laps_verified_at": datetime.now(timezone.utc).isoformat(),
        }, merge=True)
    if pending:
        batch.commit()
    print(f"\nIMPORT COMPLETE: {len(pending)} driver docs updated; {already} preserved; {len(errors)} errors.")
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
