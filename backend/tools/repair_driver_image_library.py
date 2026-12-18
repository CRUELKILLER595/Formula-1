#!/usr/bin/env python3
"""Repair TrackSide's driver_media image library using reviewed Wikimedia Commons files.

Default is a no-write dry run. Use --apply to download approved Commons thumbnails,
replace local slots, update the two CSVs, and merge only affected driver_media docs.
All previous files and CSVs are copied to data/driver_image_repair_backups first.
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
import time
import unicodedata
from copy import deepcopy
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from urllib.parse import quote, urlparse

import requests

ROOT = Path(__file__).resolve().parents[2]
BACKEND_DIR = ROOT / "backend"
PLAN_PATH = ROOT / "data" / "driver_image_replacements.json"
DOWNLOAD_REPORT = ROOT / "data" / "driver_image_download_report.csv"
MANIFEST = ROOT / "data" / "driver_media_upload_manifest.csv"
AUDIT_REPORT = ROOT / "reports" / "driver_image_audit.csv"
IMAGE_DIR = ROOT / "frontend" / "public" / "driver-images"
COMMONS_API = "https://commons.wikimedia.org/w/api.php"
USER_AGENT = "TrackSideDriverMediaRepair/1.0 (local project maintenance; contact via Wikimedia Commons)"
MAX_DOWNLOAD_BYTES = 15 * 1024 * 1024
ALLOWED_MIME_EXT = {
    "image/jpeg": ".jpg",
    "image/png": ".png",
    "image/webp": ".webp",
}


def clean_html(value: str | None) -> str:
    if not value:
        return ""
    value = re.sub(r"<br\s*/?>", " ", value, flags=re.I)
    value = re.sub(r"</(?:p|div|li)>", " ", value, flags=re.I)
    value = re.sub(r"<[^>]+>", " ", value)
    value = html.unescape(value)
    return re.sub(r"\s+", " ", value).strip()


def normalise(value: str) -> str:
    value = unicodedata.normalize("NFKD", value)
    value = "".join(ch for ch in value if not unicodedata.combining(ch))
    return re.sub(r"[^a-z0-9]+", " ", value.lower()).strip()


def compact(value: str) -> str:
    return normalise(value).replace(" ", "")


def ext_value(metadata: dict, key: str) -> str:
    entry = metadata.get(key) or {}
    return clean_html(entry.get("value", "") if isinstance(entry, dict) else str(entry))


def commons_page_url(title: str) -> str:
    return "https://commons.wikimedia.org/wiki/" + quote("File:" + title.replace(" ", "_"), safe="()_!,'-.")


def load_csv(path: Path) -> tuple[list[dict], list[str]]:
    if not path.exists():
        raise FileNotFoundError(f"Required CSV not found: {path}")
    with path.open("r", newline="", encoding="utf-8-sig") as handle:
        reader = csv.DictReader(handle)
        return list(reader), list(reader.fieldnames or [])


def save_csv(path: Path, rows: list[dict], fieldnames: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8-sig") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def row_index(rows: list[dict], scope: str, slug: str, slot: str) -> int:
    for index, row in enumerate(rows):
        if (row.get("Media Scope"), row.get("Driver Slug"), row.get("Image Slot")) == (scope, slug, slot):
            return index
    raise KeyError(f"No report row for {scope}/{slug}/{slot}")


def row_for(rows: list[dict], scope: str, slug: str, slot: str) -> dict:
    return rows[row_index(rows, scope, slug, slot)]


def slot_path(row: dict) -> Path:
    relative = row.get("Local File", "").replace("\\", "/").strip()
    if not relative:
        raise ValueError(f"No Local File path for {row.get('Driver Slug')} / {row.get('Image Slot')}")
    path = (ROOT / relative).resolve()
    if ROOT.resolve() not in path.parents:
        raise ValueError(f"Unsafe image path outside project root: {relative}")
    return path


def backend_relative_path(path: Path) -> str:
    """Return a manifest path relative to backend/, including ../ for frontend assets.

    The media files live in frontend/public while the uploader runs from backend/.
    Path.relative_to() only accepts descendants and therefore fails for this
    sibling directory. os.path.relpath() correctly produces ../frontend/... .
    """
    resolved = path.resolve()
    if ROOT.resolve() not in resolved.parents:
        raise ValueError(f"Refusing to write a manifest path outside the project: {resolved}")
    return Path(os.path.relpath(resolved, BACKEND_DIR.resolve())).as_posix()


def target_url(path: Path) -> str:
    return "/" + path.relative_to(ROOT / "frontend" / "public").as_posix()


def get_commons_metadata(session: requests.Session, item: dict, width: int) -> dict:
    title = item["file_title"]
    params = {
        "action": "query",
        "format": "json",
        "formatversion": "2",
        "prop": "imageinfo|categories",
        "titles": "File:" + title,
        "redirects": "1",
        "iiprop": "url|mime|size|extmetadata",
        "iiurlwidth": str(width),
        "cllimit": "max",
    }
    response = session.get(COMMONS_API, params=params, timeout=(20, 60))
    response.raise_for_status()
    payload = response.json()
    pages = payload.get("query", {}).get("pages", [])
    if not pages or pages[0].get("missing"):
        raise ValueError(f"Commons file page not found: {title}")
    page = pages[0]
    info_list = page.get("imageinfo") or []
    if not info_list:
        raise ValueError(f"Commons page has no imageinfo: {title}")
    info = info_list[0]
    mime = (info.get("thumbmime") or info.get("mime") or "").lower()
    if mime not in ALLOWED_MIME_EXT:
        raise ValueError(f"Unsupported image MIME for {title}: {mime}")

    extmeta = info.get("extmetadata") or {}
    license_name = ext_value(extmeta, "LicenseShortName") or ext_value(extmeta, "UsageTerms")
    license_url = ext_value(extmeta, "LicenseUrl")
    license_lower = license_name.lower().strip()
    # Accept only the intended reuse-friendly families. Do not accidentally
    # admit CC BY-NC or CC BY-ND variants through a broad "starts with CC BY" check.
    is_creative_commons = bool(
        re.match(r"^cc by(?:-sa)?(?:\s|$)", license_lower)
        or re.match(r"^cc0(?:\s|$)", license_lower)
        or re.match(r"^creative commons attribution(?:-sharealike)?(?:\s|$)", license_lower)
    )
    if not is_creative_commons and not (item.get("allow_public_domain") and "public domain" in license_lower):
        raise ValueError(f"License is not on the approved allowlist for {title}: {license_name or 'missing'}")

    # Prefer an explicitly reviewed override for pages whose Commons metadata
    # omits a machine-readable Artist field. The override must be grounded in
    # the visible Commons file page and is still stored with that page's URL.
    author = (
        str(item.get("author_override") or "").strip()
        or ext_value(extmeta, "Artist")
        or ext_value(extmeta, "Credit")
        or ext_value(extmeta, "Attribution")
    )
    if not author:
        raise ValueError(f"Commons author/attribution metadata missing for {title}")

    description = ext_value(extmeta, "ImageDescription") or ext_value(extmeta, "ObjectName")
    categories = " ".join(category.get("title", "") for category in page.get("categories", []))
    identity_text = normalise(" ".join([page.get("title", ""), description, categories]))
    required_terms = [normalise(term) for term in item.get("identity_terms", []) if normalise(term)]
    if not required_terms:
        required_terms = [term for term in normalise(item.get("driver", "")).split() if len(term) > 2]
    missing_terms = [term for term in required_terms if term not in identity_text]
    if missing_terms:
        raise ValueError(f"Identity check failed for {title}; missing terms: {', '.join(missing_terms)}")

    width_px = int(info.get("width") or 0)
    height_px = int(info.get("height") or 0)
    if min(width_px, height_px) < 300:
        raise ValueError(f"Source image is too small ({width_px}x{height_px}): {title}")

    download_url = info.get("thumburl") or info.get("url")
    if not download_url:
        raise ValueError(f"No direct image URL returned for {title}")

    return {
        "file_title": title,
        "commons_title": page.get("title", "File:" + title),
        "source_url": commons_page_url(title),
        "download_url": download_url,
        "mime": mime,
        "ext": ALLOWED_MIME_EXT[mime],
        "author": author,
        "license": license_name,
        "license_url": license_url,
        "description": description,
        "width": width_px,
        "height": height_px,
        "page_size": int(info.get("size") or 0),
        "thumb_width": int(info.get("thumbwidth") or width_px),
        "thumb_height": int(info.get("thumbheight") or height_px),
    }


class CommonsRateLimitError(requests.HTTPError):
    """Raised after Commons continues rate-limiting image downloads after backoff."""


def retry_after_seconds(response) -> float | None:
    raw = response.headers.get("Retry-After") if response is not None else None
    if not raw:
        return None
    try:
        return max(1.0, float(raw.strip()))
    except (TypeError, ValueError):
        try:
            retry_at = parsedate_to_datetime(raw)
            if retry_at.tzinfo is None:
                retry_at = retry_at.replace(tzinfo=timezone.utc)
            return max(1.0, (retry_at - datetime.now(timezone.utc)).total_seconds())
        except (TypeError, ValueError, OverflowError):
            return None


def fetch_image_bytes(
    session: requests.Session,
    metadata: dict,
    retries: int = 2,
    retry_base_seconds: float = 30.0,
) -> bytes:
    """Download one Commons image with conservative Retry-After-aware backoff."""
    response = None
    for attempt in range(retries + 1):
        try:
            response = session.get(metadata["download_url"], timeout=(20, 120))
            status = int(getattr(response, "status_code", 200))
            if status == 429 or status in (500, 502, 503, 504):
                if attempt >= retries:
                    if status == 429:
                        raise CommonsRateLimitError(
                            f"Wikimedia image host still returned HTTP 429 after {retries} retries"
                        )
                    response.raise_for_status()
                wait = retry_after_seconds(response)
                if wait is None:
                    wait = min(180.0, retry_base_seconds * (2 ** attempt))
                print(f"    [DOWNLOAD RETRY] Wikimedia returned HTTP {status}; waiting {wait:.0f}s before retry {attempt + 1}/{retries}.")
                time.sleep(wait)
                continue
            response.raise_for_status()
            break
        except CommonsRateLimitError:
            raise
        except requests.RequestException as exc:
            if attempt >= retries:
                raise
            wait = min(180.0, retry_base_seconds * (2 ** attempt))
            print(f"    [DOWNLOAD RETRY] {type(exc).__name__}; waiting {wait:.0f}s before retry {attempt + 1}/{retries}.")
            time.sleep(wait)

    content_type = response.headers.get("Content-Type", "").split(";", 1)[0].lower()
    if content_type not in ALLOWED_MIME_EXT:
        raise ValueError(f"Expected image from Commons, received {content_type or 'unknown'}")
    body = response.content
    if len(body) < 1024 or len(body) > MAX_DOWNLOAD_BYTES:
        raise ValueError(f"Image payload size outside limits: {len(body)} bytes")
    if content_type == "image/jpeg" and not body.startswith(b"\xff\xd8\xff"):
        raise ValueError("Downloaded file does not have a JPEG signature")
    if content_type == "image/png" and not body.startswith(b"\x89PNG\r\n\x1a\n"):
        raise ValueError("Downloaded file does not have a PNG signature")
    if content_type == "image/webp" and not (body[:4] == b"RIFF" and body[8:12] == b"WEBP"):
        raise ValueError("Downloaded file does not have a WebP signature")
    return body


def make_entry_from_commons(meta: dict, item: dict, path: Path) -> dict:
    slot = item["slot"]
    order = 0 if slot == "profile" else int(slot.split("-")[1])
    caption = meta["commons_title"].removeprefix("File:").replace("_", " ")
    return {
        "attribution": meta["author"],
        "caption": caption,
        "commonsTitle": meta["commons_title"],
        "driverName": item["driver"],
        "fileName": path.name,
        "license": meta["license"],
        "licenseUrl": meta["license_url"],
        "mimeType": meta["mime"],
        "order": order,
        "role": slot,
        "scope": item["scope"],
        "slug": item["slug"],
        "sourceUrl": meta["source_url"],
        "url": target_url(path),
    }


def make_entry_from_report(row: dict, scope: str, slug: str, driver: str, slot: str, path: Path) -> dict:
    order = 0 if slot == "profile" else int(slot.split("-")[1])
    commons_title = row.get("Commons File", "")
    caption = commons_title.removeprefix("File:").replace("_", " ") if commons_title else row.get("Query", "")
    return {
        "attribution": row.get("Attribution", ""),
        "caption": caption,
        "commonsTitle": commons_title,
        "driverName": driver,
        "fileName": path.name,
        "license": row.get("License", ""),
        "licenseUrl": row.get("License URL", ""),
        "mimeType": "image/png" if path.suffix.lower() == ".png" else "image/webp" if path.suffix.lower() == ".webp" else "image/jpeg",
        "order": order,
        "role": slot,
        "scope": scope,
        "slug": slug,
        "sourceUrl": row.get("Source URL", ""),
        "url": target_url(path),
    }


def update_row_from_metadata(row: dict, meta: dict, path: Path, status: str) -> None:
    row.update({
        "Status": status,
        "Commons File": meta["commons_title"],
        "Source URL": meta["source_url"],
        "Local File": path.relative_to(ROOT).as_posix(),
        "Local URL": target_url(path),
        "Attribution": meta["author"],
        "License": meta["license"],
        "License URL": meta["license_url"],
        "Description": meta["description"],
        "Matched Query": meta["file_title"],
        "Error": "",
    })


def update_manifest_row(row: dict, meta: dict, path: Path) -> None:
    row.update({
        "Selected Image URL": meta["source_url"],
        "Attribution": meta["author"],
        "License": meta["license"],
        "Source URL": meta["source_url"],
        "License URL": meta["license_url"],
        "Caption": meta["commons_title"].removeprefix("File:").replace("_", " "),
        "Local Image Path": backend_relative_path(path),
    })


def set_structural_fields(entry: dict, scope: str, slug: str, driver: str, slot: str, path: Path) -> dict:
    new_entry = deepcopy(entry)
    new_entry.update({
        "driverName": driver,
        "scope": scope,
        "slug": slug,
        "role": slot,
        "order": 0 if slot == "profile" else int(slot.split("-")[1]),
        "fileName": path.name,
        "url": target_url(path),
    })
    return new_entry


def firestore_updates_from_plan(plan: dict, report_rows: list[dict], image_meta: dict, replacement_paths: dict, root: Path, db_client):
    affected = {}

    def get_doc(scope: str, slug: str):
        key = (scope, slug)
        if key not in affected:
            ref = db_client.collection("driver_media").document(f"{scope}-{slug}")
            snapshot = ref.get()
            before = snapshot.to_dict() or {}
            affected[key] = {
                "ref": ref,
                "data": deepcopy(before),
                "exists": bool(snapshot.exists),
                "before": deepcopy(before),
            }
        return affected[key]["data"]

    for item in plan.get("replacements", []):
        data = get_doc(item["scope"], item["slug"])
        path = replacement_paths[(item["scope"], item["slug"], item["slot"])]
        entry = make_entry_from_commons(image_meta[(item["scope"], item["slug"], item["slot"])], item, path)
        if item["slot"] == "profile":
            data["profileImage"] = entry
        else:
            gallery = [g for g in (data.get("galleryImages") or []) if g.get("role") != item["slot"]]
            gallery.append(entry)
            data["galleryImages"] = sorted(gallery, key=lambda g: int(g.get("order", 0)))
        data.update({"driverName": item["driver"], "scope": item["scope"], "driverSlug": item["slug"], "imageHost": "local-static", "schemaVersion": 3})

    for swap in plan.get("swaps", []):
        scope, slug, driver = swap["scope"], swap["slug"], swap["driver"]
        data = get_doc(scope, slug)
        report_a = row_for(report_rows, scope, slug, swap["slot_a"])
        report_b = row_for(report_rows, scope, slug, swap["slot_b"])
        path_a, path_b = slot_path(report_a), slot_path(report_b)
        profile = deepcopy(data.get("profileImage") or make_entry_from_report(report_a, scope, slug, driver, swap["slot_a"], path_a))
        gallery = list(data.get("galleryImages") or [])
        match_index = next((i for i, g in enumerate(gallery) if g.get("role") == swap["slot_b"]), None)
        other = deepcopy(gallery[match_index]) if match_index is not None else make_entry_from_report(report_b, scope, slug, driver, swap["slot_b"], path_b)
        if swap["slot_a"] != "profile":
            raise ValueError("Only profile ↔ gallery swaps are currently supported")
        new_profile = set_structural_fields(other, scope, slug, driver, "profile", path_a)
        new_gallery = set_structural_fields(profile, scope, slug, driver, swap["slot_b"], path_b)
        data["profileImage"] = new_profile
        if match_index is not None:
            gallery[match_index] = new_gallery
        else:
            gallery.append(new_gallery)
        data["galleryImages"] = sorted(gallery, key=lambda g: int(g.get("order", 0)))
        data.update({"driverName": driver, "scope": scope, "driverSlug": slug, "imageHost": "local-static", "schemaVersion": 3})

    for removal in plan.get("remove_gallery_slots", []):
        data = get_doc(removal["scope"], removal["slug"])
        slot = removal["slot"]
        data["galleryImages"] = [g for g in (data.get("galleryImages") or []) if g.get("role") != slot]
        data.update({"driverName": removal["driver"], "scope": removal["scope"], "driverSlug": removal["slug"], "imageHost": "local-static", "schemaVersion": 3})

    stamp = datetime.now(timezone.utc).isoformat()
    for value in affected.values():
        value["data"]["updatedAt"] = stamp
    return affected


def json_safe(value):
    """Convert Firestore timestamp/custom scalar values for a readable JSON backup."""
    if isinstance(value, dict):
        return {str(key): json_safe(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [json_safe(item) for item in value]
    if isinstance(value, (str, int, float, bool)) or value is None:
        return value
    if hasattr(value, "isoformat"):
        try:
            return value.isoformat()
        except Exception:
            pass
    return str(value)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true", help="Download replacements, update files/CSVs, and merge driver_media documents.")
    parser.add_argument("--dry-run", action="store_true", help="Check Commons metadata only; this is the default.")
    parser.add_argument("--skip-firestore", action="store_true", help="Update local image files and CSVs only. Use only when deliberately deferring Firestore sync.")
    parser.add_argument("--plan", type=Path, default=PLAN_PATH)
    parser.add_argument("--max-width", type=int, default=1800)
    parser.add_argument("--delay", type=float, default=2.0, help="Delay between Commons candidate checks (seconds).")
    parser.add_argument("--download-retries", type=int, default=2, help="Retries for Wikimedia image-host 429/5xx responses (default: 2).")
    parser.add_argument("--retry-base-seconds", type=float, default=30.0, help="Base exponential backoff when Wikimedia omits Retry-After (default: 30 seconds).")
    args = parser.parse_args()

    if args.apply and args.dry_run:
        parser.error("Choose --apply or --dry-run, not both.")
    do_apply = args.apply
    if args.download_retries < 0 or args.retry_base_seconds < 0:
        parser.error("--download-retries and --retry-base-seconds must be non-negative.")

    plan = json.loads(args.plan.read_text(encoding="utf-8"))
    report_rows, report_fields = load_csv(DOWNLOAD_REPORT)
    manifest_rows, manifest_fields = load_csv(MANIFEST)
    audit_rows, audit_fields = load_csv(AUDIT_REPORT)
    original_slot_paths = {(r.get("Media Scope"), r.get("Driver Slug"), r.get("Image Slot")): slot_path(r) for r in report_rows}

    session = requests.Session()
    session.headers.update({"User-Agent": USER_AGENT})

    prepared = {}
    replacement_paths = {}
    downloaded = {}
    valid_replacement_items = []
    validation_errors = []
    image_host_rate_limited = False
    replacement_items = plan.get("replacements", [])
    print(f"TrackSide image repair: {len(replacement_items)} Commons replacements, {len(plan.get('swaps', []))} same-driver swaps, {len(plan.get('remove_gallery_slots', []))} gallery removals.")
    print("Mode:", "APPLY" if do_apply else "DRY RUN (no files or database will be changed)")

    # Validate each replacement independently. A single bad Commons candidate
    # (for example, missing author metadata) must not abort the remaining audit.
    for number, item in enumerate(replacement_items, start=1):
        key = (item["scope"], item["slug"], item["slot"])
        try:
            row_for(report_rows, *key)  # Ensure the slot exists before doing network work.
            old_path = original_slot_paths[key]
            meta = get_commons_metadata(session, item, args.max_width)
            dest = old_path.with_suffix(meta["ext"])
            if do_apply and image_host_rate_limited:
                raise CommonsRateLimitError(
                    "Skipped image download because Wikimedia's image host was rate-limiting earlier candidates; original retained."
                )
            body = (
                fetch_image_bytes(
                    session,
                    meta,
                    retries=args.download_retries,
                    retry_base_seconds=args.retry_base_seconds,
                )
                if do_apply else None
            )

            prepared[key] = meta
            replacement_paths[key] = dest
            if do_apply:
                downloaded[key] = body
            valid_replacement_items.append(item)
            author_label = meta["author"] + (" [reviewed page override]" if item.get("author_override") else "")
            print(f"[{number:02d}/{len(replacement_items):02d}] {item['driver']} / {item['slot']}: {meta['commons_title']} | {author_label} | {meta['license']} | {meta['width']}x{meta['height']}")
        except CommonsRateLimitError as exc:
            image_host_rate_limited = True
            message = f"{type(exc).__name__}: {exc}"
            validation_errors.append({"item": item, "error": message})
            print(f"[{number:02d}/{len(replacement_items):02d}] [SKIP] {item['driver']} / {item['slot']}: {message}")
        except Exception as exc:
            message = f"{type(exc).__name__}: {exc}"
            validation_errors.append({"item": item, "error": message})
            print(f"[{number:02d}/{len(replacement_items):02d}] [SKIP] {item['driver']} / {item['slot']}: {message}")
        finally:
            time.sleep(max(0, args.delay))

    # Keep the original plan intact for reporting, but apply only candidates
    # that passed Commons metadata checks (and image download checks in --apply).
    effective_plan = dict(plan)
    effective_plan["replacements"] = valid_replacement_items

    if do_apply and validation_errors:
        for failure in validation_errors:
            item = failure["item"]
            key = (item["scope"], item["slug"], item["slot"])
            report_row = row_for(report_rows, *key)
            report_row["Status"] = "REPLACEMENT SKIPPED - ORIGINAL RETAINED"
            report_row["Error"] = failure["error"]
            audit_row = audit_rows[row_index(audit_rows, *key)]
            audit_row["Visual Audit Status"] = "REPLACEMENT SKIPPED - ORIGINAL RETAINED"
            audit_row["Visual Finding"] = failure["error"]
            audit_row["Recommended Action"] = "Select a replacement with verifiable author and licence metadata; existing image retained."

    # Confirm every swap source exists and has the same extension so bytes are never mislabelled.
    swap_file_pairs = []
    for swap in plan.get("swaps", []):
        row_a = row_for(report_rows, swap["scope"], swap["slug"], swap["slot_a"])
        row_b = row_for(report_rows, swap["scope"], swap["slug"], swap["slot_b"])
        path_a, path_b = slot_path(row_a), slot_path(row_b)
        if not path_a.is_file() or not path_b.is_file():
            raise FileNotFoundError(f"Cannot swap missing files: {path_a} / {path_b}")
        if path_a.suffix.lower() != path_b.suffix.lower():
            raise ValueError(f"Cannot safely swap different file extensions: {path_a} / {path_b}")
        swap_file_pairs.append((swap, row_a, row_b, path_a, path_b))
        print(f"[SWAP] {swap['driver']}: {swap['slot_a']} ↔ {swap['slot_b']}")

    for removal in plan.get("remove_gallery_slots", []):
        print(f"[REMOVE] {removal['driver']} / {removal['slot']}: {removal['reason']}")

    if not do_apply:
        if validation_errors:
            print(f"\nValidation summary: {len(valid_replacement_items)}/{len(replacement_items)} replacements passed; {len(validation_errors)} were skipped.")
            print("Skipped candidates are not approved for use. Pick an alternative with verifiable attribution/licence metadata.")
        else:
            print(f"\nValidation summary: all {len(valid_replacement_items)} replacements passed.")
        print("Dry-run complete. No files, CSVs, or Firestore documents were changed.")
        print("Run with --apply only after reviewing the exact titles, authors, and licences above.")
        return 0

    # Read old file bytes for swaps and construct all changes before the first write.
    swap_bytes = [(path_a.read_bytes(), path_b.read_bytes()) for _, _, _, path_a, path_b in swap_file_pairs]

    # Update source metadata rows for swaps, preserving the slot/path fields.
    metadata_fields = ["Status", "Commons File", "Source URL", "Attribution", "License", "License URL", "Description", "Matched Query"]
    swap_report_snapshots = {}
    for swap, row_a, row_b, path_a, path_b in swap_file_pairs:
        key_a = (swap["scope"], swap["slug"], swap["slot_a"])
        key_b = (swap["scope"], swap["slug"], swap["slot_b"])
        swap_report_snapshots[key_a] = {field: row_a.get(field, "") for field in metadata_fields}
        swap_report_snapshots[key_b] = {field: row_b.get(field, "") for field in metadata_fields}
        for field in metadata_fields[1:]:
            row_a[field] = swap_report_snapshots[key_b][field]
            row_b[field] = swap_report_snapshots[key_a][field]
        row_a["Status"] = "SWAPPED - SAME DRIVER"
        row_b["Status"] = "SWAPPED - SAME DRIVER"
        row_a["Error"] = row_b["Error"] = ""

        m_a = row_for(manifest_rows, swap["scope"], swap["slug"], swap["slot_a"])
        m_b = row_for(manifest_rows, swap["scope"], swap["slug"], swap["slot_b"])
        for field in ["Selected Image URL", "Attribution", "License", "Source URL", "License URL", "Caption"]:
            m_a[field], m_b[field] = m_b.get(field, ""), m_a.get(field, "")
        m_a["Local Image Path"] = backend_relative_path(path_a)
        m_b["Local Image Path"] = backend_relative_path(path_b)

        a_idx = row_index(audit_rows, swap["scope"], swap["slug"], swap["slot_a"])
        b_idx = row_index(audit_rows, swap["scope"], swap["slug"], swap["slot_b"])
        audit_rows[a_idx]["Visual Audit Status"] = f"FIXED - SWAPPED WITH {swap['slot_b']}"
        audit_rows[a_idx]["Visual Finding"] = swap["reason"]
        audit_rows[a_idx]["Recommended Action"] = "Same-driver image moved into this slot."
        audit_rows[b_idx]["Visual Audit Status"] = f"FIXED - SWAPPED WITH {swap['slot_a']}"
        audit_rows[b_idx]["Visual Finding"] = swap["reason"]
        audit_rows[b_idx]["Recommended Action"] = "Same-driver image moved into this slot."

    # Write new Commons metadata to report and uploader manifest.
    for item in effective_plan.get("replacements", []):
        key = (item["scope"], item["slug"], item["slot"])
        meta, path = prepared[key], replacement_paths[key]
        report_row = row_for(report_rows, *key)
        update_row_from_metadata(report_row, meta, path, "REPLACED - VERIFIED COMMONS")
        manifest_row = row_for(manifest_rows, *key)
        update_manifest_row(manifest_row, meta, path)
        audit_row = audit_rows[row_index(audit_rows, *key)]
        audit_row["Visual Audit Status"] = "FIXED - LICENSED COMMONS REPLACEMENT"
        audit_row["Visual Finding"] = item["reason"]
        audit_row["Recommended Action"] = f"Replaced with {meta['commons_title']} ({meta['license']})."

    # Align every manifest Local Image Path with the actual frontend/public image library.
    for manifest_row in manifest_rows:
        key = (manifest_row.get("Media Scope"), manifest_row.get("Driver Slug"), manifest_row.get("Image Slot"))
        report_row = next((r for r in report_rows if (r.get("Media Scope"), r.get("Driver Slug"), r.get("Image Slot")) == key), None)
        if report_row and report_row.get("Local File"):
            local_path = (ROOT / report_row["Local File"].replace("\\", "/")).resolve()
            if ROOT.resolve() in local_path.parents:
                manifest_row["Local Image Path"] = backend_relative_path(local_path)

    # Mark removals in metadata reports. Disk files remain in place for safety/rollback.
    for item in plan.get("remove_gallery_slots", []):
        key = (item["scope"], item["slug"], item["slot"])
        report_row = row_for(report_rows, *key)
        report_row["Status"] = "REMOVED - NOT DISPLAYED IN GALLERY"
        report_row["Error"] = item["reason"]
        audit_row = audit_rows[row_index(audit_rows, *key)]
        audit_row["Visual Audit Status"] = "REMOVED FROM GALLERY"
        audit_row["Visual Finding"] = item["reason"]
        audit_row["Recommended Action"] = "Removed from the Firestore gallery list; original local file retained."

    # Stage download paths and compute a complete backup before mutating anything.
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    backup_dir = ROOT / "data" / "driver_image_repair_backups" / timestamp
    touched_files = {DOWNLOAD_REPORT, MANIFEST, AUDIT_REPORT}
    for _, _, _, path_a, path_b in swap_file_pairs:
        touched_files.update([path_a, path_b])
    for key, path in replacement_paths.items():
        old_path = original_slot_paths[key]
        touched_files.add(old_path)
        touched_files.add(path)

    backup_manifest = []
    backup_dir.mkdir(parents=True, exist_ok=True)
    for path in sorted(touched_files, key=lambda p: str(p)):
        if path.is_file():
            try:
                rel = path.relative_to(ROOT)
            except ValueError:
                rel = Path("external") / path.name
            backup_path = backup_dir / rel
            backup_path.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(path, backup_path)
            backup_manifest.append({"path": rel.as_posix(), "backup": backup_path.relative_to(backup_dir).as_posix()})
    (backup_dir / "BACKUP_MANIFEST.json").write_text(json.dumps(backup_manifest, indent=2), encoding="utf-8")

    # Read Firestore docs and prepare a single atomic batch before local writes.
    firestore_docs = {}
    if not args.skip_firestore:
        from dotenv import load_dotenv
        load_dotenv(ROOT / ".env", override=False)
        load_dotenv(BACKEND_DIR / ".env", override=False)
        sys.path.insert(0, str(BACKEND_DIR))
        from services.firestore_services import db
        firestore_docs = firestore_updates_from_plan(effective_plan, report_rows, prepared, replacement_paths, ROOT, db)
        firestore_before = {
            "createdAt": datetime.now(timezone.utc).isoformat(),
            "collection": "driver_media",
            "documents": [
                {
                    "documentId": f"{scope}-{slug}",
                    "exists": value["exists"],
                    "dataBeforeRepair": json_safe(value["before"]),
                }
                for (scope, slug), value in sorted(firestore_docs.items())
            ],
            "note": "Read-only snapshot of affected driver_media documents before repair. No drivers collection/ELO data included.",
        }
        (backup_dir / "FIRESTORE_BEFORE.json").write_text(
            json.dumps(firestore_before, indent=2, ensure_ascii=False), encoding="utf-8"
        )

    try:
        # Download replacements into their final public paths.
        for key, body in downloaded.items():
            destination = replacement_paths[key]
            destination.parent.mkdir(parents=True, exist_ok=True)
            temp = destination.with_suffix(destination.suffix + ".repair-part")
            temp.write_bytes(body)
            temp.replace(destination)

        # Swap bytes between existing slots without altering file extensions.
        for (swap, row_a, row_b, path_a, path_b), (bytes_a, bytes_b) in zip(swap_file_pairs, swap_bytes):
            path_a.write_bytes(bytes_b)
            path_b.write_bytes(bytes_a)

        # Persist CSV updates after image writes.
        save_csv(DOWNLOAD_REPORT, report_rows, report_fields)
        save_csv(MANIFEST, manifest_rows, manifest_fields)
        save_csv(AUDIT_REPORT, audit_rows, audit_fields)

        if not args.skip_firestore:
            batch = db.batch()
            for value in firestore_docs.values():
                batch.set(value["ref"], value["data"], merge=True)
            batch.commit()
            print(f"[FIRESTORE] Updated {len(firestore_docs)} driver_media documents in one batch.")
        else:
            print("[WARNING] Firestore sync was skipped. Local images and CSVs changed; run again without --skip-firestore to sync metadata.")

    except Exception:
        print("[ERROR] Apply failed; restoring local files and CSVs from backup…", file=sys.stderr)
        for entry in backup_manifest:
            original = ROOT / entry["path"]
            backup_path = backup_dir / entry["backup"]
            if backup_path.exists():
                original.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(backup_path, original)
        raise

    print("\nApply completed.")
    print(f"Backup: {backup_dir}")
    print(f"Commons replacements written: {len(downloaded)}")
    print(f"Commons replacements skipped (original retained): {len(validation_errors)}")
    print(f"Same-driver swaps completed: {len(swap_file_pairs)}")
    print(f"Gallery slots removed from Firestore: {len(plan.get('remove_gallery_slots', []))}")
    print("No driver statistics, ELO values, or drivers.imageurl fields were changed.")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except KeyboardInterrupt:
        raise SystemExit("Cancelled by user; no incomplete download should be committed.")
