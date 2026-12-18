#!/usr/bin/env python3
"""Import the 16 user-supplied legacy driver portraits into TrackSide.

Workflow:
  1. prepare --source <zip-or-folder>
       - validates the exact 16 WebP files
       - copies them to a separate staging folder
       - writes a review CSV and HTML contact sheet
       - does not modify live assets, manifest, report, or Firestore

  2. apply (dry-run)
       - validates the plan and all 16 existing Firestore documents
       - prints the exact profile-only update plan
       - does not write anything

  3. apply --apply --confirm-rights
       - requires explicit rights confirmation
       - backs up prior profile assets, manifest, report and Firestore records
       - copies each WebP to frontend/public/driver-images/legacy/<slug>/profile.webp
       - updates only profileImage + updatedAt in the 16 driver_media documents
       - updates the corresponding profile rows in the media manifest/report
       - preserves all galleryImages and unrelated driver data

The archive supplied no source/author/licence documents. Default plan metadata
therefore records that the photos were user-supplied and that licence details
were not supplied. Do not publish these images unless you have permission to use
all of them. The --confirm-rights flag is an explicit operator assertion.
"""
from __future__ import annotations

import argparse
import csv
import html
import json
import os
import re
import shutil
import sys
import zipfile
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
BACKEND_DIR = ROOT / "backend"
WORK_DIR = ROOT / "data" / "legacy_profile_import"
STAGING_DIR = WORK_DIR / "staging"
PLAN_CSV = WORK_DIR / "portrait_import_plan.csv"
REVIEW_HTML = WORK_DIR / "review_portraits.html"
MANIFEST = ROOT / "data" / "driver_media_upload_manifest.csv"
DOWNLOAD_REPORT = ROOT / "data" / "driver_image_download_report.csv"
PUBLIC_DIR = ROOT / "frontend" / "public"

PLAN_FIELDS = [
    "Driver", "Slug", "Archive Filename", "Staged File", "Use",
    "Attribution", "License", "License URL", "Source URL", "Notes",
]

# Archive spellings are preserved as supplied; slugs and display names are canonical.
DRIVERS = [
    ("Alain Prost", "alain-prost", "Alain Prost.webp"),
    ("Carlos Reutemann", "carlos-reutemann", "Carlos Reutemann.webp"),
    ("Damon Hill", "damon-hill", "Damon Hill.webp"),
    ("Emerson Fittipaldi", "emerson-fittipaldi", "Emerson Fittipadi.webp"),
    ("Gilles Villeneuve", "gilles-villeneuve", "Gilled Villenueve.webp"),
    ("James Hunt", "james-hunt", "James Hunt.webp"),
    ("Jim Clark", "jim-clark", "Jim Clark.webp"),
    ("Jochen Rindt", "jochen-rindt", "Jochen Rindt.webp"),
    ("John Surtees", "john-surtees", "John Surtees.webp"),
    ("Jules Bianchi", "jules-bianchi", "Jules Bianchi.webp"),
    ("Kimi Raikkonen", "kimi-raikkonen", "Kimi Raikonnen.webp"),
    ("Mika Hakkinen", "mika-hakkinen", "Mika Hakkinen.webp"),
    ("Nelson Piquet", "nelson-piquet", "Nelson Piquet.webp"),
    ("Nigel Mansell", "nigel-mansell", "Nigel Mansell.webp"),
    ("Niki Lauda", "niki-lauda", "Niki Lauda.webp"),
    ("Stirling Moss", "stirling-moss", "Stirling Moss.webp"),
]

DEFAULT_ATTRIBUTION = "Creator/source credit not identified in supplied file metadata"
DEFAULT_LICENSE = "Not supplied in ZIP; reuse rights unverified"
DEFAULT_NOTES = (
    "The ZIP did not include a source URL or licence statement. Verify permission before public use. "
    "Embedded creator metadata is recorded where present."
)
EMBEDDED_CREDITS = {
    "Alain Prost.webp": "Pascal Rondeau (embedded XMP creator); EXIF copyright reads 2015 Getty Images",
    "Damon Hill.webp": "LAT Images (embedded XMP creator)",
    "Kimi Raikonnen.webp": "Paul Gilham (embedded XMP creator); EXIF copyright reads 2007 Getty Images",
    "Mika Hakkinen.webp": "Robert Cianflone (embedded XMP creator)",
}


def utc_stamp() -> str:
    return datetime.now(timezone.utc).isoformat()


def timestamp_slug() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def norm_filename(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", Path(value).name.casefold())


def validate_webp(data: bytes, label: str) -> None:
    if len(data) < 16 or data[:4] != b"RIFF" or data[8:12] != b"WEBP":
        raise ValueError(f"Not a valid WebP image: {label}")
    if len(data) > 25 * 1024 * 1024:
        raise ValueError(f"Image is unexpectedly large (>25 MB): {label}")


def source_payloads(source: Path) -> dict[str, bytes]:
    """Read image bytes from a ZIP or a folder tree, indexed by normalized basename."""
    if not source.exists():
        raise FileNotFoundError(f"Source does not exist: {source}")
    payloads: dict[str, bytes] = {}
    labels: dict[str, str] = {}

    def add(name: str, data: bytes) -> None:
        key = norm_filename(name)
        if key in payloads:
            raise ValueError(
                f"Duplicate source filename after normalization: {labels[key]} and {name}"
            )
        payloads[key] = data
        labels[key] = name

    if source.is_file() and zipfile.is_zipfile(source):
        with zipfile.ZipFile(source) as archive:
            for info in archive.infolist():
                if info.is_dir():
                    continue
                if Path(info.filename).suffix.casefold() != ".webp":
                    continue
                data = archive.read(info.filename)
                validate_webp(data, info.filename)
                add(info.filename, data)
    elif source.is_dir():
        for path in source.rglob("*"):
            if not path.is_file() or path.suffix.casefold() != ".webp":
                continue
            data = path.read_bytes()
            validate_webp(data, str(path))
            add(path.name, data)
    else:
        raise ValueError("Source must be a ZIP archive or a directory containing WebP files.")

    return payloads


def write_csv(path: Path, rows: list[dict], fields: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(path.suffix + ".tmp")
    with temp.open("w", newline="", encoding="utf-8-sig") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)
    temp.replace(path)


def read_csv(path: Path) -> tuple[list[dict], list[str]]:
    if not path.is_file():
        raise FileNotFoundError(f"Required CSV not found: {path}")
    with path.open("r", newline="", encoding="utf-8-sig") as handle:
        reader = csv.DictReader(handle)
        return list(reader), list(reader.fieldnames or [])


def cmd_prepare(args: argparse.Namespace) -> int:
    payloads = source_payloads(args.source)
    rows: list[dict] = []
    missing: list[str] = []
    for driver, slug, archive_name in DRIVERS:
        key = norm_filename(archive_name)
        data = payloads.get(key)
        if data is None:
            missing.append(archive_name)
            continue
        stage_path = STAGING_DIR / slug / "profile.webp"
        stage_path.parent.mkdir(parents=True, exist_ok=True)
        stage_path.write_bytes(data)
        rows.append({
            "Driver": driver,
            "Slug": slug,
            "Archive Filename": archive_name,
            "Staged File": stage_path.relative_to(ROOT).as_posix(),
            "Use": "YES",  # user explicitly asked to use all 16 supplied portraits
            "Attribution": EMBEDDED_CREDITS.get(archive_name, DEFAULT_ATTRIBUTION),
            "License": DEFAULT_LICENSE,
            "License URL": "",
            "Source URL": "",
            "Notes": DEFAULT_NOTES,
        })

    if missing:
        raise ValueError("Missing required archive images: " + ", ".join(missing))
    if len(rows) != 16:
        raise ValueError(f"Expected 16 portraits, prepared {len(rows)}")

    write_csv(PLAN_CSV, rows, PLAN_FIELDS)
    write_review_html(rows)
    print("========== USER-SUPPLIED LEGACY PORTRAITS ==========")
    print(f"Images validated: {len(rows)}/16")
    print(f"Staging directory: {STAGING_DIR}")
    print(f"Review CSV: {PLAN_CSV}")
    print(f"Visual review: {REVIEW_HTML}")
    print("No live images, manifest, report, or Firestore records were modified.")
    print("Note: no source URLs or licence statements were supplied; embedded creator metadata was retained where present.")
    return 0


def write_review_html(rows: list[dict]) -> None:
    cards = []
    for row in rows:
        rel = Path(row["Staged File"]).relative_to(Path("data/legacy_profile_import")).as_posix()
        cards.append(f"""
        <article class="card">
          <img src="{html.escape(rel)}" alt="{html.escape(row['Driver'])} portrait">
          <div class="meta">
            <h2>{html.escape(row['Driver'])}</h2>
            <p>{html.escape(row['Archive Filename'])}</p>
            <small>{html.escape(row['Slug'])}</small>
          </div>
        </article>""")
    doc = f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>TrackSide — supplied legacy portraits</title><style>
*{{box-sizing:border-box}}body{{margin:0;padding:24px;background:#080d16;color:#eef3f9;font:14px Arial,sans-serif}}
h1{{margin:0 0 8px}}.note{{color:#e7c47b;max-width:1000px;line-height:1.5;margin-bottom:22px}}
.grid{{display:grid;grid-template-columns:repeat(auto-fill,minmax(220px,1fr));gap:16px}}
.card{{overflow:hidden;background:#142132;border:1px solid #2b3b50;border-radius:12px}}
img{{display:block;width:100%;height:280px;object-fit:contain;background:#0a111c}}
.meta{{padding:12px}}h2{{font-size:17px;margin:0 0 6px}}p,small{{color:#aab8c8;margin:0;overflow-wrap:anywhere}}
</style></head><body><h1>16 supplied legacy portraits</h1>
<p class="note">All 16 files are staged for review. Source URLs, creator attribution and licence documents were not included in the archive. Some supplied images visibly contain embedded stock-photo marks. Do not publish them unless you have permission to use them.</p>
<div class="grid">{''.join(cards)}</div></body></html>"""
    REVIEW_HTML.write_text(doc, encoding="utf-8")


def json_safe(value: Any) -> Any:
    if isinstance(value, dict):
        return {str(k): json_safe(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [json_safe(v) for v in value]
    if hasattr(value, "isoformat"):
        try:
            return value.isoformat()
        except Exception:
            pass
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    return str(value)


def load_firestore():
    try:
        from dotenv import load_dotenv
    except ImportError as exc:
        raise RuntimeError("python-dotenv is required by the existing backend environment") from exc
    load_dotenv(ROOT / ".env", override=False)
    load_dotenv(BACKEND_DIR / ".env", override=False)
    sys.path.insert(0, str(BACKEND_DIR))
    from services.firestore_services import db
    return db


def validate_plan() -> list[dict]:
    rows, _ = read_csv(PLAN_CSV)
    by_slug = {str(row.get("Slug", "")).strip(): row for row in rows}
    expected = {slug for _, slug, _ in DRIVERS}
    if len(rows) != 16 or set(by_slug) != expected:
        missing = sorted(expected - set(by_slug))
        extra = sorted(set(by_slug) - expected)
        raise ValueError(f"Plan must contain exactly the 16 mapped drivers. Missing={missing}; extra={extra}")

    approved = []
    for driver, slug, archive_name in DRIVERS:
        row = by_slug[slug]
        if str(row.get("Driver", "")).strip() != driver:
            raise ValueError(f"Driver name mismatch for {slug}: {row.get('Driver')!r}")
        if str(row.get("Use", "")).strip().upper() not in {"YES", "Y", "TRUE", "1"}:
            raise ValueError(f"{driver} is not approved. The request was to use all 16 images; set Use=YES.")
        if Path(row.get("Staged File", "")).name != "profile.webp":
            raise ValueError(f"Unexpected staged filename for {driver}")
        staged = ROOT / row["Staged File"]
        if not staged.is_file():
            raise FileNotFoundError(f"Staged image missing for {driver}: {staged}")
        validate_webp(staged.read_bytes(), str(staged))
        if not str(row.get("Attribution", "")).strip() or not str(row.get("License", "")).strip():
            raise ValueError(f"Attribution and licence status must be recorded for {driver}")
        approved.append(row)
    return approved


def update_csv_rows(path: Path, key_fields: tuple[str, ...], changes: dict[str, dict], label: str) -> tuple[list[dict], list[str]]:
    rows, fields = read_csv(path)
    matched: set[str] = set()
    for row in rows:
        if row.get("Media Scope", "").strip().lower() != "legacy":
            continue
        slug = row.get("Driver Slug", "").strip().lower()
        slot = row.get("Image Slot", "").strip().lower()
        if slug in changes and slot == "profile":
            if slug in matched:
                raise ValueError(f"Duplicate profile row for {slug} in {label}")
            row.update(changes[slug])
            matched.add(slug)
    missing = set(changes) - matched
    if missing:
        raise ValueError(f"Missing legacy profile rows in {label}: {sorted(missing)}")
    return rows, fields


def command_apply(args: argparse.Namespace) -> int:
    rows = validate_plan()
    db = load_firestore()

    manifest_rows, manifest_fields = read_csv(MANIFEST)
    report_rows, report_fields = read_csv(DOWNLOAD_REPORT)

    driver_map = {slug: (name, archive_name) for name, slug, archive_name in DRIVERS}
    updates: dict[str, dict] = {}
    manifest_changes: dict[str, dict] = {}
    report_changes: dict[str, dict] = {}
    snapshots: dict[str, dict] = {}
    refs: dict[str, Any] = {}

    for row in rows:
        name = row["Driver"]
        slug = row["Slug"]
        image_rel = f"/driver-images/legacy/{slug}/profile.webp"
        target = PUBLIC_DIR / image_rel.lstrip("/")
        stage = ROOT / row["Staged File"]
        caption = f"{name} — profile portrait"
        attribution = str(row.get("Attribution", "")).strip()
        license_name = str(row.get("License", "")).strip()
        license_url = str(row.get("License URL", "")).strip()
        source_url = str(row.get("Source URL", "")).strip()

        ref = db.collection("driver_media").document(f"legacy-{slug}")
        snap = ref.get()
        if not snap.exists:
            raise RuntimeError(f"Refusing to create missing Firestore document legacy-{slug}")
        before = snap.to_dict() or {}
        if not isinstance(before.get("profileImage"), dict):
            raise RuntimeError(f"Firestore profileImage is missing/invalid for legacy-{slug}")
        snapshots[slug] = before
        refs[slug] = ref
        updates[slug] = {
            "url": image_rel,
            "caption": caption,
            "attribution": attribution,
            "sourceUrl": source_url,
            "license": license_name,
            "licenseUrl": license_url,
            "role": "profile",
            "order": 0,
            "fileName": "profile.webp",
            "mimeType": "image/webp",
            "driverName": name,
            "scope": "legacy",
            "slug": slug,
            "provider": "User supplied",
            "sourceProvider": "User supplied",
            "rightsReviewStatus": "operator-confirmed" if args.confirm_rights else "unconfirmed",
        }

        manifest_changes[slug] = {
            "Local Image Path": os.path.relpath(target, MANIFEST.parent).replace("\\", "/"),
            "Selected Image URL": source_url,
            "Attribution": attribution,
            "License": license_name,
            "Source URL": source_url,
            "License URL": license_url,
            "Caption": caption,
            "Source Provider": "User supplied",
        }
        report_changes[slug] = {
            "Status": "USER-SUPPLIED PROFILE",
            "Commons File": "",
            "Source URL": source_url,
            "Local File": target.relative_to(ROOT).as_posix(),
            "Local URL": image_rel,
            "Attribution": attribution,
            "License": license_name,
            "License URL": license_url,
            "Description": caption,
            "Matched Query": "User-supplied legacy profile portrait",
            "Error": "",
            "Source Provider": "User supplied",
            "Source Title": caption,
        }

    # Validate exact manifest/report rows before any filesystem or Firestore writes.
    temp_manifest, mf = update_csv_rows(MANIFEST, ("Media Scope", "Driver Slug", "Image Slot"), manifest_changes, "manifest")
    temp_report, rf = update_csv_rows(DOWNLOAD_REPORT, ("Media Scope", "Driver Slug", "Image Slot"), report_changes, "download report")

    print("========== LEGACY PROFILE IMPORT PREVIEW ==========")
    print(f"Drivers selected: {len(rows)}")
    for row in rows:
        slug = row["Slug"]
        print(f"UPDATE profileImage | legacy-{slug} | /driver-images/legacy/{slug}/profile.webp")
    print("galleryImages: PRESERVED")
    print("drivers collection / imageurl / stats / ELO: NOT TOUCHED")
    print("Manifest and download report: corresponding legacy profile rows only")
    print("No writes performed." if not args.apply else "Apply mode selected.")

    if not args.apply:
        return 0
    if not args.confirm_rights:
        raise SystemExit(
            "Refusing to publish user-supplied photos without --confirm-rights. "
            "Only use this flag if you own the images or have permission to use all 16."
        )

    # Prepare backup of existing local profile files, manifest, report and Firestore.
    backup_dir = ROOT / "data" / "legacy_profile_import_backups" / timestamp_slug()
    backup_dir.mkdir(parents=True, exist_ok=False)
    backup_manifest: list[dict] = []

    def backup_file(path: Path) -> None:
        if not path.exists() or not path.is_file():
            return
        rel = path.relative_to(ROOT)
        dest = backup_dir / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(path, dest)
        backup_manifest.append({"path": rel.as_posix(), "backup": dest.relative_to(backup_dir).as_posix()})

    backup_file(MANIFEST)
    backup_file(DOWNLOAD_REPORT)
    targets: dict[str, Path] = {}
    for _, slug, _ in DRIVERS:
        driver_dir = PUBLIC_DIR / "driver-images" / "legacy" / slug
        for old in driver_dir.glob("profile.*"):
            backup_file(old)
        targets[slug] = driver_dir / "profile.webp"

    firestore_snapshot = {
        "createdAt": utc_stamp(),
        "collection": "driver_media",
        "documents": [
            {"documentId": f"legacy-{slug}", "dataBeforeApply": json_safe(data)}
            for slug, data in sorted(snapshots.items())
        ],
        "note": "Only profileImage is intended to change. galleryImages and all other collections are preserved.",
    }
    (backup_dir / "FIRESTORE_BEFORE.json").write_text(
        json.dumps(firestore_snapshot, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    (backup_dir / "BACKUP_MANIFEST.json").write_text(
        json.dumps(backup_manifest, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(f"Backup created: {backup_dir}")

    copied_new: list[Path] = []
    firestore_committed = False
    try:
        # Copy staged image bytes to Vite/Nginx public assets. Do not delete old extensions.
        for row in rows:
            slug = row["Slug"]
            target = targets[slug]
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(ROOT / row["Staged File"], target)
            copied_new.append(target)

        # Update only profile rows in the two CSVs.
        write_csv(MANIFEST, temp_manifest, mf)
        write_csv(DOWNLOAD_REPORT, temp_report, rf)

        # One atomic Firestore batch. update() preserves galleryImages and all unrelated fields.
        batch = db.batch()
        stamp = utc_stamp()
        for row in rows:
            slug = row["Slug"]
            batch.update(refs[slug], {"profileImage": updates[slug], "updatedAt": stamp})
        batch.commit()
        firestore_committed = True

        failures = []
        for row in rows:
            slug = row["Slug"]
            check = refs[slug].get().to_dict() or {}
            actual = (check.get("profileImage") or {}).get("url")
            expected = f"/driver-images/legacy/{slug}/profile.webp"
            if actual != expected:
                failures.append(f"{slug}: expected {expected}, got {actual}")
        if failures:
            raise RuntimeError("Post-write Firestore verification failed: " + "; ".join(failures))

    except Exception:
        print("[ERROR] Import failed. Restoring backed-up local files and CSVs.", file=sys.stderr)
        if firestore_committed:
            try:
                rollback_batch = db.batch()
                for slug, original_data in snapshots.items():
                    rollback_batch.set(refs[slug], original_data)
                rollback_batch.commit()
                print("[ROLLBACK] Firestore documents restored from the pre-import snapshots.", file=sys.stderr)
            except Exception as rollback_error:
                print(f"[CRITICAL] Firestore rollback failed: {rollback_error}", file=sys.stderr)
        for item in backup_manifest:
            original = ROOT / item["path"]
            saved = backup_dir / item["backup"]
            if saved.exists():
                original.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(saved, original)
        backed_up_paths = {str((ROOT / x["path"]).resolve()) for x in backup_manifest}
        for path in copied_new:
            if str(path.resolve()) not in backed_up_paths and path.exists():
                path.unlink()
        raise

    print("\nSUCCESS: All 16 legacy profile portraits imported.")
    print("Firestore writes: profileImage + updatedAt only.")
    print("Existing galleryImages and all current-driver data were preserved.")
    print("Old profile files retained or backed up; no old image files were deleted.")
    print(f"Backup: {backup_dir}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    prepare = sub.add_parser("prepare", help="Validate and stage the supplied ZIP/folder; no live writes.")
    prepare.add_argument("--source", required=True, type=Path, help="ZIP file or folder containing the 16 WebP images.")

    apply = sub.add_parser("apply", help="Dry-run by default; writes only with both explicit flags.")
    apply.add_argument("--apply", action="store_true", help="Copy public assets and update the 16 Firestore profileImage fields.")
    apply.add_argument("--confirm-rights", action="store_true", help="Assert you own or have permission to use all 16 images.")

    return parser


def main() -> int:
    args = build_parser().parse_args()
    if args.command == "prepare":
        return cmd_prepare(args)
    if args.command == "apply":
        return command_apply(args)
    return 2


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        raise SystemExit(1)
