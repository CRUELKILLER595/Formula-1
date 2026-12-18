#!/usr/bin/env python3
"""Replace only the current Isack Hadjar driver_media gallery.

The script downloads reviewed Wikimedia Commons files, backs up the existing
Isack gallery assets and local audit CSVs, then updates only the galleryImages
and updatedAt fields of driver_media/current-isack-hadjar.
It deliberately does not change profileImage, drivers.imageurl, driver stats,
or ELO data.
"""

from __future__ import annotations

import argparse
import csv
import json
import shutil
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT_DIR = Path(__file__).resolve().parents[2]
BACKEND_DIR = ROOT_DIR / "backend"
MANIFEST_PATH = ROOT_DIR / "data" / "isack_hadjar_gallery_replacements.json"
TARGET_DIR = ROOT_DIR / "frontend" / "public" / "driver-images" / "current" / "isack-hadjar"
BACKUP_ROOT = ROOT_DIR / "data" / "driver_image_repair_backups"

USER_AGENT = "TrackSide/1.0 (Isack Hadjar gallery maintenance; Wikimedia Commons media reuse)"
MAX_DOWNLOAD_BYTES = 60 * 1024 * 1024


def utc_stamp() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def load_manifest() -> dict[str, Any]:
    if not MANIFEST_PATH.is_file():
        raise FileNotFoundError(f"Replacement manifest not found: {MANIFEST_PATH}")
    data = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    images = data.get("images")
    if data.get("documentId") != "current-isack-hadjar" or not isinstance(images, list) or len(images) != 5:
        raise ValueError("Manifest must target current-isack-hadjar and contain exactly five gallery images.")
    expected_orders = [1, 2, 3, 4, 5]
    if [item.get("order") for item in images] != expected_orders:
        raise ValueError("Gallery entries must be ordered 1 through 5.")
    return data


def print_plan(manifest: dict[str, Any]) -> None:
    print("Isack Hadjar gallery patch — DRY RUN")
    print(f"Firestore document: driver_media/{manifest['documentId']}")
    print(f"Static directory: {TARGET_DIR.relative_to(ROOT_DIR).as_posix()}")
    print("Only galleryImages and updatedAt will be written to Firestore.")
    print("profileImage, drivers.imageurl, driver statistics and ELO will not be changed.\n")
    for item in manifest["images"]:
        print(
            f"{item['role']}: {item['commonsTitle']}\n"
            f"  caption: {item['caption']}\n"
            f"  attribution/licence: {item['attribution']} — {item['license']}\n"
            f"  destination: {(TARGET_DIR / item['fileName']).relative_to(ROOT_DIR).as_posix()}\n"
            f"  source: {item['sourceUrl']}\n"
        )
    print("No files or Firestore records were changed.")


def get_firestore_document():
    # Reuse the project's existing Firebase/Firestore initialization.
    sys.path.insert(0, str(BACKEND_DIR))
    try:
        from app import db  # type: ignore
    except Exception as exc:
        raise RuntimeError(
            "Could not import 'db' from backend/app.py. Run this script from the project copy "
            "that contains the existing backend/app.py and Firebase configuration."
        ) from exc

    if db is None or not hasattr(db, "collection"):
        raise RuntimeError("backend/app.py did not expose a usable Firestore client named 'db'.")

    doc_ref = db.collection("driver_media").document("current-isack-hadjar")
    snapshot = doc_ref.get()
    if not snapshot.exists:
        raise RuntimeError("Firestore document driver_media/current-isack-hadjar does not exist; refusing to create it.")
    existing = snapshot.to_dict() or {}
    if existing.get("scope") not in (None, "current"):
        raise RuntimeError(f"Unexpected scope in Isack Hadjar document: {existing.get('scope')!r}")
    if existing.get("driverSlug") not in (None, "isack-hadjar"):
        raise RuntimeError(f"Unexpected driverSlug in Isack Hadjar document: {existing.get('driverSlug')!r}")
    return doc_ref, existing


def download_image(item: dict[str, Any], destination: Path, retries: int = 5) -> None:
    request = urllib.request.Request(
        item["downloadUrl"],
        headers={
            "User-Agent": USER_AGENT,
            "Accept": "image/avif,image/webp,image/apng,image/svg+xml,image/*,*/*;q=0.8",
        },
    )
    last_error: Exception | None = None
    for attempt in range(1, retries + 1):
        try:
            with urllib.request.urlopen(request, timeout=75) as response:
                content_type = (response.headers.get("Content-Type") or "").split(";")[0].strip().lower()
                payload = response.read(MAX_DOWNLOAD_BYTES + 1)
                if len(payload) > MAX_DOWNLOAD_BYTES:
                    raise RuntimeError(f"Download exceeded {MAX_DOWNLOAD_BYTES} bytes: {item['commonsTitle']}")
                if len(payload) < 10:
                    raise RuntimeError(f"Downloaded file is unexpectedly small: {item['commonsTitle']}")
                if item["mimeType"] == "image/png":
                    valid_signature = payload.startswith(b"\x89PNG\r\n\x1a\n")
                else:
                    valid_signature = payload.startswith(b"\xff\xd8\xff")
                if not valid_signature:
                    raise RuntimeError(
                        f"Downloaded content is not the expected {item['mimeType']} image "
                        f"(server Content-Type: {content_type or 'unknown'}): {item['commonsTitle']}"
                    )
                if content_type and not content_type.startswith("image/"):
                    raise RuntimeError(f"Unexpected Content-Type {content_type!r}: {item['commonsTitle']}")
                destination.write_bytes(payload)
                print(f"[DOWNLOAD] {item['fileName']} — {len(payload):,} bytes")
                return
        except urllib.error.HTTPError as exc:
            last_error = exc
            if exc.code not in (429, 500, 502, 503, 504) or attempt == retries:
                break
            retry_after = exc.headers.get("Retry-After") if exc.headers else None
            try:
                pause = float(retry_after) if retry_after else min(3 * (2 ** (attempt - 1)), 30)
            except ValueError:
                pause = min(3 * (2 ** (attempt - 1)), 30)
            print(f"[RETRY] HTTP {exc.code}; waiting {pause:g}s (attempt {attempt}/{retries})")
            time.sleep(pause)
        except Exception as exc:
            last_error = exc
            break
    raise RuntimeError(f"Could not download {item['commonsTitle']}: {last_error}")


def make_gallery_records(manifest: dict[str, Any]) -> list[dict[str, Any]]:
    records = []
    for item in manifest["images"]:
        records.append({
            "attribution": item["attribution"],
            "caption": item["caption"],
            "commonsTitle": item["commonsTitle"],
            "driverName": "Isack Hadjar",
            "fileName": item["fileName"],
            "license": item["license"],
            "licenseUrl": item["licenseUrl"],
            "mimeType": item["mimeType"],
            "order": item["order"],
            "role": item["role"],
            "scope": "current",
            "slug": "isack-hadjar",
            "sourceUrl": item["sourceUrl"],
            "url": f"/driver-images/current/isack-hadjar/{item['fileName']}",
        })
    return records


def update_audit_csvs(manifest: dict[str, Any], backup_dir: Path) -> None:
    by_order = {item["order"]: item for item in manifest["images"]}
    targets = [
        (
            ROOT_DIR / "data" / "driver_media_upload_manifest.csv",
            {
                "Query": "caption",
                "Selected Image URL": "downloadUrl",
                "Attribution": "attribution",
                "License": "license",
                "Source URL": "sourceUrl",
                "License URL": "licenseUrl",
                "Caption": "caption",
            },
        ),
        (
            ROOT_DIR / "data" / "driver_image_download_report.csv",
            {
                "Query": "caption",
                "Commons File": "commonsTitle",
                "Source URL": "sourceUrl",
                "Local URL": "url",
                "Attribution": "attribution",
                "License": "license",
                "License URL": "licenseUrl",
                "Description": "caption",
                "Matched Query": "caption",
            },
        ),
    ]

    for csv_path, mapping in targets:
        if not csv_path.is_file():
            print(f"[SKIP] Optional audit CSV not found: {csv_path.relative_to(ROOT_DIR).as_posix()}")
            continue
        backup_dir.mkdir(parents=True, exist_ok=True)
        shutil.copy2(csv_path, backup_dir / csv_path.name)
        with csv_path.open("r", newline="", encoding="utf-8-sig") as handle:
            reader = csv.DictReader(handle)
            fieldnames = reader.fieldnames or []
            rows = list(reader)
        changed = 0
        for row in rows:
            if row.get("Driver Slug") != "isack-hadjar":
                continue
            slot = row.get("Image Slot", "")
            if not slot.startswith("gallery-"):
                continue
            try:
                order = int(slot.split("-", 1)[1])
            except (ValueError, IndexError):
                continue
            item = by_order.get(order)
            if not item:
                continue
            for column, key in mapping.items():
                if column in fieldnames:
                    row[column] = item[key]
            if "Local Image Path" in fieldnames:
                row["Local Image Path"] = f"frontend/public/driver-images/current/isack-hadjar/{item['fileName']}"
            if "Local File" in fieldnames:
                row["Local File"] = f"frontend/public/driver-images/current/isack-hadjar/{item['fileName']}"
            if "Status" in fieldnames:
                row["Status"] = "REPLACED - VERIFIED"
            if "Error" in fieldnames:
                row["Error"] = ""
            changed += 1
        if changed:
            with csv_path.open("w", newline="", encoding="utf-8-sig") as handle:
                writer = csv.DictWriter(handle, fieldnames=fieldnames)
                writer.writeheader()
                writer.writerows(rows)
        print(f"[AUDIT] Updated {changed} Isack Hadjar gallery rows in {csv_path.name}")


def apply_patch(manifest: dict[str, Any], delay: float) -> None:
    doc_ref, existing_doc = get_firestore_document()
    print("[FIRESTORE] Found current-isack-hadjar; profileImage will be preserved.")

    TARGET_DIR.mkdir(parents=True, exist_ok=True)
    backup_dir = BACKUP_ROOT / f"isack-hadjar-gallery-{utc_stamp()}"
    backup_dir.mkdir(parents=True, exist_ok=True)
    (backup_dir / "firestore_document_before.json").write_text(
        json.dumps(existing_doc, indent=2, ensure_ascii=False, default=str),
        encoding="utf-8",
    )

    # Preserve existing gallery assets before any overwrite.
    for old_file in TARGET_DIR.glob("gallery-*"):
        if old_file.is_file():
            shutil.copy2(old_file, backup_dir / old_file.name)
    print(f"[BACKUP] Existing Isack Hadjar gallery files: {backup_dir.relative_to(ROOT_DIR).as_posix()}")

    staging_dir = TARGET_DIR / f".staging-{utc_stamp()}"
    staging_dir.mkdir(parents=True, exist_ok=False)
    installed_files: list[Path] = []
    try:
        for index, item in enumerate(manifest["images"]):
            staged_path = staging_dir / item["fileName"]
            download_image(item, staged_path)
            if index < len(manifest["images"]) - 1 and delay > 0:
                time.sleep(delay)

        # Install only the five manifest destinations. Existing files are backed up above.
        for item in manifest["images"]:
            staged_path = staging_dir / item["fileName"]
            final_path = TARGET_DIR / item["fileName"]
            shutil.copy2(staged_path, final_path)
            installed_files.append(final_path)

        records = make_gallery_records(manifest)
        update_time = datetime.now(timezone.utc).isoformat()
        # Partial update preserves profileImage, schemaVersion, scope and any unrelated fields.
        doc_ref.update({"galleryImages": records, "updatedAt": update_time})
        print("[FIRESTORE] Updated galleryImages on driver_media/current-isack-hadjar.")
        print(f"[SUCCESS] Installed {len(installed_files)} unique Isack Hadjar gallery images.")
    except Exception:
        # Restore every overwritten asset if any download/install/Firestore step fails.
        for destination in installed_files:
            saved = backup_dir / destination.name
            if saved.exists():
                shutil.copy2(saved, destination)
            elif destination.exists():
                destination.unlink()
        raise
    finally:
        shutil.rmtree(staging_dir, ignore_errors=True)

    try:
        update_audit_csvs(manifest, backup_dir)
    except Exception as exc:
        print(f"[WARNING] Firestore gallery is updated, but an optional audit CSV could not be refreshed: {exc}")
    print("[SAFEGUARD] profileImage, drivers.imageurl, driver statistics and ELO were not changed.")
    print(f"[BACKUP] {backup_dir.relative_to(ROOT_DIR).as_posix()}")


def main() -> int:
    parser = argparse.ArgumentParser(description="Targeted Isack Hadjar driver gallery repair")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--dry-run", action="store_true", help="Show changes without downloading or writing")
    mode.add_argument("--apply", action="store_true", help="Download images and update the current Isack Hadjar gallery")
    parser.add_argument("--delay", type=float, default=2.0, help="Seconds between Commons downloads (default: 2.0)")
    args = parser.parse_args()

    try:
        manifest = load_manifest()
        if args.dry_run:
            print_plan(manifest)
        else:
            apply_patch(manifest, max(0.0, args.delay))
        return 0
    except Exception as exc:
        print(f"[ERROR] {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
