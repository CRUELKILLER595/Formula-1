#!/usr/bin/env python3
"""Review-first repair of 13 TrackSide legacy driver profile portraits.

Workflow (all commands run from the C:\\F1 repository root):
  1. discover: query Wikimedia Commons and write candidates.csv + review_candidates.html.
     No image files, source CSVs, or Firestore documents are changed.
  2. Set Use=YES for one chosen candidate per driver in candidates.csv.
  3. stage: download only those approvals into data/legacy_portrait_repair/staging.
     Live images, the upload manifest, and Firestore remain unchanged.
  4. Review staged_review.html and set Apply=YES for each staged image you accept
     in stage_report.csv.
  5. apply: dry-run by default. Add --apply to back up then replace local profile
     image files, update the matching manifest/report profile rows, and update
     ONLY profileImage + updatedAt in the 13 targeted driver_media documents.

Gallery images, other driver documents, drivers.imageurl, stats and ELO are never
modified. Existing image files are retained/backed up; if the selected image has
a different extension, the old extension remains on disk for rollback.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import html
import json
import os
import re
import shutil
import sys
import time
from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote, urlparse

try:
    import requests
except ImportError as exc:
    raise SystemExit(
        "This tool requires requests. Install it with:\n"
        "  ./env/Scripts/python.exe -m pip install requests"
    ) from exc

ROOT = Path(__file__).resolve().parents[2]
BACKEND = ROOT / "backend"
DATA = ROOT / "data"
WORK = DATA / "legacy_portrait_repair"
CANDIDATES_CSV = WORK / "candidates.csv"
REVIEW_HTML = WORK / "review_candidates.html"
STAGING = WORK / "staging"
STAGE_REPORT = WORK / "stage_report.csv"
STAGED_HTML = WORK / "staged_review.html"
MANIFEST = DATA / "driver_media_upload_manifest.csv"
DOWNLOAD_REPORT = DATA / "driver_image_download_report.csv"
PUBLIC_IMAGE_ROOT = ROOT / "frontend" / "public" / "driver-images"
COMMONS_API = "https://commons.wikimedia.org/w/api.php"
MAX_DOWNLOAD_BYTES = 24 * 1024 * 1024
ALLOWED_MIME_EXT = {
    "image/jpeg": ".jpg",
    "image/png": ".png",
    "image/webp": ".webp",
}

# Exactly the 13 drivers left after the 3 directory-card portrait reuses.
TARGET_SLUGS = {
    "alain-prost": "Alain Prost",
    "carlos-reutemann": "Carlos Reutemann",
    "damon-hill": "Damon Hill",
    "emerson-fittipaldi": "Emerson Fittipaldi",
    "gilles-villeneuve": "Gilles Villeneuve",
    "jim-clark": "Jim Clark",
    "jochen-rindt": "Jochen Rindt",
    "john-surtees": "John Surtees",
    "jules-bianchi": "Jules Bianchi",
    "kimi-raikkonen": "Kimi Raikkonen",
    "mika-hakkinen": "Mika Hakkinen",
    "nelson-piquet": "Nelson Piquet",
    "stirling-moss": "Stirling Moss",
}
ALIASES = {
    "kimi-raikkonen": ["Kimi Räikkönen", "Kimi Raikkonen"],
    "mika-hakkinen": ["Mika Häkkinen", "Mika Hakkinen"],
}
CANDIDATE_FIELDS = [
    "Candidate ID", "Scope", "Driver", "Driver Slug", "Slot", "Candidate Rank",
    "Use", "Search Provider", "Source Provider", "Title", "Attribution", "License",
    "License URL", "Preview URL", "Image URL", "Source URL", "Mime Type", "Width",
    "Height", "Identity Evidence", "Portrait Hint", "Query", "Notes",
]
STAGE_FIELDS = CANDIDATE_FIELDS + ["Apply", "Staged File", "Download Status", "Download Error", "SHA256"]


def utc_stamp() -> str:
    return datetime.now(timezone.utc).isoformat()


def file_stamp() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def norm(value: str) -> str:
    import unicodedata
    value = unicodedata.normalize("NFKD", str(value or ""))
    value = "".join(ch for ch in value if not unicodedata.combining(ch))
    return re.sub(r"[^a-z0-9]+", " ", value.lower()).strip()


def ext_value(metadata: dict, key: str) -> str:
    value = metadata.get(key) or {}
    if isinstance(value, dict):
        value = value.get("value", "")
    value = html.unescape(re.sub(r"<[^>]+>", " ", str(value)))
    return re.sub(r"\s+", " ", value).strip()


def licence_allowed(name: str) -> bool:
    value = norm(name)
    if any(x in value.split() for x in ("nc", "nd", "noncommercial", "noncommercially")):
        return False
    if "no derivative" in value or "no derivatives" in value:
        return False
    return (
        value.startswith("cc by")
        or value.startswith("creative commons attribution")
        or value.startswith("cc0")
        or value in {"pdm", "public domain"}
        or "public domain" in value
    )


def host(url: str) -> str:
    return (urlparse(url).hostname or "").lower()


def commons_page_url(title: str) -> str:
    return "https://commons.wikimedia.org/wiki/" + quote(title.replace(" ", "_"), safe="()_!,'-.")


def load_csv(path: Path) -> tuple[list[dict], list[str]]:
    if not path.is_file():
        raise FileNotFoundError(f"Required file not found: {path}")
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        return list(reader), list(reader.fieldnames or [])


def write_csv(path: Path, rows: list[dict], fields: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    with tmp.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)
    tmp.replace(path)


def extend_fields(fields: list[str], needed: list[str]) -> list[str]:
    result = list(fields)
    for name in needed:
        if name not in result:
            result.append(name)
    return result


def load_targets_from_manifest() -> dict[str, dict]:
    rows, _ = load_csv(MANIFEST)
    found: dict[str, dict] = {}
    for row in rows:
        if str(row.get("Media Scope", "")).strip().lower() != "legacy":
            continue
        slug = str(row.get("Driver Slug", "")).strip().lower()
        if slug not in TARGET_SLUGS or str(row.get("Image Slot", "")).strip().lower() != "profile":
            continue
        if slug in found:
            raise ValueError(f"Duplicate legacy profile row for {slug} in {MANIFEST}")
        found[slug] = {
            "scope": "legacy",
            "slug": slug,
            "name": str(row.get("Driver", "")).strip() or TARGET_SLUGS[slug],
            "manifest_row": row,
        }
    missing = set(TARGET_SLUGS) - set(found)
    if missing:
        raise ValueError("Missing legacy profile manifest rows: " + ", ".join(sorted(missing)))
    return found


def candidate_identity(driver: dict, title: str, description: str, categories: str) -> tuple[bool, str]:
    evidence = " ".join([title, description, categories])
    ne = norm(evidence)
    variants = [driver["name"], *ALIASES.get(driver["slug"], [])]
    for variant in variants:
        nv = norm(variant)
        if nv and nv in ne:
            # Nelson Piquet Jr is not the senior driver represented in this archive.
            if driver["slug"] == "nelson-piquet" and re.search(r"\b(jr|junior|son of)\b", ne):
                return False, "Possible Nelson Piquet Jr / son match; rejected automatically."
            return True, f"Full driver name appears in source metadata: {variant}"
    return False, "Full driver name not present in source metadata; excluded from candidate list."


def portrait_hint(title: str, description: str, width: int, height: int) -> tuple[int, str]:
    text = norm(title + " " + description)
    hints = ("portrait", "headshot", "face", "close up", "closeup", "interview", "press conference")
    hits = [word for word in hints if word in text]
    score = len(hits) * 2
    if width and height:
        ratio = width / height
        if 0.55 <= ratio <= 0.95:
            score += 3
        elif 0.95 < ratio <= 1.2:
            score += 2
        elif ratio <= 1.5:
            score += 1
    return score, ", ".join(hits) if hits else "No portrait keywords; verify the preview manually."


def session_for(contact: str) -> requests.Session:
    session = requests.Session()
    contact = (contact or os.getenv("TRACKSIDE_CONTACT", "")).strip()
    suffix = f" (contact: {contact})" if contact else " (local review utility; set TRACKSIDE_CONTACT for a contact URL/email)"
    session.headers.update({
        "User-Agent": "TrackSideLegacyPortraitRepair/1.0" + suffix,
        "Accept": "application/json, image/avif, image/webp, image/apng, image/*, */*;q=0.8",
    })
    return session


def search_driver(session: requests.Session, driver: dict, limit: int, delay: float) -> list[dict]:
    queries = []
    for name in [driver["name"], *ALIASES.get(driver["slug"], [])]:
        for query in (f'"{name}" portrait', f'"{name}" Formula One', f'"{name}" Formula 1'):
            if query not in queries:
                queries.append(query)
    seen_pages = set()
    found = []
    query_errors = []
    for query in queries:
        params = {
            "action": "query", "format": "json", "formatversion": 2,
            "generator": "search", "gsrsearch": query, "gsrnamespace": 6,
            "gsrlimit": 35, "prop": "imageinfo|categories",
            "iiprop": "url|mime|size|extmetadata", "iiurlwidth": 1000,
            "cllimit": 10, "maxlag": 5,
        }
        try:
            response = session.get(COMMONS_API, params=params, timeout=(15, 45))
            response.raise_for_status()
            payload = response.json()
        except Exception as exc:
            query_errors.append(f"{query}: {exc}")
            time.sleep(max(0.8, delay))
            continue
        for page in payload.get("query", {}).get("pages", []):
            page_id = page.get("pageid")
            if page_id in seen_pages:
                continue
            seen_pages.add(page_id)
            infos = page.get("imageinfo") or []
            if not infos:
                continue
            info = infos[0]
            mime = str(info.get("mime") or "").lower()
            if mime not in ALLOWED_MIME_EXT:
                continue
            width = int(info.get("width") or 0)
            height = int(info.get("height") or 0)
            if min(width, height) < 280:
                continue
            ext = info.get("extmetadata") or {}
            title_with_prefix = str(page.get("title") or "")
            title = re.sub(r"^File:", "", title_with_prefix, flags=re.I)
            description = ext_value(ext, "ImageDescription") or ext_value(ext, "ObjectName")
            categories = " ".join(
                str(c.get("title", "")) for c in (page.get("categories") or []) if isinstance(c, dict)
            )
            identity_ok, identity_evidence = candidate_identity(driver, title, description, categories)
            if not identity_ok:
                continue
            license_name = ext_value(ext, "LicenseShortName") or ext_value(ext, "UsageTerms")
            license_url = ext_value(ext, "LicenseUrl")
            if not licence_allowed(license_name) or not license_url:
                continue
            attribution = ext_value(ext, "Artist") or ext_value(ext, "Credit") or ext_value(ext, "Attribution")
            if not attribution:
                license_norm = norm(license_name)
                if license_norm.startswith("cc0") or "public domain" in license_norm or license_norm == "pdm":
                    attribution = "Creator not listed by Wikimedia Commons"
                else:
                    continue
            image_url = str(info.get("url") or "")
            preview_url = str(info.get("thumburl") or image_url)
            if not image_url.startswith("https://") or not preview_url.startswith("https://"):
                continue
            source_url = commons_page_url(title_with_prefix or ("File:" + title))
            portrait_score, portrait_note = portrait_hint(title, description, width, height)
            stable = "|".join([driver["slug"], source_url, image_url])
            candidate_id = hashlib.sha1(stable.encode("utf-8")).hexdigest()[:14]
            found.append({
                "Candidate ID": candidate_id,
                "Scope": "legacy",
                "Driver": driver["name"],
                "Driver Slug": driver["slug"],
                "Slot": "profile",
                "Candidate Rank": "",
                "Use": "NO",
                "Search Provider": "Wikimedia Commons",
                "Source Provider": "Wikimedia Commons",
                "Title": title,
                "Attribution": attribution,
                "License": license_name,
                "License URL": license_url.replace("http://", "https://", 1),
                "Preview URL": preview_url,
                "Image URL": image_url,
                "Source URL": source_url,
                "Mime Type": mime,
                "Width": str(width),
                "Height": str(height),
                "Identity Evidence": identity_evidence,
                "Portrait Hint": portrait_note,
                "Query": query,
                "Notes": "Commons metadata passed name/license checks. Human visual identity review is still required.",
                "_portrait_score": portrait_score,
            })
        time.sleep(max(0.0, delay))
    # Prefer explicit portrait hints, then portrait-shaped images, then larger assets.
    found.sort(
        key=lambda r: (
            -int(r.get("_portrait_score", 0)),
            -min(int(r.get("Width") or 0), int(r.get("Height") or 0)),
            r.get("Title", "").casefold(),
        )
    )
    found = found[:limit]
    for rank, row in enumerate(found, 1):
        row["Candidate Rank"] = str(rank)
        row.pop("_portrait_score", None)
    if query_errors:
        for row in found:
            row["Notes"] = (row.get("Notes", "") + " Query warnings: " + " | ".join(query_errors)).strip()
    return found


def html_review(rows: list[dict], output: Path, staged: bool = False) -> None:
    by_driver: dict[str, list[dict]] = {}
    for row in rows:
        by_driver.setdefault(row["Driver Slug"], []).append(row)
    cards = []
    for slug in TARGET_SLUGS:
        group = by_driver.get(slug, [])
        if not group:
            cards.append(f'<section class="driver"><h2>{html.escape(TARGET_SLUGS[slug])}</h2><p class="none">No eligible candidates returned. Search manually and do not substitute another driver.</p></section>')
            continue
        inner = []
        for row in group:
            image_src = row.get("Staged File") if staged else row.get("Preview URL")
            if staged and image_src:
                # HTML lives in WORK, alongside the staging directory.
                staged_path = (ROOT / str(image_src)).resolve()
                try:
                    image_src = staged_path.relative_to(WORK.resolve()).as_posix()
                except ValueError:
                    image_src = ""
            elif not staged:
                image_src = row.get("Preview URL", "")
            title = html.escape(row.get("Title", ""))
            source = html.escape(row.get("Source URL", ""), quote=True)
            image = html.escape(str(image_src or ""), quote=True)
            decision = html.escape(row.get("Apply", "") if staged else row.get("Use", "NO"))
            inner.append(f"""
            <article class="candidate">
              <a href="{source}" target="_blank" rel="noreferrer"><img src="{image}" alt="{title}" loading="lazy"></a>
              <div class="meta"><strong>#{html.escape(row.get('Candidate Rank',''))} · {title}</strong>
              <span>{html.escape(row.get('Attribution',''))}</span>
              <span>{html.escape(row.get('License',''))}</span>
              <span>{html.escape(row.get('Width',''))} × {html.escape(row.get('Height',''))} · {html.escape(row.get('Mime Type',''))}</span>
              <span>Review flag: <b>{decision}</b></span>
              <a href="{source}" target="_blank" rel="noreferrer">Commons source ↗</a></div>
            </article>""")
        cards.append(f'<section class="driver"><h2>{html.escape(TARGET_SLUGS[slug])} <small>{len(group)} candidate(s)</small></h2><div class="grid">{"".join(inner)}</div></section>')
    instruction = (
        "Review the downloaded staged files, then set Apply=YES in stage_report.csv."
        if staged else "Review the previews and source/license details, then set Use=YES for exactly one candidate per driver in candidates.csv."
    )
    doc = f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>TrackSide Legacy Portrait Review</title>
<style>
*{{box-sizing:border-box}}body{{margin:0;padding:24px;background:#080d16;color:#eef3fa;font:14px/1.5 Arial,sans-serif}}h1{{margin:0 0 8px}}.intro{{color:#aab7c8;margin:0 0 24px}}.driver{{margin:24px 0;padding:18px;border:1px solid #2a394c;border-radius:14px;background:#111c2a}}.driver h2{{margin:0 0 14px}}small{{color:#93a1b3;font-weight:400}}.grid{{display:grid;grid-template-columns:repeat(auto-fill,minmax(220px,1fr));gap:14px}}.candidate{{overflow:hidden;border:1px solid #33445a;border-radius:10px;background:#0c1420}}.candidate img{{display:block;width:100%;height:230px;object-fit:contain;background:#060a10}}.meta{{display:grid;gap:5px;padding:11px;color:#b9c5d4;font-size:12px;overflow-wrap:anywhere}}.meta strong{{color:#fff;font-size:13px}}.meta a{{color:#f1c56e;text-decoration:none}}.none{{color:#e5ae86}}.banner{{padding:12px 14px;margin:16px 0;background:#17283b;border-left:3px solid #e4b75f;border-radius:7px}}
</style></head><body><h1>TrackSide · Legacy profile portrait review</h1><p class="intro">13 legacy drivers · Wikimedia Commons · portrait slot only · no live files or Firestore changes from this review page.</p><div class="banner">{html.escape(instruction)}</div>{''.join(cards)}</body></html>"""
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(doc, encoding="utf-8")


def command_discover(args: argparse.Namespace) -> int:
    targets = load_targets_from_manifest()
    session = session_for(args.contact)
    all_rows = []
    errors = []
    for index, slug in enumerate(TARGET_SLUGS, 1):
        driver = targets[slug]
        print(f"[{index}/{len(TARGET_SLUGS)}] Searching {driver['name']}...")
        try:
            found = search_driver(session, driver, args.candidates_per_driver, args.delay)
            all_rows.extend(found)
            print(f"  {len(found)} eligible candidate(s)")
        except Exception as exc:
            errors.append({"Driver": driver["name"], "Driver Slug": slug, "Error": str(exc)})
            print(f"  ERROR: {exc}")
    CANDIDATES_CSV.parent.mkdir(parents=True, exist_ok=True)
    write_csv(CANDIDATES_CSV, all_rows, CANDIDATE_FIELDS)
    html_review(all_rows, REVIEW_HTML)
    if errors:
        write_csv(WORK / "discovery_errors.csv", errors, ["Driver", "Driver Slug", "Error"])
    print("\nDISCOVERY COMPLETE")
    print(f"Candidates: {len(all_rows)}")
    print(f"Drivers with at least one candidate: {len({r['Driver Slug'] for r in all_rows})}/13")
    print(f"CSV: {CANDIDATES_CSV}")
    print(f"Review page: {REVIEW_HTML}")
    print("READ ONLY: no live images, manifest, report, or Firestore records were changed.")
    return 0


def selected_rows(path: Path, field: str, expected: str) -> list[dict]:
    rows, _ = load_csv(path)
    selected = [r for r in rows if str(r.get(field, "")).strip().upper() in {"YES", "Y", "TRUE", "1"}]
    for row in selected:
        if row.get("Scope") != "legacy" or row.get("Driver Slug") not in TARGET_SLUGS or row.get("Slot") != "profile":
            raise ValueError(f"Approval row is outside the fixed 13-driver legacy profile scope: {row}")
    counts: dict[str, int] = {}
    for row in selected:
        slug = row["Driver Slug"]
        counts[slug] = counts.get(slug, 0) + 1
    duplicates = [slug for slug, count in counts.items() if count > 1]
    if duplicates:
        raise ValueError(f"Only one {expected} candidate may be approved per driver: {', '.join(duplicates)}")
    return selected


def validate_image_bytes(body: bytes, content_type: str) -> str:
    mime = content_type.split(";", 1)[0].strip().lower()
    if mime not in ALLOWED_MIME_EXT:
        raise ValueError(f"Unsupported image MIME type: {mime or 'unknown'}")
    if len(body) < 1024 or len(body) > MAX_DOWNLOAD_BYTES:
        raise ValueError(f"Image size outside accepted range: {len(body)} bytes")
    valid = (
        mime == "image/jpeg" and body.startswith(b"\xff\xd8\xff")
        or mime == "image/png" and body.startswith(b"\x89PNG\r\n\x1a\n")
        or mime == "image/webp" and body[:4] == b"RIFF" and body[8:12] == b"WEBP"
    )
    if not valid:
        raise ValueError("Downloaded content does not match its declared image MIME type")
    return mime


def command_stage(args: argparse.Namespace) -> int:
    approved_path = Path(args.approved_csv) if args.approved_csv else CANDIDATES_CSV
    approved = selected_rows(approved_path, "Use", "download")
    if not approved:
        raise SystemExit(f"No rows have Use=YES in {approved_path}")
    session = session_for(args.contact)
    results = []
    for row in approved:
        output = dict(row)
        output.update({"Apply": "NO", "Staged File": "", "Download Status": "FAILED", "Download Error": "", "SHA256": ""})
        try:
            response = session.get(row["Image URL"], timeout=(20, 60), stream=True)
            response.raise_for_status()
            chunks, total = [], 0
            for chunk in response.iter_content(256 * 1024):
                if not chunk:
                    continue
                total += len(chunk)
                if total > MAX_DOWNLOAD_BYTES:
                    raise ValueError("Image exceeds the 24 MB download limit")
                chunks.append(chunk)
            body = b"".join(chunks)
            mime = validate_image_bytes(body, response.headers.get("Content-Type", row.get("Mime Type", "")))
            ext = ALLOWED_MIME_EXT[mime]
            stage_path = STAGING / row["Driver Slug"] / ("profile" + ext)
            stage_path.parent.mkdir(parents=True, exist_ok=True)
            temp = stage_path.with_suffix(stage_path.suffix + ".part")
            temp.write_bytes(body)
            temp.replace(stage_path)
            output.update({
                "Mime Type": mime,
                "Staged File": stage_path.relative_to(ROOT).as_posix(),
                "Download Status": "STAGED_OK",
                "SHA256": hashlib.sha256(body).hexdigest(),
            })
        except Exception as exc:
            output["Download Error"] = str(exc)
        results.append(output)
        print(f"{row['Driver']}: {output['Download Status']} {output['Download Error']}")
        time.sleep(max(0.0, args.delay))
    write_csv(STAGE_REPORT, results, STAGE_FIELDS)
    html_review(results, STAGED_HTML, staged=True)
    good = sum(1 for r in results if r["Download Status"] == "STAGED_OK")
    print("\nSTAGING COMPLETE")
    print(f"Approved: {len(approved)} | Downloaded successfully: {good}")
    print(f"Staged review: {STAGED_HTML}")
    print(f"Stage report: {STAGE_REPORT}")
    print("No live image files, source CSVs, or Firestore records were changed.")
    return 0


def json_safe(value):
    if isinstance(value, datetime):
        return value.isoformat()
    if isinstance(value, dict):
        return {str(k): json_safe(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [json_safe(v) for v in value]
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    return str(value)


def load_firestore_db():
    try:
        from dotenv import load_dotenv
        load_dotenv(ROOT / ".env", override=False)
        load_dotenv(BACKEND / ".env", override=False)
    except ImportError:
        pass
    sys.path.insert(0, str(BACKEND))
    from services.firestore_services import db
    return db


def safe_manifest_path(raw: str) -> Path:
    path = (MANIFEST.parent / raw).resolve()
    root = PUBLIC_IMAGE_ROOT.resolve()
    try:
        path.relative_to(root)
    except ValueError:
        raise ValueError(f"Manifest image path escapes driver-images folder: {raw}")
    return path


def read_stage_approvals() -> list[dict]:
    if not STAGE_REPORT.is_file():
        raise FileNotFoundError(f"Stage report not found: {STAGE_REPORT}. Run stage first.")
    rows, _ = load_csv(STAGE_REPORT)
    chosen = [r for r in rows if str(r.get("Apply", "")).strip().upper() in {"YES", "Y", "TRUE", "1"}]
    if not chosen:
        raise ValueError(f"No staged rows have Apply=YES in {STAGE_REPORT}")
    chosen_slugs = [r.get("Driver Slug") for r in chosen]
    if len(chosen_slugs) != len(set(chosen_slugs)):
        raise ValueError("Only one Apply=YES row is allowed per legacy driver.")
    for row in chosen:
        if row.get("Download Status") != "STAGED_OK":
            raise ValueError(f"Cannot apply a row that did not stage successfully: {row.get('Driver')}")
        if row.get("Scope") != "legacy" or row.get("Slot") != "profile" or row.get("Driver Slug") not in TARGET_SLUGS:
            raise ValueError("Stage report contains a row outside the 13-driver profile scope")
        staged_path = (ROOT / row.get("Staged File", "")).resolve()
        try:
            staged_path.relative_to(STAGING.resolve())
        except ValueError:
            raise ValueError(f"Staged path is outside the dedicated staging directory: {staged_path}")
        if not staged_path.is_file():
            raise FileNotFoundError(f"Staged image is missing: {staged_path}")
        body = staged_path.read_bytes()
        mime = validate_image_bytes(body, row.get("Mime Type", ""))
        if hashlib.sha256(body).hexdigest() != row.get("SHA256"):
            raise ValueError(f"Staged file checksum changed since review: {staged_path}")
        row["_staged_path"] = staged_path
        row["_mime"] = mime
    return chosen


def make_profile_entry(row: dict, final_path: Path) -> dict:
    driver = row["Driver"]
    slug = row["Driver Slug"]
    mime = row["_mime"]
    title = str(row.get("Title", "")).strip()
    source_url = str(row.get("Source URL", "")).strip()
    license_url = str(row.get("License URL", "")).strip()
    attribution = str(row.get("Attribution", "")).strip()
    if not title or not source_url.startswith("https://commons.wikimedia.org/"):
        raise ValueError(f"Incomplete Commons title/source metadata for {driver}")
    if not attribution or not row.get("License") or not license_url:
        raise ValueError(f"Incomplete attribution/license metadata for {driver}")
    static_url = "/driver-images/legacy/" + slug + "/" + final_path.name
    return {
        "url": static_url,
        "caption": title,
        "commonsTitle": "File:" + title,
        "attribution": attribution,
        "sourceUrl": source_url,
        "license": row["License"],
        "licenseUrl": license_url,
        "role": "profile",
        "order": 0,
        "fileName": final_path.name,
        "mimeType": mime,
        "driverName": driver,
        "scope": "legacy",
        "slug": slug,
        "provider": "Wikimedia Commons",
    }


def backup_copy(source: Path, backup_dir: Path) -> dict:
    rel = source.relative_to(ROOT)
    target = backup_dir / rel
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source, target)
    return {"path": rel.as_posix(), "backup": target.relative_to(backup_dir).as_posix()}


def restore_backup(backup_dir: Path, backup_manifest: list[dict], created_paths: list[Path]) -> None:
    backed_up_paths = set()
    for entry in backup_manifest:
        original = ROOT / entry["path"]
        backup_file = backup_dir / entry["backup"]
        if backup_file.is_file():
            original.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(backup_file, original)
            backed_up_paths.add(original.resolve())
    for path in created_paths:
        if path.exists() and path.resolve() not in backed_up_paths:
            path.unlink()


def command_apply(args: argparse.Namespace) -> int:
    chosen = read_stage_approvals()
    manifest_rows, manifest_fields = load_csv(MANIFEST)
    report_rows, report_fields = load_csv(DOWNLOAD_REPORT)
    targets = load_targets_from_manifest()
    prepared = []
    db = load_firestore_db()
    firestore_before = []
    batch = db.batch()
    now = utc_stamp()

    for row in chosen:
        slug = row["Driver Slug"]
        driver = targets[slug]
        matches = [r for r in manifest_rows if r.get("Media Scope") == "legacy" and r.get("Driver Slug") == slug and r.get("Image Slot") == "profile"]
        report_matches = [r for r in report_rows if r.get("Media Scope") == "legacy" and r.get("Driver Slug") == slug and r.get("Image Slot") == "profile"]
        if len(matches) != 1 or len(report_matches) != 1:
            raise ValueError(f"Expected one manifest and one report profile row for {slug}; found {len(matches)} and {len(report_matches)}")
        manifest_row = matches[0]
        old_path = safe_manifest_path(manifest_row.get("Local Image Path", ""))
        expected_driver_dir = (PUBLIC_IMAGE_ROOT / "legacy" / slug).resolve()
        if old_path.parent.resolve() != expected_driver_dir or old_path.stem.lower() != "profile":
            raise ValueError(f"Manifest profile path does not match legacy/{slug}/profile.*: {old_path}")
        if not old_path.is_file():
            raise FileNotFoundError(f"Existing profile image missing for {slug}: {old_path}")
        staged_path = row["_staged_path"]
        final_path = old_path.with_suffix(ALLOWED_MIME_EXT[row["_mime"]])
        if final_path.parent.resolve() != old_path.parent.resolve():
            raise AssertionError("Profile replacement attempted to leave the driver's image folder")
        entry = make_profile_entry(row, final_path)

        doc_id = "legacy-" + slug
        ref = db.collection("driver_media").document(doc_id)
        snapshot = ref.get()
        if not snapshot.exists:
            raise ValueError(f"Firestore document driver_media/{doc_id} does not exist; refusing to create it")
        before = snapshot.to_dict() or {}
        if not isinstance(before.get("profileImage"), dict):
            raise ValueError(f"Firestore profileImage missing or malformed for {doc_id}; refusing replacement")
        firestore_before.append({"documentId": doc_id, "dataBeforeApply": json_safe(before)})
        batch.update(ref, {"profileImage": entry, "updatedAt": now})

        prepared.append({
            "row": row, "driver": driver, "manifest_row": manifest_row,
            "report_row": report_matches[0], "old_path": old_path,
            "final_path": final_path, "staged_path": staged_path,
            "entry": entry, "document_id": doc_id,
        })

    print("========== LEGACY PROFILE PORTRAIT APPLY REVIEW ==========")
    print(f"Approved and staged profiles: {len(prepared)}")
    for item in prepared:
        print(f"{item['document_id']} | {item['old_path'].relative_to(ROOT)} -> {item['final_path'].relative_to(ROOT)}")
        print(f"  Source: {item['row']['Source URL']}")
        print(f"  Credit: {item['row']['Attribution']} | {item['row']['License']}")
    print("\nFirestore write scope: profileImage + updatedAt only.")
    print("Preserved: galleryImages, drivers.imageurl, driver statistics, ELO and all other driver documents.")
    if not args.apply:
        print("\nDRY RUN ONLY. No live images, CSVs, or Firestore documents were changed.")
        print("After reviewing this summary and stage_report.csv, rerun with --apply to commit.")
        return 0

    backup_dir = WORK / "backups" / file_stamp()
    backup_dir.mkdir(parents=True, exist_ok=False)
    backups = []
    to_backup = {MANIFEST, DOWNLOAD_REPORT}
    for item in prepared:
        to_backup.add(item["old_path"])
        to_backup.add(item["final_path"])
    for path in sorted(to_backup, key=lambda p: str(p)):
        if path.is_file():
            backups.append(backup_copy(path, backup_dir))
    (backup_dir / "FIRESTORE_BEFORE.json").write_text(
        json.dumps({"createdAt": now, "collection": "driver_media", "documents": firestore_before,
                    "note": "Only legacy profileImage fields are replaced; galleryImages and all other collections are preserved."},
                   indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    (backup_dir / "BACKUP_MANIFEST.json").write_text(json.dumps(backups, indent=2), encoding="utf-8")

    created_paths = []
    try:
        for item in prepared:
            target = item["final_path"]
            target.parent.mkdir(parents=True, exist_ok=True)
            temp = target.with_suffix(target.suffix + ".new")
            shutil.copy2(item["staged_path"], temp)
            if not target.exists():
                created_paths.append(target)
            temp.replace(target)
            if target != item["old_path"] and item["old_path"].exists():
                # Keep old extension in place intentionally; it is included in the backup.
                pass

            row = item["row"]
            manifest_row = item["manifest_row"]
            manifest_row.update({
                "Selected Image URL": row["Source URL"],
                "Attribution": row["Attribution"],
                "License": row["License"],
                "Source URL": row["Source URL"],
                "License URL": row["License URL"],
                "Caption": row["Title"],
                "Local Image Path": os.path.relpath(target, MANIFEST.parent).replace("\\", "/"),
                "Source Provider": "Wikimedia Commons",
            })
            report_row = item["report_row"]
            report_row.update({
                "Status": "LEGACY PROFILE REPLACED",
                "Commons File": "File:" + row["Title"],
                "Source URL": row["Source URL"],
                "Local File": target.relative_to(ROOT).as_posix(),
                "Local URL": item["entry"]["url"],
                "Attribution": row["Attribution"],
                "License": row["License"],
                "License URL": row["License URL"],
                "Description": row["Title"],
                "Matched Query": row["Query"],
                "Error": "",
                "Source Provider": "Wikimedia Commons",
                "Source Title": row["Title"],
            })

        write_csv(MANIFEST, manifest_rows, extend_fields(manifest_fields, ["Source Provider"]))
        write_csv(DOWNLOAD_REPORT, report_rows, report_fields)
        batch.commit()

        failures = []
        for item in prepared:
            snap = db.collection("driver_media").document(item["document_id"]).get()
            actual = (snap.to_dict() or {}).get("profileImage") or {}
            if actual.get("url") != item["entry"]["url"] or actual.get("sourceUrl") != item["entry"]["sourceUrl"]:
                failures.append(item["document_id"])
        if failures:
            raise RuntimeError("Post-write Firestore verification failed for: " + ", ".join(failures))
    except Exception:
        print("[ERROR] Apply failed. Restoring local files and CSVs from backup.", file=sys.stderr)
        for item in prepared:
            temp_file = item["final_path"].with_suffix(item["final_path"].suffix + ".new")
            if temp_file.exists():
                temp_file.unlink()
        restore_backup(backup_dir, backups, created_paths)
        # If writes were committed but verification failed, restore the old profileImage values.
        try:
            rollback = db.batch()
            for snapshot_item in firestore_before:
                doc_ref = db.collection("driver_media").document(snapshot_item["documentId"])
                old_data = snapshot_item["dataBeforeApply"]
                rollback.update(doc_ref, {
                    "profileImage": old_data.get("profileImage"),
                    "updatedAt": old_data.get("updatedAt", now),
                })
            rollback.commit()
            print("[ROLLBACK] Restored previous Firestore profileImage values.", file=sys.stderr)
        except Exception as rollback_error:
            print(f"[ROLLBACK WARNING] Firestore rollback needs manual review: {rollback_error}", file=sys.stderr)
        raise

    print("\nAPPLY SUCCESSFUL")
    print(f"Profile images replaced: {len(prepared)}")
    print(f"Firestore documents verified: {len(prepared)}")
    print(f"Backup: {backup_dir}")
    print("Only the 13 targeted legacy driver_media profileImage fields were eligible for change.")
    print("All galleryImages and all non-media driver data were preserved.")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    discover = sub.add_parser("discover", help="Search Commons and produce review candidates; no writes.")
    discover.add_argument("--contact", default=os.getenv("TRACKSIDE_CONTACT", ""))
    discover.add_argument("--candidates-per-driver", type=int, default=8)
    discover.add_argument("--delay", type=float, default=0.8)

    stage = sub.add_parser("stage", help="Download Use=YES candidates to a staging folder only.")
    stage.add_argument("--approved-csv", default=str(CANDIDATES_CSV))
    stage.add_argument("--contact", default=os.getenv("TRACKSIDE_CONTACT", ""))
    stage.add_argument("--delay", type=float, default=0.5)

    apply = sub.add_parser("apply", help="Dry-run by default; add --apply to modify local profiles and Firestore.")
    apply.add_argument("--apply", action="store_true", help="Commit selected staged profile replacements.")

    return parser


def main() -> int:
    args = build_parser().parse_args()
    WORK.mkdir(parents=True, exist_ok=True)
    if args.command == "discover":
        if args.candidates_per_driver < 1:
            raise SystemExit("--candidates-per-driver must be at least 1")
        return command_discover(args)
    if args.command == "stage":
        return command_stage(args)
    if args.command == "apply":
        return command_apply(args)
    return 2


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except KeyboardInterrupt:
        raise SystemExit("\nInterrupted; no apply is performed unless --apply was supplied.")
