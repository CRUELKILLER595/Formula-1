#!/usr/bin/env python3
"""Read-only recursive Firestore export to JSON for TrackSide data review.

Uses Firebase Application Default Credentials. No Firestore writes/deletes.
Sensitive-looking field names are redacted by default.
"""
from __future__ import annotations

import argparse
import base64
import json
import os
import re
import sys
from collections import defaultdict
from datetime import date, datetime, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any

import firebase_admin
from firebase_admin import credentials, firestore

SENSITIVE_KEY_PARTS = (
    "password", "passwd", "secret", "token", "api_key", "apikey",
    "private_key", "credential", "authorization", "refresh_token",
    "access_token", "client_secret", "session_cookie",
)
SENSITIVE_COLLECTIONS = {
    "users_private", "private_users", "sessions", "api_keys", "secrets",
    "credentials", "auth_tokens", "user_sessions",
}


def safe_value(value: Any, key: str | None = None) -> Any:
    if key and any(part in key.lower() for part in SENSITIVE_KEY_PARTS):
        return "[REDACTED]"

    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    if isinstance(value, (datetime, date)):
        if isinstance(value, datetime) and value.tzinfo is None:
            value = value.replace(tzinfo=timezone.utc)
        return value.isoformat()
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, bytes):
        return {"__type__": "bytes_base64", "value": base64.b64encode(value).decode("ascii")}
    if isinstance(value, dict):
        return {str(k): safe_value(v, str(k)) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [safe_value(v) for v in value]

    # Firestore DocumentReference
    if value.__class__.__name__ == "DocumentReference" and hasattr(value, "path"):
        return {"__type__": "document_reference", "path": value.path}

    # Firestore GeoPoint
    if value.__class__.__name__ == "GeoPoint" and hasattr(value, "latitude"):
        return {
            "__type__": "geopoint",
            "latitude": value.latitude,
            "longitude": value.longitude,
        }

    # Preserve an intelligible representation for uncommon SDK types.
    return str(value)


def should_skip_collection(collection_id: str, include_private: bool) -> bool:
    return not include_private and collection_id.lower() in SENSITIVE_COLLECTIONS


def export_collection(collection_ref, output_docs, counts, skipped, include_private, parent_path=""):
    collection_id = collection_ref.id
    # CollectionReference in google-cloud-firestore does not expose a public
    # .path property. Build the full path from the known parent document path.
    collection_path = f"{parent_path}/{collection_id}" if parent_path else collection_id
    if should_skip_collection(collection_id, include_private):
        skipped.append(collection_path)
        return

    for snapshot in collection_ref.stream():
        doc_path = snapshot.reference.path
        output_docs.append({
            "path": doc_path,
            "collection_path": collection_path,
            "document_id": snapshot.id,
            "data": safe_value(snapshot.to_dict() or {}),
        })
        counts[collection_path] += 1

        # Export nested subcollections recursively as well.
        try:
            child_collections = snapshot.reference.collections()
            for child_collection in child_collections:
                export_collection(
                    child_collection, output_docs, counts, skipped,
                    include_private, parent_path=doc_path
                )
        except Exception as exc:
            print(f"[WARN] Could not enumerate subcollections under {doc_path}: {exc}", file=sys.stderr)


def main() -> int:
    parser = argparse.ArgumentParser(description="Export Firestore to a sanitized JSON file (read-only).")
    parser.add_argument("--project-id", default=os.getenv("GOOGLE_CLOUD_PROJECT", "f1-info-87b20"))
    parser.add_argument("--output-dir", default="exports")
    parser.add_argument("--include-private-collections", action="store_true",
                        help="Include collections named users_private, sessions, api_keys, etc.")
    args = parser.parse_args()

    if not args.project_id:
        parser.error("A project ID is required. Use --project-id.")

    # TrackSide backend deployments have also used FIREBASE_CREDENTIALS.
    # Map it to the standard Google ADC variable when the latter is unset.
    adc_path = os.getenv("GOOGLE_APPLICATION_CREDENTIALS") or os.getenv("FIREBASE_CREDENTIALS")
    if adc_path and not os.getenv("GOOGLE_APPLICATION_CREDENTIALS"):
        os.environ["GOOGLE_APPLICATION_CREDENTIALS"] = adc_path

    try:
        app = firebase_admin.get_app()
    except ValueError:
        firebase_admin.initialize_app(credentials.ApplicationDefault(), {"projectId": args.project_id})

    db = firestore.client()
    print(f"TrackSide Firestore export (READ ONLY)\nProject: {args.project_id}")
    print("Sensitive-looking fields will be redacted. No documents will be changed or deleted.")

    documents = []
    collection_counts = defaultdict(int)
    skipped_collections = []
    for collection_ref in db.collections():
        export_collection(
            collection_ref, documents, collection_counts, skipped_collections,
            args.include_private_collections
        )
        print(f"[DONE] {collection_ref.id}")

    output_dir = Path(args.output_dir).resolve()
    output_dir.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S_UTC")
    output_path = output_dir / f"trackside_firestore_export_{timestamp}.json"

    payload = {
        "_metadata": {
            "project_id": args.project_id,
            "exported_at_utc": datetime.now(timezone.utc).isoformat(),
            "read_only": True,
            "document_count": len(documents),
            "collection_document_counts": dict(sorted(collection_counts.items())),
            "skipped_private_collections": skipped_collections,
            "sensitive_fields_redacted": True,
            "includes_nested_subcollections": True,
            "format": "TrackSide recursive JSON export v1",
        },
        "documents": documents,
    }

    with output_path.open("w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)

    size_mb = output_path.stat().st_size / (1024 * 1024)
    print("\nEXPORT COMPLETE")
    print(f"Documents exported: {len(documents)}")
    print(f"Output: {output_path}")
    print(f"Size: {size_mb:.2f} MB")
    print("\nBefore sharing, review collection names and ensure no personal/private information is included.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
