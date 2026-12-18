from __future__ import annotations

import argparse
import csv
import json
import mimetypes
import shutil
import sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parents[2]
BACKEND_DIR = ROOT / "backend"
DATA_DIR = ROOT / "data"

MANIFEST = DATA_DIR / "driver_media_upload_manifest.csv"
IMAGE_ROOT = (ROOT / "frontend" / "public" / "driver-images").resolve()

EXPECTED_DRIVERS = 48
EXPECTED_RECORDS = 288
EXPECTED_SLOTS = {
    "profile",
    "gallery-1",
    "gallery-2",
    "gallery-3",
    "gallery-4",
    "gallery-5",
}

REQUIRED_FIELDS = [
    "Media Scope",
    "Driver",
    "Driver Slug",
    "Image Slot",
    "Local Image Path",
    "Source URL",
    "Attribution",
    "License",
    "License URL",
]


def load_manifest():
    with MANIFEST.open(encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)

        if not reader.fieldnames:
            raise ValueError("Manifest has no CSV header.")

        missing_columns = set(REQUIRED_FIELDS) - set(reader.fieldnames)
        if missing_columns:
            raise ValueError(
                f"Manifest missing columns: {sorted(missing_columns)}"
            )

        return list(reader)


def resolve_image(row):
    path = Path(row["Local Image Path"])

    if not path.is_absolute():
        path = MANIFEST.parent / path

    path = path.resolve()

    try:
        relative = path.relative_to(IMAGE_ROOT)
    except ValueError:
        raise ValueError(
            f"Image is outside driver-images directory: {path}"
        )

    if not path.is_file() or path.stat().st_size == 0:
        raise FileNotFoundError(
            f"Missing or empty image: {path}"
        )

    url = "/driver-images/" + relative.as_posix()
    mime_type, _ = mimetypes.guess_type(path.name)

    if mime_type not in {"image/jpeg", "image/png", "image/webp"}:
        raise ValueError(
            f"Unsupported image type for {path}: {mime_type}"
        )

    return path, url, mime_type



def build_entry(row, source):
    scope = row["Media Scope"].strip().lower()
    slug = row["Driver Slug"].strip().lower()
    driver_name = row["Driver"].strip()
    slot = row["Image Slot"].strip().lower()

    path, url, mime_type = resolve_image(row)

    # Use the actual Wikimedia file title, never the search prompt.
    raw_title = (
        source.get("Commons File", "").strip()
        or source.get("Source Title", "").strip()
    )

    if raw_title.lower().startswith("file:"):
        raw_title = raw_title[5:]

    if not raw_title:
        parsed = urlsplit(row["Source URL"].strip())
        raw_title = unquote(parsed.path.rsplit("/", 1)[-1])

        if raw_title.lower().startswith("file:"):
            raw_title = raw_title[5:]

    if not raw_title:
        raise ValueError(
            f"Could not determine actual image title: {scope}/{slug}/{slot}"
        )

    commons_title = "File:" + raw_title.replace("_", " ")

    order = 0 if slot == "profile" else int(slot.split("-")[1])

    caption = (
        row.get("Caption", "").strip()
        or source.get("Description", "").strip()
    )

    provider = (
        row.get("Source Provider", "").strip()
        or source.get("Source Provider", "").strip()
    )

    if not provider and "commons.wikimedia.org" in row["Source URL"].lower():
        provider = "Wikimedia Commons"

    entry = {
        "url": url,
        "caption": caption,
        "commonsTitle": commons_title,
        "attribution": row["Attribution"].strip(),
        "sourceUrl": row["Source URL"].strip(),
        "license": row["License"].strip(),
        "licenseUrl": row["License URL"].strip(),
        "role": slot,
        "order": order,
        "fileName": path.name,
        "mimeType": mime_type,
        "driverName": driver_name,
        "scope": scope,
        "slug": slug,
    }

    if provider:
        entry["provider"] = provider
      

    return entry


def prepare_documents():
    rows = load_manifest()

    if len(rows) != EXPECTED_RECORDS:
        raise ValueError(
            f"Expected {EXPECTED_RECORDS} rows; found {len(rows)}."
        )

    report_path = DATA_DIR / "driver_image_download_report.csv"

    with report_path.open(encoding="utf-8-sig", newline="") as f:
        reports = list(csv.DictReader(f))

    def identity(row):
        return (
            row.get("Media Scope", "").strip().lower(),
            row.get("Driver Slug", "").strip().lower(),
            row.get("Image Slot", "").strip().lower(),
        )

    report_index = defaultdict(list)

    for report in reports:
        report_index[identity(report)].append(report)

    grouped = defaultdict(list)
    seen = set()

    for row in rows:
        scope, slug, slot = identity(row)
        name = row.get("Driver", "").strip()

        if scope not in {"current", "legacy"}:
            raise ValueError(f"Invalid media scope: {scope}")

        if not slug or not name or slot not in EXPECTED_SLOTS:
            raise ValueError(f"Invalid manifest identity: {scope}/{slug}/{slot}")

        key = (scope, slug, slot)

        if key in seen:
            raise ValueError(f"Duplicate manifest slot: {key}")

        seen.add(key)

        matches = report_index.get(key, [])

        if len(matches) != 1:
            raise ValueError(
                f"Expected one download report record for {key}; "
                f"found {len(matches)}."
            )

        source = matches[0]

        # Confirm that both CSV files reference the same physical image.
        if source.get("Local File", "").strip():
            report_file = Path(source["Local File"])

            if not report_file.is_absolute():
                report_file = ROOT / report_file

            manifest_file = Path(row["Local Image Path"])

            if not manifest_file.is_absolute():
                manifest_file = MANIFEST.parent / manifest_file

            if report_file.resolve() != manifest_file.resolve():
                raise ValueError(
                    f"Image path mismatch for {key}: "
                    f"{report_file} != {manifest_file}"
                )

        for field in [
            "Source URL", "Attribution", "License", "License URL"
        ]:
            if not row.get(field, "").strip():
                raise ValueError(f"Missing {field}: {key}")

        entry = build_entry(row, source)

        grouped[(scope, slug)].append({
            "driverName": name,
            "slot": slot,
            "entry": entry,
        })

    if len(grouped) != EXPECTED_DRIVERS:
        raise ValueError(
            f"Expected {EXPECTED_DRIVERS} drivers; found {len(grouped)}."
        )

    documents = {}

    for (scope, slug), items in sorted(grouped.items()):
        names = {item["driverName"] for item in items}
        slots = {item["slot"] for item in items}

        if len(names) != 1:
            raise ValueError(f"Inconsistent driver names: {scope}/{slug}")

        if slots != EXPECTED_SLOTS or len(items) != 6:
            raise ValueError(
                f"Incomplete six-image set: {scope}/{slug}"
            )

        profile = next(
            item["entry"] for item in items
            if item["slot"] == "profile"
        )

        gallery = sorted(
            [
                item["entry"] for item in items
                if item["slot"].startswith("gallery-")
            ],
            key=lambda item: item["order"]
        )

        document_id = f"{scope}-{slug}"

        documents[document_id] = {
            "driverName": next(iter(names)),
            "scope": scope,
            "driverSlug": slug,
            "profileImage": profile,
            "galleryImages": gallery,
            "imageHost": "local-static",
            "schemaVersion": 3,
            "updatedAt": datetime.now(timezone.utc).isoformat(),
        }

    return documents



def json_safe(value):
    if isinstance(value, dict):
        return {str(k): json_safe(v) for k, v in value.items()}

    if isinstance(value, (list, tuple)):
        return [json_safe(v) for v in value]

    if isinstance(value, datetime):
        return value.isoformat()

    if value is None or isinstance(value, (str, int, float, bool)):
        return value

    return str(value)


def get_firestore_client():
    from dotenv import load_dotenv

    load_dotenv(ROOT / ".env", override=False)
    load_dotenv(BACKEND_DIR / ".env", override=False)

    sys.path.insert(0, str(BACKEND_DIR))

    from services.firestore_services import db
    return db


def main():
    parser = argparse.ArgumentParser(
        description="Synchronize the validated driver image manifest to Firestore."
    )
    parser.add_argument(
        "--apply",
        action="store_true",
        help="Write the validated 48 driver media documents to Firestore."
    )
    args = parser.parse_args()

    print("========== DRIVER MEDIA MANIFEST SYNC ==========")

    documents = prepare_documents()
    db = get_firestore_client()

    snapshots = {}
    existing_count = 0
    missing_count = 0
    changed_count = 0

    for document_id, payload in documents.items():
        ref = db.collection("driver_media").document(document_id)
        snapshot = ref.get()
        snapshots[document_id] = snapshot

        if snapshot.exists:
            existing_count += 1
            before = snapshot.to_dict() or {}

            old_profile = (before.get("profileImage") or {}).get("url")
            new_profile = payload["profileImage"]["url"]

            old_gallery = {
                item.get("role"): item.get("url")
                for item in before.get("galleryImages", [])
                if isinstance(item, dict)
            }
            new_gallery = {
                item["role"]: item["url"]
                for item in payload["galleryImages"]
            }

            if (
                old_profile != new_profile
                or old_gallery != new_gallery
            ):
                changed_count += 1

        else:
            missing_count += 1
            changed_count += 1

    print("Manifest records validated:", EXPECTED_RECORDS)
    print("Driver documents prepared:", len(documents))
    print("Existing Firestore documents:", existing_count)
    print("Missing Firestore documents:", missing_count)
    print("Documents requiring synchronization:", changed_count)

    print("\n========== PER-DRIVER SUMMARY ==========")

    for document_id, payload in documents.items():
        snapshot = snapshots[document_id]
        status = "EXISTS" if snapshot.exists else "NEW"
        print(
            f"{status} | {document_id} | "
            f"profile + {len(payload['galleryImages'])} gallery images"
        )

    if not args.apply:
        print("\nDRY RUN ONLY. Firestore was not modified.")
        print("Image files were not modified.")
        print("To synchronize, rerun with --apply.")
        return 0

    # Snapshot every affected document before making any writes.
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    backup_dir = DATA_DIR / "driver_media_firestore_backups" / timestamp
    backup_dir.mkdir(parents=True, exist_ok=False)

    before_data = {
        document_id: {
            "exists": snapshots[document_id].exists,
            "dataBeforeApply": json_safe(
                snapshots[document_id].to_dict()
                if snapshots[document_id].exists else None
            ),
        }
        for document_id in documents
    }

    shutil.copy2(
        MANIFEST,
        backup_dir / "driver_media_upload_manifest.csv"
    )

    backup_file = backup_dir / "FIRESTORE_BEFORE.json"
    backup_file.write_text(
        json.dumps(before_data, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )

    print("\nBackup created:", backup_dir)

    # Firestore batch update: 48 documents, preserving unrelated fields.
    batch = db.batch()

    for document_id, payload in documents.items():
        ref = db.collection("driver_media").document(document_id)
        batch.set(ref, payload, merge=True)

    batch.commit()

    print("Firestore batch committed.")

    # Verify the fields written for all 48 documents.
    failed = []

    for document_id, expected in documents.items():
        actual = (
            db.collection("driver_media")
            .document(document_id)
            .get()
        )

        if not actual.exists:
            failed.append(f"{document_id}: document missing after write")
            continue

        data = actual.to_dict() or {}

        if (data.get("profileImage") or {}).get("url") != (
            expected["profileImage"]["url"]
        ):
            failed.append(f"{document_id}: profile URL mismatch")

        actual_gallery = {
            item.get("role"): item.get("url")
            for item in data.get("galleryImages", [])
            if isinstance(item, dict)
        }

        expected_gallery = {
            item["role"]: item["url"]
            for item in expected["galleryImages"]
        }

        if actual_gallery != expected_gallery:
            failed.append(f"{document_id}: gallery URL mismatch")

    print("\n========== POST-WRITE VERIFICATION ==========")
    print("Documents checked:", len(documents))
    print("Verification failures:", len(failed))

    for failure in failed:
        print("ERROR:", failure)

    if failed:
        raise RuntimeError(
            "Firestore verification failed. Inspect backup before retrying."
        )

    print("\nSUCCESS: All 48 driver media documents synchronized.")
    print("All 288 image files were left untouched.")
    print("Driver statistics and ELO collections were not modified.")
    print("Backup:", backup_dir)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
