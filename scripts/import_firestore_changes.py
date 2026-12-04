#!/usr/bin/env python3
"""Safely merge TrackSide field corrections from the supplied CSV into Firestore.

Dry-run is the default. Pass --apply to write. Conflicting current values are
skipped unless --force is explicitly supplied. Existing documents are merged,
not replaced. The script is intended as a temporary one-time migration utility.
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from typing import Any

ALLOWED_COLLECTIONS = {"drivers", "teams", "circuits"}
MISSING = "<MISSING>"


def parse_csv_value(raw: str) -> Any:
    raw = (raw or "").strip()
    if raw == "":
        raise ValueError("Blank proposed/current value is not allowed")
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        # Allows plain unquoted text too, while quoted strings/numbers/bools
        # are parsed into their corresponding Python scalar types.
        return raw


def canonical_field(raw: str) -> str:
    field = (raw or "").strip()
    # The CSV labels these three optional logo values as "imageUrl (OPTIONAL)".
    return field[:-len(" (OPTIONAL)")].strip() if field.endswith(" (OPTIONAL)") else field


def load_updates(csv_path: Path) -> dict[tuple[str, str], list[dict[str, Any]]]:
    grouped: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    required = {"collection", "document_id", "field", "current_value", "proposed_value"}
    with csv_path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        if not reader.fieldnames or not required.issubset(set(reader.fieldnames)):
            raise ValueError(f"CSV must contain columns: {', '.join(sorted(required))}")
        seen = set()
        for line, row in enumerate(reader, start=2):
            collection = (row.get("collection") or "").strip()
            document_id = (row.get("document_id") or "").strip()
            field = canonical_field(row.get("field") or "")
            if collection not in ALLOWED_COLLECTIONS:
                raise ValueError(f"Line {line}: unsupported collection {collection!r}")
            if not document_id or not field:
                raise ValueError(f"Line {line}: document_id and field must be non-empty")
            key = (collection, document_id, field)
            if key in seen:
                raise ValueError(f"Line {line}: duplicate correction for {collection}/{document_id}.{field}")
            seen.add(key)
            proposed = parse_csv_value(row.get("proposed_value", ""))
            current_raw = (row.get("current_value") or "").strip()
            expected = MISSING if current_raw == MISSING else parse_csv_value(current_raw)
            grouped[(collection, document_id)].append({
                "field": field,
                "expected": expected,
                "proposed": proposed,
                "line": line,
            })
    return grouped


def json_safe(value: Any) -> Any:
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    if isinstance(value, dict):
        return {str(k): json_safe(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [json_safe(v) for v in value]
    # Firestore Timestamp, GeoPoint, DocumentReference and other special types
    # are kept readable in the backup. This backup is for audit/recovery review.
    if hasattr(value, "isoformat"):
        try:
            return value.isoformat()
        except Exception:
            pass
    if hasattr(value, "latitude") and hasattr(value, "longitude"):
        return {"latitude": value.latitude, "longitude": value.longitude}
    return str(value)


def init_firestore(args):
    try:
        import firebase_admin
        from firebase_admin import credentials, firestore
    except ImportError as exc:
        raise RuntimeError(
            "firebase-admin is not installed. Run: pip install firebase-admin"
        ) from exc

    if args.service_account:
        cred = credentials.Certificate(str(args.service_account))
    else:
        cred = credentials.ApplicationDefault()
    options = {"projectId": args.project_id} if args.project_id else None
    app = firebase_admin.initialize_app(cred, options=options)
    return firestore.client(app=app)


def main() -> int:
    default_csv = Path(__file__).resolve().parents[1] / "data" / "trackside_firestore_changes.csv"
    parser = argparse.ArgumentParser(description="Import TrackSide Firestore correction CSV")
    parser.add_argument("--csv", type=Path, default=default_csv, help="Path to the corrections CSV")
    parser.add_argument("--project-id", default="f1-info-87b20", help="Firebase project ID")
    parser.add_argument("--service-account", type=Path, help="Optional service-account JSON path; ADC is used otherwise")
    parser.add_argument("--apply", action="store_true", help="Actually write changes (default is dry-run)")
    parser.add_argument("--force", action="store_true", help="Apply even when current_value in the CSV does not match Firestore")
    parser.add_argument("--backup-dir", type=Path, default=Path("backups"), help="Where to save a pre-write backup")
    args = parser.parse_args()

    if not args.csv.is_file():
        print(f"ERROR: CSV not found: {args.csv}", file=sys.stderr)
        return 2
    try:
        grouped = load_updates(args.csv)
    except Exception as exc:
        print(f"ERROR reading CSV: {exc}", file=sys.stderr)
        return 2

    collection_counts = defaultdict(lambda: {"documents": 0, "fields": 0})
    for (collection, _doc_id), rows in grouped.items():
        collection_counts[collection]["documents"] += 1
        collection_counts[collection]["fields"] += len(rows)

    print(f"CSV: {args.csv}")
    print(f"Target project: {args.project_id or '(ADC default)'}")
    print(f"Documents in patch: {len(grouped)}")
    print(f"Field changes in patch: {sum(len(v) for v in grouped.values())}")
    for collection in sorted(collection_counts):
        stats = collection_counts[collection]
        print(f"  {collection}: {stats['documents']} documents / {stats['fields']} fields")

    if not args.apply:
        print("\nDRY RUN ONLY — no Firebase connection and no Firestore writes were made.")
        print("Run again with --apply to merge these proposed fields into Firestore.")
        print("The importer checks each CSV current_value before writing; conflicts are skipped by default.")
        return 0

    try:
        db = init_firestore(args)
    except Exception as exc:
        print(f"ERROR connecting to Firebase: {exc}", file=sys.stderr)
        return 3

    backup = {
        "created_at": datetime.now().astimezone().isoformat(),
        "project_id": args.project_id,
        "csv": str(args.csv),
        "documents": {},
    }
    writes = []
    already_applied = 0
    conflicts = []

    # Read first, validate expected old values, and prepare a backup before batch writes.
    for (collection, document_id), rows in grouped.items():
        ref = db.collection(collection).document(document_id)
        snapshot = ref.get()
        current_data = snapshot.to_dict() or {}
        field_backup = {}
        accepted = {}
        for item in rows:
            field = item["field"]
            exists = field in current_data
            actual = current_data.get(field)
            field_backup[field] = {"exists": exists, "value": json_safe(actual) if exists else None}

            if exists and actual == item["proposed"]:
                already_applied += 1
                continue

            expected = item["expected"]
            matches = (not exists) if expected == MISSING else (exists and actual == expected)
            if not matches and not args.force:
                conflicts.append({
                    "collection": collection,
                    "document_id": document_id,
                    "field": field,
                    "expected": expected,
                    "actual": json_safe(actual) if exists else MISSING,
                    "proposed": item["proposed"],
                })
                continue
            accepted[field] = item["proposed"]

        backup["documents"][f"{collection}/{document_id}"] = {
            "document_existed": snapshot.exists,
            "fields": field_backup,
        }
        if accepted:
            writes.append((ref, accepted))

    args.backup_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    backup_path = args.backup_dir / f"firestore_corrections_backup_{stamp}.json"
    backup_path.write_text(json.dumps(backup, indent=2, ensure_ascii=False), encoding="utf-8")

    if conflicts:
        conflict_path = args.backup_dir / f"firestore_corrections_conflicts_{stamp}.json"
        conflict_path.write_text(json.dumps(conflicts, indent=2, ensure_ascii=False), encoding="utf-8")
        print(f"\nConflicts skipped: {len(conflicts)} (details: {conflict_path})")

    if not writes:
        print(f"No writes required. Already applied: {already_applied}. Backup: {backup_path}")
        return 0

    try:
        batch = db.batch()
        for ref, updates in writes:
            # merge=True preserves unrelated document fields and creates absent docs.
            batch.set(ref, updates, merge=True)
        batch.commit()
    except Exception as exc:
        print(f"ERROR committing Firestore batch: {exc}", file=sys.stderr)
        print(f"Pre-write backup retained at: {backup_path}", file=sys.stderr)
        return 4

    total_written_fields = sum(len(updates) for _ref, updates in writes)
    print("\nIMPORT COMPLETE")
    print(f"Documents written: {len(writes)}")
    print(f"Fields written: {total_written_fields}")
    print(f"Already at proposed value: {already_applied}")
    print(f"Conflicting fields skipped: {len(conflicts)}")
    print(f"Pre-write backup: {backup_path}")
    if conflicts:
        print("Review the conflict JSON. Re-run with --force only after verifying those differences.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
