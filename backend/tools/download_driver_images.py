"""Download one freely reusable Wikimedia Commons image for each TrackSide driver slot.

The CSV has one portrait plus five gallery prompts for each of 48 drivers (288 slots).
This script searches Wikimedia Commons, accepts only a conservative set of free licences,
downloads Commons thumbnails into frontend/public/driver-images, and optionally merges
those local public URLs + attribution metadata into Firestore's separate driver_media
collection. It never edits the existing drivers collection.

Default mode is a dry run: searches Commons and writes a CSV report only.
Use --apply to download files and write Firestore metadata.
"""
from __future__ import annotations

import argparse
import csv
import html
import json
import mimetypes
import os
import re
import sys
import time
import unicodedata
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.parse import quote

import requests

BACKEND_DIR = Path(__file__).resolve().parents[1]
PROJECT_ROOT = BACKEND_DIR.parent
DEFAULT_MANIFEST = PROJECT_ROOT / "data" / "driver_media_upload_manifest.csv"
DEFAULT_OUTPUT_DIR = PROJECT_ROOT / "frontend" / "public" / "driver-images"
DEFAULT_REPORT = PROJECT_ROOT / "data" / "driver_image_download_report.csv"
COMMONS_API = "https://commons.wikimedia.org/w/api.php"
USER_AGENT = "TrackSideDriverImageDownloader/1.0 (Formula One media library; respectful bulk API client)"
MAX_IMAGE_BYTES = 18 * 1024 * 1024
ALLOWED_MIME = {"image/jpeg", "image/png", "image/webp"}
REPORT_FIELDS = [
    "Media Scope", "Driver", "Driver Slug", "Image Slot", "Query", "Status",
    "Commons File", "Source URL", "Local File", "Local URL", "Attribution",
    "License", "License URL", "Description", "Matched Query", "Searches", "Pages", "Licensed Candidates", "Identity Matches", "Error",
]


def clean_html(value: Any) -> str:
    value = re.sub(r"<br\s*/?>", " ", str(value or ""), flags=re.I)
    value = re.sub(r"<[^>]+>", " ", value)
    return re.sub(r"\s+", " ", html.unescape(value)).strip()


def norm(value: str) -> str:
    value = unicodedata.normalize("NFKD", str(value or "").casefold())
    value = "".join(ch for ch in value if not unicodedata.combining(ch))
    return re.sub(r"[^a-z0-9]+", " ", value).strip()


def slugify(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", norm(value)).strip("-")


def row_value(row: dict, *names: str) -> str:
    for name in names:
        value = str(row.get(name, "") or "").strip()
        if value:
            return value
    return ""


def infer_scope(row: dict) -> str:
    scope = row_value(row, "Media Scope", "Scope").lower()
    if scope in {"current", "legacy"}:
        return scope
    category = row_value(row, "Category").lower()
    if "legacy" in category:
        return "legacy"
    if "current" in category:
        return "current"
    raise ValueError(f"Cannot determine scope for {row_value(row, 'Driver')!r}")


def infer_slot(row: dict) -> str:
    slot = row_value(row, "Image Slot", "Slot").lower()
    if slot == "profile" or re.fullmatch(r"gallery-[1-5]", slot):
        return slot
    query_type = row_value(row, "Query Type")
    if query_type == "Profile Picture Reference":
        return "profile"
    match = re.search(r"Non-Profile Image\s*(\d+)", query_type, flags=re.I)
    if match and 1 <= int(match.group(1)) <= 5:
        return f"gallery-{int(match.group(1))}"
    raise ValueError(f"Unknown image slot for {query_type!r}")


def is_allowed_license(name: str, usage_terms: str, license_url: str = "", copyrighted: str = "") -> bool:
    """Allow CC0, Public Domain, CC BY and CC BY-SA; reject NC/ND variants.

    Commons pages expose several equivalent strings, e.g. "CC BY-SA 4.0" and
    "Creative Commons Attribution-ShareAlike 4.0 International". Match both
    display labels and the canonical licence URL, while explicitly rejecting
    non-commercial and no-derivatives terms first.
    """
    values = [str(value or "").strip() for value in (name, usage_terms, license_url)]
    flattened = " ".join(values).casefold().replace("_", " ")
    flattened = re.sub(r"\s+", " ", flattened)

    # Do not accidentally allow CC BY-NC / CC BY-ND when checking broad terms.
    if re.search(r"\b(?:nc|nd)\b|non[ -]?commercial|no[ -]?derivatives|non[ -]?derivative", flattened):
        return False

    # Trust the canonical Creative Commons URL when it explicitly declares
    # an allowed licence and version.
    url = (license_url or "").strip().casefold()
    if re.match(r"^https?://creativecommons\.org/licenses/(?:by|by-sa)/\d+(?:\.\d+)?/?(?:$|[?#])", url):
        return True
    if re.match(r"^https?://creativecommons\.org/publicdomain/zero/\d+(?:\.\d+)?/?(?:$|[?#])", url):
        return True

    # Commons sets Copyrighted=False for public-domain files.
    if str(copyrighted or "").strip().casefold() in {"false", "0", "no"}:
        return True

    # Public-domain indicators.
    labels = [re.sub(r"<[^>]+>", " ", value).casefold() for value in values]
    for label in labels:
        label = re.sub(r"\s+", " ", html.unescape(label)).strip()
        if re.search(r"\bpublic domain\b|\bpd(?:-old|-art|-self)?\b", label):
            return True
        if re.search(r"\bcc0\b", label):
            return True

    # CC BY and CC BY-SA shorthand (spaces/hyphens vary by Commons template).
    for label in labels:
        label = re.sub(r"[-_]+", " ", label)
        label = re.sub(r"\s+", " ", html.unescape(label)).strip()
        if re.search(r"\bcc\s*by\s*(?:sa\s*)?\d(?:\.\d+)?\b", label):
            return True
        if re.search(r"\bcreative commons\b.*\battribution(?:\s*share[ -]?alike|\s+share[ -]?alike)?\b.*\b\d(?:\.\d+)?\b", label):
            return True
        if re.search(r"\battribution(?:\s*share[ -]?alike|\s+share[ -]?alike)?\b.*\b\d(?:\.\d+)?\b", label):
            return True
    return False


NAME_ALIASES = {
    "kimi antonelli": ["Andrea Kimi Antonelli"],
    "nico hulkenberg": ["Nico Hülkenberg", "Nico Hulkenberg"],
    "carlos sainz": ["Carlos Sainz Jr", "Carlos Sainz, Jr."],
    "ayrton senna": ["Ayrton Senna da Silva"],
    "michael schumacher": ["Michael Schumacher"],
}


def has_driver_identity(driver_name: str, title: str, description: str) -> bool:
    """Check driver identity, accepting a surname-only F1 file title as a fallback.

    Commons file titles often omit a driver's given name (for example, "... Nr. 12
    Antonelli.jpg"). A surname plus explicit F1/Grand Prix context is therefore
    accepted, while a bare surname match is not.
    """
    parts = norm(driver_name).split()
    if not parts:
        return False
    if parts[-1] in {"jr", "sr", "ii", "iii", "iv"} and len(parts) > 1:
        parts = parts[:-1]
    haystack = f" {norm(title)} {norm(description)} "
    surname = parts[-1]
    first = parts[0]
    full_name = " ".join(parts)
    if full_name and f" {full_name} " in haystack:
        return True
    if len(parts) >= 2 and f" {first} " in haystack and f" {surname} " in haystack:
        return True
    racing_context = (
        " f1 ", " formula 1 ", " formula one ", " grand prix ",
        " mercedes amg ", " mclaren ", " red bull ", " ferrari ",
        " aston martin ", " alpine ", " williams ", " sauber ",
        " sauber f1 ", " haas ", " toro rosso ", " racing point ",
        " renault f1 ", " lotus f1 ", " jordan grand prix ",
    )
    return f" {surname} " in haystack and any(term in haystack for term in racing_context)


def candidate_score(driver: str, query: str, title: str, description: str, result_index: int) -> int:
    parts = norm(driver).split()
    if parts and parts[-1] in {"jr", "sr", "ii", "iii", "iv"} and len(parts) > 1:
        parts = parts[:-1]
    haystack = f" {norm(title)} {norm(description)} "
    score = max(0, 30 - result_index)
    if parts and f" {parts[-1]} " in haystack:
        score += 100
    if len(parts) >= 2 and " ".join(parts) in haystack:
        score += 80
    if parts and f" {parts[0]} " in haystack:
        score += 15
    # Prefer candidates related to the supplied gallery prompt where metadata permits.
    stop = {"formula", "one", "f1", "the", "and", "for", "with", "from", "portrait", "photo", "image"}
    query_terms = [token for token in norm(query).split() if token not in stop and token not in parts]
    score += sum(5 for token in set(query_terms) if f" {token} " in haystack)
    return score


def search_variants(query: str, driver: str) -> list[str]:
    """Use the supplied prompt first, then progressively broader Commons searches."""
    variants = [query, f"{driver} Formula One", f"{driver} F1"]
    for alias in NAME_ALIASES.get(norm(driver), []):
        variants.extend([f"{alias} Formula One", f"{alias} F1"])
    # A final name-only query often finds Commons files whose captions omit the requested scene.
    variants.append(driver)
    unique = []
    seen = set()
    for value in variants:
        key = norm(value)
        if key and key not in seen:
            seen.add(key)
            unique.append(value)
    return unique


def fetch_candidates(
    session: requests.Session,
    query: str,
    driver: str,
    limit: int,
    width: int,
    debug: bool = False,
) -> tuple[list[dict], dict]:
    diagnostics = {
        "searches": 0, "pages": 0, "with_imageinfo": 0,
        "allowed_mime": 0, "allowed_license": 0, "identity_match": 0,
        "sample_mime": "", "sample_license_short_name": "",
        "sample_usage_terms": "", "sample_license_url": "",
        "sample_extmetadata_keys": "", "sample_imageinfo_keys": "",
    }
    by_title: dict[str, dict] = {}
    last_error = None
    for search_query in search_variants(query, driver):
        params = {
            "action": "query",
            "generator": "search",
            "gsrsearch": search_query,
            "gsrnamespace": 6,
            "gsrlimit": max(limit, 20),
            "prop": "imageinfo|categories",
            # MediaWiki returns only the fields explicitly requested in iiprop.
            # Request mime and thumbmime; otherwise our image-type filter rejects
            # every result because the fields are absent from imageinfo.
            "iiprop": "url|mime|thumbmime|mediatype|extmetadata",
            "iiurlwidth": width,
            "cllimit": 50,
            "format": "json",
            "formatversion": 2,
        }
        diagnostics["searches"] += 1
        for attempt in range(4):
            try:
                response = session.get(COMMONS_API, params=params, timeout=(12, 45))
                if response.status_code == 429 or response.status_code >= 500:
                    time.sleep(min(2 ** (attempt + 1), 15))
                    continue
                response.raise_for_status()
                payload = response.json()
                if payload.get("error"):
                    raise RuntimeError(payload["error"].get("info", "Commons API error"))
                pages = payload.get("query", {}).get("pages", []) or []
                diagnostics["pages"] += len(pages)
                for index, page in enumerate(pages):
                    info = (page.get("imageinfo") or [None])[0]
                    if not info:
                        continue
                    diagnostics["with_imageinfo"] += 1
                    mime = str(info.get("thumbmime") or info.get("mime") or "").lower().strip()
                    if not diagnostics["sample_imageinfo_keys"]:
                        diagnostics["sample_mime"] = mime or "<missing>"
                        diagnostics["sample_imageinfo_keys"] = ",".join(sorted(info.keys()))
                    if mime not in ALLOWED_MIME:
                        continue
                    diagnostics["allowed_mime"] += 1
                    meta = info.get("extmetadata") or {}
                    license_name = clean_html((meta.get("LicenseShortName") or {}).get("value", ""))
                    usage_terms = clean_html((meta.get("UsageTerms") or {}).get("value", ""))
                    license_url = clean_html((meta.get("LicenseUrl") or {}).get("value", ""))
                    copyrighted = clean_html((meta.get("Copyrighted") or {}).get("value", ""))
                    if not diagnostics["sample_license_short_name"]:
                        diagnostics["sample_license_short_name"] = license_name
                        diagnostics["sample_usage_terms"] = usage_terms
                        diagnostics["sample_license_url"] = license_url
                        diagnostics["sample_extmetadata_keys"] = ",".join(sorted(meta.keys()))
                    if not is_allowed_license(license_name, usage_terms, license_url, copyrighted):
                        continue
                    diagnostics["allowed_license"] += 1
                    description = clean_html((meta.get("ImageDescription") or {}).get("value", ""))
                    # Categories are returned by prop=categories; they are not a
                    # dependable extmetadata field. Include them in identity checks.
                    categories = " ".join(
                        str(category.get("title", ""))
                        for category in (page.get("categories") or [])
                        if isinstance(category, dict)
                    )
                    title = str(page.get("title", ""))
                    full_description = f"{description} {categories}"
                    if not has_driver_identity(driver, title, full_description):
                        continue
                    diagnostics["identity_match"] += 1
                    image_url = info.get("thumburl") or info.get("url")
                    if not image_url:
                        continue
                    candidate = {
                        "title": title,
                        "image_url": image_url,
                        "source_url": info.get("descriptionurl") or f"https://commons.wikimedia.org/wiki/{quote(title.replace(' ', '_'), safe=':')}",
                        "attribution": clean_html((meta.get("Artist") or {}).get("value", "")) or clean_html((meta.get("Credit") or {}).get("value", "")),
                        "license": license_name or usage_terms,
                        "license_url": license_url,
                        "description": full_description,
                        "mime": mime,
                        "score": candidate_score(driver, query, title, full_description, index),
                        "matched_query": search_query,
                    }
                    prior = by_title.get(title)
                    if prior is None or candidate["score"] > prior["score"]:
                        by_title[title] = candidate
                break
            except (requests.RequestException, ValueError, RuntimeError) as exc:
                last_error = exc
                if attempt < 3:
                    time.sleep(min(2 ** (attempt + 1), 15))
        if debug:
            print(
                f"      query={search_query!r}: pages={diagnostics['pages']}, "
                f"imageinfo={diagnostics['with_imageinfo']}, "
                f"mime_ok={diagnostics['allowed_mime']}, "
                f"licensed={diagnostics['allowed_license']}, "
                f"identity={diagnostics['identity_match']}, "
                f"unique_candidates={len(by_title)}"
            )
            if diagnostics["sample_extmetadata_keys"]:
                print(
                    "      sample metadata: "
                    f"mime={diagnostics['sample_mime']!r}; "
                    f"LicenseShortName={diagnostics['sample_license_short_name']!r}; "
                    f"UsageTerms={diagnostics['sample_usage_terms']!r}; "
                    f"LicenseUrl={diagnostics['sample_license_url']!r}; "
                    f"imageinfo_keys={diagnostics['sample_imageinfo_keys']}; "
                    f"extmetadata_keys={diagnostics['sample_extmetadata_keys']}"
                )
        # Stop broadening once Commons has returned a healthy pool of unique images.
        if len(by_title) >= min(6, limit):
            break
    if not by_title and last_error and diagnostics["pages"] == 0:
        raise RuntimeError(f"Commons search failed after retries: {last_error}")
    return sorted(by_title.values(), key=lambda item: item["score"], reverse=True), diagnostics

def extension_for(mime: str) -> str:
    return {"image/jpeg": ".jpg", "image/png": ".png", "image/webp": ".webp"}.get(mime, ".img")


def download_image(session: requests.Session, url: str, destination: Path) -> str:
    destination.parent.mkdir(parents=True, exist_ok=True)
    temp = destination.with_suffix(destination.suffix + ".part")
    total = 0
    try:
        with session.get(url, stream=True, timeout=(15, 90)) as response:
            response.raise_for_status()
            content_type = response.headers.get("Content-Type", "").split(";", 1)[0].lower()
            if content_type not in ALLOWED_MIME:
                raise ValueError(f"Expected an image, server returned {content_type or 'unknown content type'}")
            with temp.open("wb") as file:
                for chunk in response.iter_content(chunk_size=128 * 1024):
                    if not chunk:
                        continue
                    total += len(chunk)
                    if total > MAX_IMAGE_BYTES:
                        raise ValueError(f"Image exceeds {MAX_IMAGE_BYTES // (1024 * 1024)} MB limit")
                    file.write(chunk)
        if total < 1024:
            raise ValueError("Downloaded file is unexpectedly small")
        temp.replace(destination)
        return content_type
    except Exception:
        temp.unlink(missing_ok=True)
        raise


def merge_firestore_documents(records: list[dict]) -> None:
    # Import after downloads so a local-only run does not need Firebase credentials.
    sys.path.insert(0, str(BACKEND_DIR))
    from services.firestore_services import db

    grouped: dict[tuple[str, str], list[dict]] = defaultdict(list)
    for record in records:
        grouped[(record["scope"], record["slug"])].append(record)

    for (scope, slug), items in grouped.items():
        ref = db.collection("driver_media").document(f"{scope}-{slug}")
        previous = ref.get().to_dict() or {}
        profile = previous.get("profileImage")
        gallery = {
            str(item.get("role")): item
            for item in (previous.get("galleryImages") or [])
            if isinstance(item, dict) and item.get("role")
        }
        for item in items:
            if item["role"] == "profile":
                profile = item
            else:
                gallery[item["role"]] = item
        ref.set({
            "driverName": items[0]["driverName"],
            "scope": scope,
            "driverSlug": slug,
            "profileImage": profile,
            "galleryImages": sorted(gallery.values(), key=lambda image: int(image.get("order", 0))),
            "imageHost": "local-static",
            "schemaVersion": 3,
            "updatedAt": datetime.now(timezone.utc).isoformat(),
        }, merge=True)
        print(f"[FIRESTORE] driver_media/{scope}-{slug} merged ({len(items)} new slot(s))")


def main() -> int:
    parser = argparse.ArgumentParser(description="Download TrackSide's 288 driver image slots from reusable Wikimedia Commons media.")
    parser.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT_DIR)
    parser.add_argument("--report", type=Path, default=DEFAULT_REPORT)
    parser.add_argument("--max-queries", type=int, default=0, help="Limit the number of query rows; use 6 for a one-driver test.")
    parser.add_argument("--candidate-limit", type=int, default=8, help="Commons candidates examined per query (1-20).")
    parser.add_argument("--max-width", type=int, default=1280, help="Thumbnail width in pixels (max 3840).")
    parser.add_argument("--delay", type=float, default=0.35, help="Delay between Commons searches in seconds.")
    parser.add_argument("--apply", action="store_true", help="Actually download local files and (unless --no-firestore) merge URLs into Firestore.")
    parser.add_argument("--no-firestore", action="store_true", help="Download files and report paths without writing Firestore.")
    parser.add_argument("--overwrite", action="store_true", help="Replace existing downloaded image files.")
    parser.add_argument("--verbose-search", action="store_true", help="Print search counts and sample raw licence metadata for each Commons search variant.")
    args = parser.parse_args()

    if not args.manifest.is_file():
        raise SystemExit(f"Manifest not found: {args.manifest}")
    if args.max_queries < 0 or not 1 <= args.candidate_limit <= 20 or not 320 <= args.max_width <= 3840 or args.delay < 0:
        parser.error("Invalid max-queries, candidate-limit, max-width or delay.")

    with args.manifest.open("r", encoding="utf-8-sig", newline="") as file:
        rows = list(csv.DictReader(file))
    if args.max_queries:
        rows = rows[:args.max_queries]
    if not rows:
        raise SystemExit("No manifest rows found.")

    args.output_dir = args.output_dir.resolve()
    args.report = args.report.resolve()
    args.report.parent.mkdir(parents=True, exist_ok=True)

    contact = os.getenv("TRACKSIDE_MEDIA_CONTACT", "").strip()
    user_agent = USER_AGENT + (f" ({contact})" if contact else "")
    session = requests.Session()
    session.headers.update({"User-Agent": user_agent, "Accept": "application/json,image/*;q=0.9,*/*;q=0.8"})

    print(f"Image slots to process: {len(rows)}")
    print(f"Mode: {'DOWNLOAD + FIRESTORE' if args.apply and not args.no_firestore else 'DOWNLOAD ONLY' if args.apply else 'DRY RUN'}")
    print("Source: Wikimedia Commons only; licence filter: CC0 / CC BY / CC BY-SA / Public Domain.")
    print("Identity matching uses file titles, descriptions AND Commons categories.")
    print("Commons API fields: url, mime, thumbmime, mediatype, extmetadata.")
    print("This downloads at most one image for each manifest row (288 maximum).")

    reports: list[dict] = []
    firestore_records: list[dict] = []
    downloaded = 0
    skipped = 0
    failed = 0
    seen_per_driver: dict[tuple[str, str], set[str]] = defaultdict(set)

    for index, row in enumerate(rows, start=1):
        driver = row_value(row, "Driver")
        query = row_value(row, "Query")
        try:
            scope = infer_scope(row)
            slug = row_value(row, "Driver Slug") or slugify(driver)
            slot = infer_slot(row)
            if not driver or not query or not slug:
                raise ValueError("Missing driver, query or driver slug")
            print(f"[{index}/{len(rows)}] {driver} / {slot}: searching Commons…")
            candidates, diagnostics = fetch_candidates(session, query, driver, args.candidate_limit, args.max_width, debug=args.verbose_search)
            chosen = next((item for item in candidates if item["image_url"] not in seen_per_driver[(scope, slug)]), None)
            if not chosen:
                skipped += 1
                reports.append({"Media Scope": scope, "Driver": driver, "Driver Slug": slug, "Image Slot": slot, "Query": query, "Status": "NO LICENSED MATCH", "Searches": diagnostics["searches"], "Pages": diagnostics["pages"], "Licensed Candidates": diagnostics["allowed_license"], "Identity Matches": diagnostics["identity_match"], "Error": "No result passed image-type, licence and driver-identity checks across fallback searches."})
                print(
                    f"    [SKIP] No match after {diagnostics['searches']} searches "
                    f"(pages={diagnostics['pages']}, imageinfo={diagnostics['with_imageinfo']}, "
                    f"mime_ok={diagnostics['allowed_mime']}, licensed={diagnostics['allowed_license']}, "
                    f"identity={diagnostics['identity_match']})."
                )
                continue

            ext = extension_for(chosen["mime"])
            filename = f"{slot}{ext}"
            destination = args.output_dir / scope / slug / filename
            local_url = f"/driver-images/{scope}/{slug}/{filename}"
            if destination.exists() and not args.overwrite:
                skipped += 1
                status = "EXISTS - REUSED"
                print(f"    [EXISTS] {destination}")
            elif args.apply:
                mime = download_image(session, chosen["image_url"], destination)
                downloaded += 1
                status = "DOWNLOADED"
                print(f"    [OK] {destination} ({mime})")
            else:
                status = "READY - DRY RUN"
                print(f"    [PLAN] {chosen['title']} [{chosen['license']}]")

            seen_per_driver[(scope, slug)].add(chosen["image_url"])
            order = 0 if slot == "profile" else int(slot.split("-")[-1])
            item = {
                "url": local_url,
                "caption": query,
                "attribution": chosen["attribution"],
                "sourceUrl": chosen["source_url"],
                "license": chosen["license"],
                "licenseUrl": chosen["license_url"],
                "role": slot,
                "order": order,
                "fileName": filename,
                "mimeType": chosen["mime"],
                "commonsTitle": chosen["title"],
            }
            if args.apply:
                firestore_records.append({
                    **item,
                    "scope": scope,
                    "slug": slug,
                    "driverName": driver,
                })
            reports.append({
                "Media Scope": scope,
                "Driver": driver,
                "Driver Slug": slug,
                "Image Slot": slot,
                "Query": query,
                "Status": status,
                "Commons File": chosen["title"],
                "Source URL": chosen["source_url"],
                "Local File": str(destination.relative_to(PROJECT_ROOT)).replace("\\", "/"),
                "Local URL": local_url,
                "Attribution": chosen["attribution"],
                "License": chosen["license"],
                "License URL": chosen["license_url"],
                "Description": chosen["description"],
                "Matched Query": chosen["matched_query"],
                "Searches": diagnostics["searches"],
                "Pages": diagnostics["pages"],
                "Licensed Candidates": diagnostics["allowed_license"],
                "Identity Matches": diagnostics["identity_match"],
            })
        except Exception as exc:
            failed += 1
            reports.append({"Media Scope": row_value(row, "Media Scope"), "Driver": driver, "Driver Slug": row_value(row, "Driver Slug"), "Image Slot": row_value(row, "Image Slot"), "Query": query, "Status": "ERROR", "Error": str(exc)})
            print(f"    [ERROR] {exc}")
        if args.delay:
            time.sleep(args.delay)

    with args.report.open("w", encoding="utf-8-sig", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=REPORT_FIELDS, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(reports)

    firestore_failed = False
    if args.apply and firestore_records and not args.no_firestore:
        try:
            merge_firestore_documents(firestore_records)
        except Exception as exc:
            firestore_failed = True
            print(f"[FIRESTORE ERROR] Local files were downloaded but URL indexing failed: {exc}")
            print("Rerun after fixing credentials/permissions; existing files will be reused and metadata merged.")

    print("\nSummary")
    print(f"  Query rows: {len(rows)}")
    print(f"  Downloaded: {downloaded}")
    print(f"  Skipped/no match/existing: {skipped}")
    print(f"  Errors: {failed}")
    print(f"  Report: {args.report}")
    print(f"  Image folder: {args.output_dir}")
    if not args.apply:
        print("Dry run only. No image files were downloaded and Firestore was not contacted.")
        print("Use --apply --max-queries 6 for a one-driver test after reviewing the report.")
    elif args.no_firestore:
        print("Download-only mode: Firestore was not modified.")
    if firestore_failed:
        return 2
    return 0 if failed == 0 else 2


if __name__ == "__main__":
    raise SystemExit(main())
