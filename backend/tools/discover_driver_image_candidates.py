"""Find reviewable Wikimedia Commons candidates for TrackSide's driver image manifest.

This script does not download images or write to Firebase. It searches each
manifest query through the Wikimedia Commons API and exports candidate File
pages, preview URLs, author details and licence metadata for human review.

After selecting an image, copy its Commons File Page URL into the matching
manifest row's `Selected Image URL` column. Then run upload_driver_images.py.
"""
from __future__ import annotations

import argparse
import csv
import html
import os
import re
import sys
import time
from pathlib import Path
from urllib.parse import parse_qs, quote, unquote_plus, urlparse

import requests

BACKEND_DIR = Path(__file__).resolve().parents[1]
PROJECT_ROOT = BACKEND_DIR.parent
DEFAULT_MANIFEST = PROJECT_ROOT / "data" / "driver_media_upload_manifest.csv"
DEFAULT_OUTPUT = PROJECT_ROOT / "data" / "driver_image_candidates.csv"
COMMONS_API = "https://commons.wikimedia.org/w/api.php"

OUTPUT_FIELDS = [
    "Manifest Row", "Media Scope", "Driver", "Image Slot", "Query",
    "Candidate Rank", "Commons File Page URL", "Preview URL",
    "Direct Image URL", "Attribution", "License", "License URL",
    "Image Description", "Width", "Height",
]


def clean_html(value: str) -> str:
    value = re.sub(r"<br\s*/?>", " ", str(value or ""), flags=re.I)
    value = re.sub(r"<[^>]+>", " ", value)
    return re.sub(r"\s+", " ", html.unescape(value)).strip()


def row_value(row: dict, *names: str) -> str:
    for name in names:
        value = str(row.get(name, "") or "").strip()
        if value:
            return value
    return ""


def search_query_for_row(row: dict) -> str:
    query = row_value(row, "Query")
    if query:
        return query
    search_url = row_value(row, "Wikimedia Commons Search URL")
    parsed = urlparse(search_url)
    values = parse_qs(parsed.query)
    return unquote_plus((values.get("search") or [""])[0]).strip()


def commons_file_page_url(title: str, image_info: dict) -> str:
    description_url = image_info.get("descriptionurl")
    if description_url:
        return description_url
    normalized_title = title.replace(" ", "_")
    return f"https://commons.wikimedia.org/wiki/{quote(normalized_title, safe='():,') }"


def request_candidates(session: requests.Session, query: str, count: int) -> list[dict]:
    params = {
        "action": "query",
        "generator": "search",
        "gsrsearch": query,
        "gsrnamespace": 6,
        "gsrlimit": count,
        "prop": "imageinfo",
        "iiprop": "url|extmetadata",
        "iiurlwidth": 1400,
        "format": "json",
        "formatversion": 2,
    }

    last_error = None
    for attempt in range(4):
        try:
            response = session.get(COMMONS_API, params=params, timeout=(10, 40))
            if response.status_code == 429 or response.status_code >= 500:
                wait = min(2 ** (attempt + 1), 12)
                time.sleep(wait)
                continue
            response.raise_for_status()
            payload = response.json()
            if payload.get("error"):
                raise RuntimeError(payload["error"].get("info") or "Commons API returned an error")
            pages = payload.get("query", {}).get("pages", []) or []
            candidates = []
            for page in pages:
                image_info = (page.get("imageinfo") or [None])[0]
                if not image_info:
                    continue
                ext = image_info.get("extmetadata") or {}
                artist = clean_html((ext.get("Artist") or {}).get("value", ""))
                credit = clean_html((ext.get("Credit") or {}).get("value", ""))
                short_license = clean_html((ext.get("LicenseShortName") or {}).get("value", ""))
                usage_terms = clean_html((ext.get("UsageTerms") or {}).get("value", ""))
                license_url = clean_html((ext.get("LicenseUrl") or {}).get("value", ""))
                description = clean_html((ext.get("ImageDescription") or {}).get("value", ""))
                candidates.append({
                    "Commons File Page URL": commons_file_page_url(page.get("title", ""), image_info),
                    "Preview URL": image_info.get("thumburl") or image_info.get("url", ""),
                    "Direct Image URL": image_info.get("url", ""),
                    "Attribution": artist or credit,
                    "License": short_license or usage_terms,
                    "License URL": license_url,
                    "Image Description": description,
                    "Width": image_info.get("width", ""),
                    "Height": image_info.get("height", ""),
                })
            return candidates
        except (requests.RequestException, ValueError, RuntimeError) as exc:
            last_error = exc
            if attempt < 3:
                time.sleep(min(2 ** (attempt + 1), 12))

    raise RuntimeError(f"Commons search failed after retries: {last_error}")


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Find Wikimedia Commons image candidates for TrackSide's driver image manifest."
    )
    parser.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--limit-per-query", type=int, default=3,
                        help="Number of candidates to save per image prompt (1-10).")
    parser.add_argument("--max-queries", type=int, default=0,
                        help="Optional cap for a quick test; 0 processes the full manifest.")
    parser.add_argument("--delay", type=float, default=0.2,
                        help="Pause between Commons API searches in seconds (default: 0.2).")
    args = parser.parse_args()

    if not 1 <= args.limit_per_query <= 10:
        parser.error("--limit-per-query must be between 1 and 10.")
    if args.max_queries < 0 or args.delay < 0:
        parser.error("--max-queries and --delay cannot be negative.")
    if not args.manifest.is_file():
        raise SystemExit(f"Manifest not found: {args.manifest}")

    with args.manifest.open("r", encoding="utf-8-sig", newline="") as file:
        manifest_rows = list(csv.DictReader(file))
    if not manifest_rows:
        raise SystemExit("The manifest contains no rows.")

    if args.max_queries:
        manifest_rows = manifest_rows[:args.max_queries]

    contact = os.getenv("TRACKSIDE_MEDIA_CONTACT", "").strip()
    user_agent = "TrackSideDriverMediaReview/1.0"
    if contact:
        user_agent += f" ({contact})"
    else:
        user_agent += " (local Formula One media review tool)"

    session = requests.Session()
    session.headers.update({"User-Agent": user_agent, "Accept": "application/json"})
    output_rows: list[dict] = []
    failed = 0

    print(f"Manifest rows to search: {len(manifest_rows)}")
    print(f"Candidates per query: {args.limit_per_query}")
    print("Searching Commons API only. No images are downloaded and Firebase is not contacted.")

    for index, row in enumerate(manifest_rows, start=2):
        query = search_query_for_row(row)
        if not query:
            failed += 1
            print(f"[SKIP] CSV row {index}: no query text")
            continue
        try:
            candidates = request_candidates(session, query, args.limit_per_query)
            for rank, candidate in enumerate(candidates, start=1):
                output_rows.append({
                    "Manifest Row": index,
                    "Media Scope": row_value(row, "Media Scope", "Scope"),
                    "Driver": row_value(row, "Driver"),
                    "Image Slot": row_value(row, "Image Slot", "Slot"),
                    "Query": query,
                    "Candidate Rank": rank,
                    **candidate,
                })
            if not candidates:
                failed += 1
                print(f"[NO RESULTS] {row_value(row, 'Driver')} / {row_value(row, 'Image Slot')}")
        except Exception as exc:  # Keep processing the remaining driver prompts.
            failed += 1
            print(f"[ERROR] {row_value(row, 'Driver')} / {row_value(row, 'Image Slot')}: {exc}")

        if index % 20 == 0 or index == len(manifest_rows) + 1:
            print(f"Processed {index - 1}/{len(manifest_rows)} rows; candidates: {len(output_rows)}; failed/no-result: {failed}")
        if args.delay:
            time.sleep(args.delay)

    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("w", encoding="utf-8-sig", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=OUTPUT_FIELDS, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(output_rows)

    print(f"Saved {len(output_rows)} candidates to: {args.output}")
    print("Review the preview and licence fields. Copy the selected Commons File Page URL into the matching manifest row's Selected Image URL column.")
    print("A search result is not automatically approved for use; confirm the image identity and licence before uploading.")
    return 0 if output_rows else 1


if __name__ == "__main__":
    raise SystemExit(main())
