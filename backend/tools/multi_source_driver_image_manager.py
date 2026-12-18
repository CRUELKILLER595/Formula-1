#!/usr/bin/env python3
"""TrackSide multi-source driver image manager.

Workflow:
  1) discover: search openly-licensed candidates for all 48 catalogued drivers.
  2) Review the generated local HTML page and export approved_candidates.csv.
  3) stage: download approved options; for each candidate, try its original
     image URL first and its preview/thumbnail URL second when they use different
     hosts. If a host returns 429, circuit-break that host for this run and move
     to the candidate's alternate host or the next approved candidate.
  4) Review staged_review.html, then apply --apply to update local files, CSV
     metadata and only the relevant driver_media Firestore documents.

No command writes to the live image library or Firestore unless `apply --apply`
was explicitly supplied. Current drivers.imageurl and all stats/ELO fields are
never read or modified by this tool.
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
import unicodedata
from collections import defaultdict
from copy import deepcopy
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from typing import Any
from urllib.parse import quote, urlparse

try:
    import requests
except ImportError as exc:  # pragma: no cover - exercised by CLI in user env
    raise SystemExit(
        "The image manager requires requests. Install it with:\n"
        "  ./env/Scripts/python.exe -m pip install -r requirements-image-manager.txt"
    ) from exc

ROOT = Path(__file__).resolve().parents[2]
BACKEND_DIR = ROOT / "backend"
CATALOG_PATH = ROOT / "data" / "driver_image_manager" / "driver_catalog.json"
WORK_DIR = ROOT / "data" / "driver_image_manager"
CANDIDATES_CSV = WORK_DIR / "candidates.csv"
REVIEW_HTML = WORK_DIR / "review_candidates.html"
APPROVED_CSV = WORK_DIR / "approved_candidates.csv"
STAGING_DIR = WORK_DIR / "staging"
STAGE_REPORT = WORK_DIR / "stage_report.csv"
STAGED_REVIEW_HTML = WORK_DIR / "staged_review.html"
DOWNLOAD_REPORT = ROOT / "data" / "driver_image_download_report.csv"
UPLOAD_MANIFEST = ROOT / "data" / "driver_media_upload_manifest.csv"
PUBLIC_DIR = ROOT / "frontend" / "public"
IMAGE_DIR = PUBLIC_DIR / "driver-images"

OPENVERSE_API = "https://api.openverse.org/v1/images/"
COMMONS_API = "https://commons.wikimedia.org/w/api.php"
MAX_DOWNLOAD_BYTES = 24 * 1024 * 1024
ALLOWED_MIME_EXT = {
    "image/jpeg": ".jpg",
    "image/png": ".png",
    "image/webp": ".webp",
}
CSV_FIELDS = [
    "Candidate ID", "Scope", "Driver", "Driver Slug", "Slot", "Candidate Rank",
    "Use", "Search Provider", "Source Provider", "Source Host", "Title",
    "Attribution", "License", "License URL", "Preview URL", "Image URL",
    "Source URL", "Mime Type", "Width", "Height", "Identity Score",
    "Slot Score", "Query", "Notes",
]
STAGE_FIELDS = CSV_FIELDS + ["Staged File", "Download Status", "Download Error", "Downloaded URL", "Downloaded Host"]
COMMON_SURNAMES = {
    "hill", "clark", "hunt", "moss", "surtees", "stroll", "russell",
    "piquet", "prost", "andretti", "sainz", "vettel", "alonso", "gasly",
}
# Distinctive surnames may safely identify an F1 driver when the source title
# omits the first name. Ambiguous surnames remain blocked above.
DISTINCTIVE_DRIVER_SURNAMES = {
    "albon", "antonelli", "bortoleto", "hadjar", "colapinto", "bearman",
    "ocon", "gasly", "bottas", "norris", "piastri", "tsunoda", "lawson",
    "leclerc", "verstappen", "hakkinen", "raikkonen", "fangio", "rindt",
    "mansell", "lauda", "senna", "reutemann", "fittipaldi", "surtees", "stewart",
    "prost", "vettel", "rosberg", "piquet", "bianchi", "sainz",
}
RACING_TERMS = {
    "formula", "f1", "grand prix", "gp", "racing", "race", "driver",
    "motorsport", "circuit", "qualifying", "paddock", "pitlane",
}
SLOT_HINTS = {
    "profile": {"portrait", "headshot", "portraiture", "face", "interview", "driver"},
    "gallery-1": {"race", "racing", "track", "circuit", "grand prix", "qualifying", "on track"},
    "gallery-2": {"helmet", "suit", "overalls", "race suit", "visor", "team"},
    "gallery-3": {"podium", "trophy", "celebration", "interview", "press", "conference"},
    "gallery-4": {"paddock", "garage", "pit lane", "pitwall", "pit wall", "team", "grid"},
    "gallery-5": {"car", "racing", "grand prix", "circuit", "race", "season"},
}
PROVIDER_ORDER = ("openverse", "commons")


class ProviderError(RuntimeError):
    def __init__(self, provider: str, message: str, status: int | None = None, retry_after: float | None = None):
        super().__init__(message)
        self.provider = provider
        self.status = status
        self.retry_after = retry_after


class HostRateLimited(RuntimeError):
    def __init__(self, host: str, retry_after: float | None = None):
        super().__init__(f"HTTP 429 from {host}")
        self.host = host
        self.retry_after = retry_after


def utc_stamp() -> str:
    return datetime.now(timezone.utc).isoformat()


def norm(value: Any) -> str:
    value = unicodedata.normalize("NFKD", str(value or ""))
    value = "".join(ch for ch in value if not unicodedata.combining(ch))
    return re.sub(r"[^a-z0-9]+", " ", value.lower()).strip()


def host_of(url: str) -> str:
    try:
        host = (urlparse(url).hostname or "").lower()
        return host[4:] if host.startswith("www.") else host
    except Exception:
        return ""


def is_excluded_image_source(provider_text: str, *urls: str) -> bool:
    """Exclude Wikimedia- and Flickr-indexed items from Openverse results.

    Wikimedia Commons remains an explicitly supported provider in its own right;
    this filter is only used while parsing Openverse search results.
    """
    labels = norm(provider_text)
    if "wikimedia" in labels or "wikipedia" in labels or "flickr" in labels:
        return True
    blocked_domains = ("wikimedia.org", "wikipedia.org", "flickr.com", "staticflickr.com")
    for url in urls:
        host = host_of(str(url or ""))
        if any(host == domain or host.endswith("." + domain) for domain in blocked_domains):
            return True
    return False


def is_removed_source_for_staging(provider_text: str, *urls: str) -> bool:
    """Reject Flickr only at staging time; direct Commons candidates are allowed."""
    labels = norm(provider_text)
    if "flickr" in labels:
        return True
    blocked_domains = ("flickr.com", "staticflickr.com")
    for url in urls:
        host = host_of(str(url or ""))
        if any(host == domain or host.endswith("." + domain) for domain in blocked_domains):
            return True
    return False


def parse_retry_after(value: str | None) -> float | None:
    """Parse either Retry-After delta-seconds or its HTTP-date form."""
    if not value:
        return None
    try:
        return max(0.0, float(value))
    except (TypeError, ValueError):
        try:
            retry_at = parsedate_to_datetime(value)
            if retry_at.tzinfo is None:
                retry_at = retry_at.replace(tzinfo=timezone.utc)
            return max(0.0, (retry_at - datetime.now(timezone.utc)).total_seconds())
        except (TypeError, ValueError, OverflowError):
            return None


def load_catalog() -> list[dict]:
    payload = json.loads(CATALOG_PATH.read_text(encoding="utf-8"))
    drivers = payload.get("drivers", [])
    if len(drivers) != 48:
        raise ValueError(f"Expected exactly 48 drivers in catalog, found {len(drivers)}")
    seen = set()
    for driver in drivers:
        key = (driver["scope"], driver["slug"])
        if key in seen:
            raise ValueError(f"Duplicate driver in catalog: {key}")
        seen.add(key)
        if set(driver.get("queries", {})) != {"profile", "gallery-1", "gallery-2", "gallery-3", "gallery-4", "gallery-5"}:
            raise ValueError(f"Driver has an incomplete six-slot query map: {key}")
    return drivers


def parse_driver_slug_list(value: str | None) -> set[str]:
    """Parse comma/semicolon-separated driver slugs for discovery filters."""
    if not value:
        return set()
    return {part.strip().lower() for part in re.split(r"[,;]", value) if part.strip()}


def filter_discovery_drivers(
    drivers: list[dict], scope: str = "all", include_slugs: str | None = None,
    exclude_slugs: str | None = None,
) -> list[dict]:
    """Filter the validated catalogue without changing the canonical 48-driver file."""
    known = {str(driver["slug"]).lower() for driver in drivers}
    include = parse_driver_slug_list(include_slugs)
    exclude = parse_driver_slug_list(exclude_slugs)
    unknown = (include | exclude) - known
    if unknown:
        raise ValueError("Unknown driver slug(s): " + ", ".join(sorted(unknown)))
    selected = drivers
    if scope != "all":
        selected = [driver for driver in selected if driver["scope"] == scope]
    if include:
        selected = [driver for driver in selected if str(driver["slug"]).lower() in include]
    if exclude:
        selected = [driver for driver in selected if str(driver["slug"]).lower() not in exclude]
    return selected


def read_csv(path: Path) -> tuple[list[dict], list[str]]:
    if not path.is_file():
        raise FileNotFoundError(f"Required CSV is missing: {path}")
    with path.open("r", newline="", encoding="utf-8-sig") as handle:
        reader = csv.DictReader(handle)
        return list(reader), list(reader.fieldnames or [])


def write_csv(path: Path, rows: list[dict], fields: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    with tmp.open("w", newline="", encoding="utf-8-sig") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)
    tmp.replace(path)


def ensure_fields(rows: list[dict], fields: list[str], extra: list[str]) -> list[str]:
    for field in extra:
        if field not in fields:
            fields.append(field)
    for row in rows:
        for field in extra:
            row.setdefault(field, "")
    return fields


def driver_name_variants(driver: dict) -> list[str]:
    """Return the catalogue name plus curated/known name variants."""
    name = str(driver.get("name", "")).strip()
    variants = [name]
    variants.extend(str(value).strip() for value in driver.get("aliases", []) if str(value).strip())
    # Widely used public-name forms that are safe, deterministic aliases.
    normalized = norm(name)
    if normalized.startswith("alexander albon"):
        variants.append("Alex Albon")
    if normalized.endswith(" jr"):
        variants.append(re.sub(r"\s+Jr\.?$", "", name, flags=re.I))
    if normalized == "kimi antonelli":
        variants.append("Andrea Kimi Antonelli")
    # Deduplicate without losing display accents or original casing.
    result, seen = [], set()
    for value in variants:
        key = norm(value)
        if key and key not in seen:
            result.append(value)
            seen.add(key)
    return result


def identity_score(driver_name: str, text: str, aliases: list[str] | tuple[str, ...] = ()) -> float:
    """Conservative metadata identity test; never relies on the query alone."""
    haystack = f" {norm(text)} "
    variants = [driver_name, *aliases]
    for variant in variants:
        parts = [p for p in norm(variant).split() if p not in {"jr", "iii", "ii"}]
        if not parts:
            continue
        full = " ".join(parts)
        if f" {full} " in haystack:
            return 1.0
        if len(parts) >= 2 and all(f" {part} " in haystack for part in (parts[0], parts[-1])):
            return 0.9
    parts = [p for p in norm(driver_name).split() if p not in {"jr", "iii", "ii"}]
    if not parts:
        return 0.0
    last = parts[-1]
    has_last = f" {last} " in haystack
    if (
        has_last
        and last not in COMMON_SURNAMES
        and (len(last) >= 6 or last in DISTINCTIVE_DRIVER_SURNAMES)
        and any(term in haystack for term in RACING_TERMS)
    ):
        return 0.72
    return 0.0


SLOT_QUERY_HINTS = {
    "profile": "portrait",
    "gallery-1": "race",
    "gallery-2": "helmet",
    "gallery-3": "interview",
    "gallery-4": "garage",
    "gallery-5": "car",
}


def build_search_queries(driver: dict, slot: str) -> list[str]:
    """Use broad identity-first searches, then a single slot hint.

    The original catalogue phrases contained 7-10 words. Both Openverse full-text
    search and MediaWiki search can become over-constrained with that many terms.
    """
    queries: list[str] = []
    hint = SLOT_QUERY_HINTS.get(slot, "")
    for name in driver_name_variants(driver):
        queries.append(name)
        if hint:
            queries.append(f"{name} {hint}")
    result, seen = [], set()
    for query in queries:
        key = norm(query)
        if key and key not in seen:
            result.append(query)
            seen.add(key)
    return result


def licence_allowed(code: str) -> bool:
    value = norm(code)
    if any(token in value.split() for token in ("nc", "nd", "noncommercial", "noncommercially")) or "no derivative" in value or "no derivatives" in value:
        return False
    compact = value.replace(" ", "-")
    if compact in {"by", "by-sa", "cc-by", "cc-by-sa", "cc0", "cc0-1-0", "pdm", "public-domain"}:
        return True
    # Openverse may provide human-readable licence labels.
    if "attribution" in value and "noncommercial" not in value and "no derivative" not in value:
        return True
    return "public domain" in value or value.startswith("cc0")


def commons_licence_allowed(name: str) -> bool:
    value = norm(name)
    tokens = set(value.split())
    if tokens.intersection({"nc", "nd", "noncommercial", "noncommercially"}) or "no derivative" in value or "no derivatives" in value:
        return False
    if "public domain" in value or value.startswith("cc0"):
        return True
    if "cc by" in value or "creative commons attribution" in value:
        return True
    if "attribution license" in value or "attribution sharealike license" in value:
        return True
    return False


def slot_score(slot: str, text: str) -> float:
    haystack = norm(text)
    hints = SLOT_HINTS.get(slot, set())
    hits = sum(1 for hint in hints if norm(hint) in haystack)
    return min(1.0, hits / 3.0)


def make_candidate(
    *, scope: str, driver: dict, slot: str, search_provider: str, source_provider: str,
    title: str, attribution: str, license_name: str, license_url: str,
    preview_url: str, image_url: str, source_url: str, mime_type: str,
    width: int | str = "", height: int | str = "", query: str, identity_text: str,
    notes: str = "",
) -> dict | None:
    if not image_url or not source_url or not preview_url:
        return None
    if not str(image_url).lower().startswith("https://") or not str(source_url).lower().startswith("https://"):
        return None
    if not licence_allowed(license_name) and not commons_licence_allowed(license_name):
        return None
    if not str(license_url or "").strip():
        return None
    if not attribution:
        # Public-domain/CC0 works can be reused without author credit, but we
        # still state clearly that the upstream record did not name a creator.
        normalized_license = norm(license_name)
        if normalized_license.startswith("cc0") or normalized_license == "pdm" or "public domain" in normalized_license:
            attribution = "Creator not listed by source"
        else:
            return None
    w = int(width or 0) if str(width or "").isdigit() else 0
    h = int(height or 0) if str(height or "").isdigit() else 0
    if w and h and min(w, h) < 300:
        return None
    score = identity_score(driver["name"], identity_text, driver.get("aliases", []))
    if score <= 0:
        return None
    title = re.sub(r"\s+", " ", str(title or "")).strip() or f"{driver['name']} — image"
    candidate = {
        "Scope": scope,
        "Driver": driver["name"],
        "Driver Slug": driver["slug"],
        "Slot": slot,
        "Use": "NO",
        "Search Provider": search_provider,
        "Source Provider": source_provider or search_provider,
        "Source Host": host_of(image_url),
        "Title": title,
        "Attribution": attribution,
        "License": license_name,
        "License URL": license_url,
        "Preview URL": preview_url,
        "Image URL": image_url,
        "Source URL": source_url,
        "Mime Type": mime_type,
        "Width": str(width or ""),
        "Height": str(height or ""),
        "Identity Score": f"{score:.2f}",
        "Slot Score": f"{slot_score(slot, title + ' ' + identity_text):.2f}",
        "Query": query,
        "Notes": notes,
    }
    stable = "|".join([scope, driver["slug"], slot, candidate["Source URL"], candidate["Image URL"], candidate["License"]])
    candidate["Candidate ID"] = hashlib.sha1(stable.encode("utf-8")).hexdigest()[:14]
    return candidate


def request_json(session: requests.Session, provider: str, url: str, params: dict, timeout=(15, 40), headers: dict | None = None) -> dict:
    try:
        with session.get(url, params=params, timeout=timeout, headers=headers) as response:
            status = response.status_code
            retry_after = parse_retry_after(response.headers.get("Retry-After"))
            if status == 429:
                raise ProviderError(provider, "HTTP 429 rate limited", 429, retry_after)
            if status >= 500:
                raise ProviderError(provider, f"HTTP {status}", status, retry_after)
            try:
                response.raise_for_status()
            except requests.HTTPError as exc:
                # Preserve provider validation details (especially Openverse 400s)
                # so discovery reports explain which query parameter was rejected.
                detail = ""
                try:
                    error_payload = response.json()
                    if isinstance(error_payload, dict):
                        detail = str(
                            error_payload.get("detail")
                            or error_payload.get("message")
                            or error_payload.get("error")
                            or ""
                        ).strip()
                except (ValueError, TypeError):
                    pass
                message = f"HTTP {status}" + (f": {detail}" if detail else "")
                raise ProviderError(provider, message, status, retry_after) from exc
            try:
                payload = response.json()
                if not isinstance(payload, dict):
                    raise ValueError("API returned a non-object JSON response")
                return payload
            except Exception as exc:
                raise ProviderError(provider, f"Invalid API response: {exc}", status) from exc
    except ProviderError:
        raise
    except requests.RequestException as exc:
        raise ProviderError(provider, str(exc)) from exc


def search_openverse(session: requests.Session, driver: dict, slot: str, query: str, limit: int, stats: dict | None = None) -> list[dict]:
    params = {
        "q": query,
        "page": 1,
        "page_size": min(20, max(1, int(limit))),
        "license": "by,by-sa,cc0,pdm",
        "category": "photograph",
        # Omit size=large: many otherwise good motorsport photographs are indexed
        # below that threshold. make_candidate still enforces a 300px minimum.
        "filter_dead": "true",
        "mature": "false",
        # Do not send excluded_source here: Openverse accepts only exact source_name
        # values from /images/stats/, and hard-coding a guessed slug caused HTTP 400.
        # is_excluded_image_source() applies the Wikimedia/Flickr block locally.
    }
    token = os.getenv("OPENVERSE_ACCESS_TOKEN", "").strip()
    auth_headers = {"Authorization": f"Bearer {token}"} if token else None
    payload = request_json(session, "openverse", OPENVERSE_API, params, headers=auth_headers)
    raw_results = payload.get("results", [])
    if stats is not None:
        stats["raw"] = stats.get("raw", 0) + len(raw_results)
    out = []
    for item in raw_results:
        provider = str(item.get("provider") or "Openverse")
        source = str(item.get("source") or provider)
        if is_excluded_image_source(
            f"{provider} {source}",
            str(item.get("url") or ""),
            str(item.get("thumbnail") or ""),
            str(item.get("foreign_landing_url") or ""),
        ):
            continue
        filetype = str(item.get("filetype") or "jpg").lower()
        mime = "image/png" if filetype == "png" else "image/webp" if filetype == "webp" else "image/jpeg"
        identity_text = " ".join([
            str(item.get("title") or ""), str(item.get("creator") or ""),
            str(item.get("foreign_landing_url") or ""),
            " ".join(str(tag.get("name") or "") for tag in (item.get("tags") or []) if isinstance(tag, dict)),
        ])
        candidate = make_candidate(
            scope=driver["scope"], driver=driver, slot=slot, search_provider="Openverse",
            source_provider=source or provider, title=item.get("title", ""),
            attribution=item.get("creator") or "", license_name=item.get("license", ""),
            license_url=item.get("license_url", ""), preview_url=item.get("thumbnail") or item.get("url", ""),
            image_url=item.get("url", ""), source_url=item.get("foreign_landing_url", ""),
            mime_type=mime, width=item.get("width", ""), height=item.get("height", ""),
            query=query, identity_text=identity_text, notes=f"Openverse source={source}; provider={provider}",
        )
        if candidate:
            out.append(candidate)
    if stats is not None:
        stats["accepted"] = stats.get("accepted", 0) + len(out)
    return rank_candidates(out, slot)[:limit]



def ext_value(metadata: dict, key: str) -> str:
    value = metadata.get(key) or {}
    if isinstance(value, dict):
        value = value.get("value", "")
    value = html.unescape(re.sub(r"<[^>]+>", " ", str(value)))
    return re.sub(r"\s+", " ", value).strip()


def search_commons(session: requests.Session, driver: dict, slot: str, query: str, limit: int, stats: dict | None = None) -> list[dict]:
    payload = request_json(session, "commons", COMMONS_API, {
        "action": "query", "format": "json", "formatversion": 2,
        "generator": "search", "gsrsearch": query, "gsrnamespace": 6,
        "gsrlimit": min(20, max(8, limit * 4)), "prop": "imageinfo|categories",
        "iiprop": "url|mime|size|extmetadata", "iiurlwidth": 1800,
        "cllimit": "max", "maxlag": 5,
    })
    pages = payload.get("query", {}).get("pages", [])
    if stats is not None:
        stats["raw"] = stats.get("raw", 0) + len(pages)
    out = []
    for page in pages:
        infos = page.get("imageinfo") or []
        if not infos:
            continue
        info = infos[0]
        ext = info.get("extmetadata") or {}
        license_name = ext_value(ext, "LicenseShortName") or ext_value(ext, "UsageTerms")
        if not commons_licence_allowed(license_name):
            continue
        author = ext_value(ext, "Artist") or ext_value(ext, "Credit") or ext_value(ext, "Attribution")
        if not author and not ("public domain" in norm(license_name) or norm(license_name).startswith("cc0")):
            continue
        title = str(page.get("title") or "").removeprefix("File:")
        description = ext_value(ext, "ImageDescription") or ext_value(ext, "ObjectName")
        categories = " ".join(c.get("title", "") for c in page.get("categories", []) if isinstance(c, dict))
        identity_text = " ".join([title, description, categories])
        mime = (info.get("thumbmime") or info.get("mime") or "").lower()
        if mime not in ALLOWED_MIME_EXT:
            continue
        width = info.get("thumbwidth") or info.get("width") or ""
        height = info.get("thumbheight") or info.get("height") or ""
        # Use the original Commons file URL for downloads; reserve thumburl for
        # previews. This avoids repeatedly downloading the generated thumbnail CDN
        # object and preserves the full-resolution source image.
        image_url = info.get("url") or info.get("thumburl") or ""
        preview_url = info.get("thumburl") or image_url
        page_title = str(page.get("title") or "File:" + title)
        source_url = "https://commons.wikimedia.org/wiki/" + quote(page_title.replace(" ", "_"), safe="()_!,'-.")
        candidate = make_candidate(
            scope=driver["scope"], driver=driver, slot=slot, search_provider="Wikimedia Commons",
            source_provider="Wikimedia Commons", title=title, attribution=author or "Creator not listed (public domain)",
            license_name=license_name, license_url=ext_value(ext, "LicenseUrl"),
            preview_url=preview_url, image_url=image_url, source_url=source_url,
            mime_type=mime, width=width, height=height, query=query,
            identity_text=identity_text, notes="Commons file-page metadata; verify source page before publication.",
        )
        if candidate:
            out.append(candidate)
    if stats is not None:
        stats["accepted"] = stats.get("accepted", 0) + len(out)
    return rank_candidates(out, slot)[:limit]


def rank_candidates(candidates: list[dict], slot: str) -> list[dict]:
    def score(item):
        identity = float(item.get("Identity Score") or 0)
        relevance = float(item.get("Slot Score") or 0)
        # Prefer named creators and title specificity, without using popularity.
        attribution = 0.15 if item.get("Attribution") and "not listed" not in item["Attribution"].lower() else 0
        return (identity * 2.0) + relevance + attribution
    seen = set()
    result = []
    for candidate in sorted(candidates, key=score, reverse=True):
        key = (candidate.get("Source URL", "").rstrip("/"), candidate.get("Image URL", ""))
        if key in seen:
            continue
        seen.add(key)
        result.append(candidate)
    for index, item in enumerate(result, 1):
        item["Candidate Rank"] = str(index)
    return result


def choose_diverse_candidates(candidates: list[dict], limit: int) -> list[dict]:
    """Prefer different download hosts before filling remaining candidate slots."""
    ranked = rank_candidates(candidates, "")
    selected = []
    used_hosts = set()
    for candidate in ranked:
        host = candidate.get("Source Host") or host_of(candidate.get("Image URL", ""))
        if host and host not in used_hosts:
            selected.append(candidate)
            used_hosts.add(host)
        if len(selected) >= limit:
            break
    if len(selected) < limit:
        selected_ids = {item.get("Candidate ID") for item in selected}
        for candidate in ranked:
            if candidate.get("Candidate ID") not in selected_ids:
                selected.append(candidate)
                selected_ids.add(candidate.get("Candidate ID"))
            if len(selected) >= limit:
                break
    for index, candidate in enumerate(selected, 1):
        candidate["Candidate Rank"] = str(index)
    return selected[:limit]


def load_environment() -> None:
    try:
        from dotenv import load_dotenv
        load_dotenv(ROOT / ".env", override=False)
        load_dotenv(BACKEND_DIR / ".env", override=False)
    except ImportError:
        pass


def new_session(contact: str) -> requests.Session:
    session = requests.Session()
    contact_part = contact.strip()
    user_agent = "TrackSideDriverImageManager/1.1"
    if contact_part:
        user_agent += f" ({contact_part})"
    session.headers.update({
        "User-Agent": user_agent,
        "Accept": "application/json,image/avif,image/webp,image/apng,image/*,*/*;q=0.8",
    })
    # Provider-specific secrets are passed only to the Openverse API request.
    # An Openverse bearer token is never sent to Wikimedia or an image CDN.
    return session


def search_for_slot(session: requests.Session, driver: dict, slot: str, args, provider_blocked: set[str]):
    all_candidates: list[dict] = []
    attempted: list[str] = []
    errors: list[str] = []
    queries_tried: list[str] = []
    provider_stats = {
        "openverse": {"raw": 0, "accepted": 0},
        "commons": {"raw": 0, "accepted": 0},
    }
    distinct_hosts: set[str] = set()
    queries = build_search_queries(driver, slot)
    providers = list(getattr(args, "providers", PROVIDER_ORDER) or PROVIDER_ORDER)
    for provider in providers:
        if provider in provider_blocked:
            errors.append(f"{provider}: circuit open after earlier rate limit")
            continue
        if provider == "commons" and not args.contact.strip():
            errors.append("commons: skipped (TRACKSIDE_CONTACT is required for Commons API requests)")
            continue
        attempted.append(provider)
        for query in queries:
            queries_tried.append(f"{provider}:{query}")
            try:
                if provider == "openverse":
                    results = search_openverse(session, driver, slot, query, args.per_provider, provider_stats[provider])
                else:
                    results = search_commons(session, driver, slot, query, args.per_provider, provider_stats[provider])
                known = {c["Candidate ID"] for c in all_candidates}
                for candidate in results:
                    if candidate["Candidate ID"] not in known:
                        all_candidates.append(candidate)
                        known.add(candidate["Candidate ID"])
                        distinct_hosts.add(candidate["Source Host"] or host_of(candidate["Image URL"]))
                # Keep searching until both the candidate target and host diversity
                # are met. If a provider has only one CDN host, later providers run.
                if len(all_candidates) >= args.candidates_per_slot and len(distinct_hosts) >= args.minimum_hosts:
                    break
            except ProviderError as exc:
                detail = f"{provider} query={query!r}: {exc}"
                if exc.status == 429:
                    provider_blocked.add(provider)
                    detail += f" (provider paused for this run; Retry-After={exc.retry_after or 'unspecified'}s)"
                    errors.append(detail)
                    break
                errors.append(detail)
            finally:
                time.sleep(max(0.0, args.delay))
        if len(all_candidates) >= args.candidates_per_slot and len(distinct_hosts) >= args.minimum_hosts:
            break
    all_candidates = choose_diverse_candidates(all_candidates, args.candidates_per_slot)
    return all_candidates, attempted, errors, queries_tried, provider_stats


def write_review_html(rows: list[dict], output_path: Path) -> None:
    groups = defaultdict(list)
    for row in rows:
        groups[(row["Scope"], row["Driver"], row["Driver Slug"], row["Slot"])].append(row)
    sections = []
    for (scope, name, slug, slot), candidates in sorted(groups.items(), key=lambda x:(x[0][0],x[0][1].casefold(),x[0][3])):
        cards = []
        for row in candidates:
            safe = lambda v: html.escape(str(v or ""), quote=True)
            cards.append(f'''<article class="candidate" data-search="{safe(name+' '+slug+' '+slot+' '+row['Title']+' '+row['Source Provider'])}">
<label class="approve"><input type="checkbox" class="pick" data-id="{safe(row['Candidate ID'])}"> Use this candidate</label>
<a href="{safe(row['Source URL'])}" target="_blank" rel="noreferrer"><img loading="lazy" src="{safe(row['Preview URL'])}" alt="{safe(row['Title'])}"></a>
<h4>{safe(row['Title'])}</h4><p><b>Source:</b> {safe(row['Source Provider'])} <span class="pill">{safe(row['Search Provider'])}</span></p>
<p><b>Creator:</b> {safe(row['Attribution'])}</p><p><b>Licence:</b> {safe(row['License'])}</p>
<p class="small">Identity: {safe(row['Identity Score'])} · slot relevance: {safe(row['Slot Score'])} · host: {safe(row['Source Host'])}</p>
<p><a href="{safe(row['Source URL'])}" target="_blank" rel="noreferrer">Open source / verify licence ↗</a></p>
</article>''')
        sections.append(f'''<section class="slot" data-slot="{html.escape(scope+' '+name+' '+slot,quote=True)}"><h3>{html.escape(name)} <small>{html.escape(scope)} · {html.escape(slot)}</small></h3><div class="cards">{''.join(cards) if cards else '<p>No candidates found for this slot.</p>'}</div></section>''')
    html_doc = '''<!doctype html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>TrackSide image candidate review</title>
<style>body{font:14px/1.45 system-ui,sans-serif;background:#0b1018;color:#edf2f8;margin:0;padding:24px}header{position:sticky;top:0;background:#0b1018;padding:12px 0;z-index:5;border-bottom:1px solid #293548}h1{font-size:22px;margin:0 0 6px}.muted,.small{color:#9baabd}.toolbar{display:flex;gap:12px;flex-wrap:wrap;align-items:center;margin:12px 0}.toolbar input{min-width:280px;padding:9px;background:#111b29;color:#fff;border:1px solid #34445a;border-radius:8px}button{padding:10px 14px;border:0;border-radius:8px;background:#dbeafe;color:#102034;font-weight:700;cursor:pointer}.slot{border-bottom:1px solid #293548;padding:18px 0}.slot h3{font-size:17px}.slot h3 small{font-size:12px;color:#9baabd;font-weight:400}.cards{display:grid;grid-template-columns:repeat(auto-fill,minmax(220px,1fr));gap:12px}.candidate{background:#111b29;border:1px solid #2a3a4e;border-radius:12px;padding:10px;min-width:0}.candidate img{width:100%;height:160px;object-fit:contain;background:#070b11;border-radius:7px}.candidate h4{font-size:14px;margin:8px 0}.candidate p{margin:5px 0;font-size:12px}.candidate a{color:#93c5fd}.approve{display:block;margin-bottom:8px;font-weight:700}.pill{display:inline-block;border:1px solid #43536a;border-radius:20px;padding:1px 7px;font-size:10px}.hidden{display:none}</style></head><body>
<header><h1>TrackSide · Driver image candidate review</h1><div class="muted">48 drivers · approve one or more alternatives per image slot. Approving alternatives lets the downloader fall back if one host returns HTTP 429.</div><div class="toolbar"><input id="filter" placeholder="Filter driver, slot, title, or provider"><button id="export">Download approved_candidates.csv</button><span id="count" class="muted"></span></div></header>
<main>''' + "\n".join(sections) + '''</main>
<script>
const rows = ''' + json.dumps(rows, ensure_ascii=False).replace("</", "<\\/") + ''';
const fields = ''' + json.dumps(CSV_FIELDS) + ''';
function csvCell(v){const s=String(v??"");return '"'+s.replaceAll('"','""')+'"';}
function update(){const q=document.getElementById('filter').value.toLowerCase();let visible=0;for(const section of document.querySelectorAll('.slot')){const match=!q||section.innerText.toLowerCase().includes(q);section.classList.toggle('hidden',!match);if(match)visible++;}document.getElementById('count').textContent=visible+' slot groups shown · '+document.querySelectorAll('.pick:checked').length+' candidate(s) approved';}
document.getElementById('filter').addEventListener('input',update);
document.querySelectorAll('.pick').forEach(x=>x.addEventListener('change',update));
document.getElementById('export').addEventListener('click',()=>{const ids=new Set([...document.querySelectorAll('.pick:checked')].map(x=>x.dataset.id));if(!ids.size){alert('Approve at least one candidate first.');return;}const lines=[fields.map(csvCell).join(',')];for(const row of rows){const copy={...row,Use:ids.has(row['Candidate ID'])?'YES':'NO'};lines.push(fields.map(f=>csvCell(copy[f]??'')).join(','));}const blob=new Blob(['\\ufeff'+lines.join('\\r\\n')],{type:'text/csv;charset=utf-8'});const url=URL.createObjectURL(blob);const a=document.createElement('a');a.href=url;a.download='approved_candidates.csv';a.click();URL.revokeObjectURL(url);});update();
</script></body></html>'''
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(html_doc, encoding="utf-8")


def command_discover(args) -> int:
    catalog = load_catalog()
    try:
        drivers = filter_discovery_drivers(
            catalog, scope=args.scope, include_slugs=args.include_driver_slugs,
            exclude_slugs=args.exclude_driver_slugs,
        )
    except ValueError as exc:
        raise SystemExit(str(exc)) from exc
    if not drivers:
        raise SystemExit("No drivers remain after applying the discovery filters.")
    excluded = parse_driver_slug_list(args.exclude_driver_slugs)
    if excluded:
        print(f"Excluded {len(excluded)} completed driver(s): {', '.join(sorted(excluded))}")
    print(f"Eligible drivers: {len(drivers)} / {len(catalog)} catalogued.")
    if args.limit_drivers:
        drivers = drivers[:args.limit_drivers]
    load_environment()
    selected_providers = list(args.providers or PROVIDER_ORDER)
    # Resolve once and copy onto args: search_for_slot uses args.contact to decide
    # whether it may call Commons. This also keeps --contact and .env behaviour aligned.
    args.contact = str(args.contact or os.getenv("TRACKSIDE_CONTACT", "")).strip()
    if "commons" in selected_providers and not args.contact:
        raise SystemExit(
            "Wikimedia Commons was selected but no contact was supplied. "
            "Pass --contact with a real project contact URL/email or set TRACKSIDE_CONTACT."
        )
    session = new_session(args.contact)
    rows: list[dict] = []
    report: list[dict] = []
    provider_blocked: set[str] = set()
    slots = ["profile", "gallery-1", "gallery-2", "gallery-3", "gallery-4", "gallery-5"]
    total = len(drivers) * len(slots)
    index = 0
    print(f"Discovering image candidates for {len(drivers)} drivers / {total} image slots.")
    provider_labels = {
        "openverse": "Openverse (Wikimedia/Flickr results filtered locally)",
        "commons": "Wikimedia Commons",
    }
    print("Search providers:", " then ".join(provider_labels[p] for p in selected_providers))
    for driver in drivers:
        for slot in slots:
            index += 1
            candidates, attempted, errors, queries_tried, provider_stats = search_for_slot(session, driver, slot, args, provider_blocked)
            rows.extend(candidates)
            report.append({
                "Scope": driver["scope"], "Driver": driver["name"], "Driver Slug": driver["slug"],
                "Slot": slot, "Query": driver["queries"][slot], "Providers Attempted": ";".join(attempted),
                "Search Queries Tried": " | ".join(queries_tried),
                "Openverse Raw Results": str(provider_stats["openverse"]["raw"]),
                "Openverse Accepted": str(provider_stats["openverse"]["accepted"]),
                "Commons Raw Results": str(provider_stats["commons"]["raw"]),
                "Commons Accepted": str(provider_stats["commons"]["accepted"]),
                "Candidate Count": str(len(candidates)), "Status": "CANDIDATES FOUND" if candidates else "NO VERIFIED CANDIDATES",
                "Errors": " | ".join(errors),
            })
            print(
                f"[{index:03d}/{total:03d}] {driver['scope']} / {driver['name']} / {slot}: "
                f"{len(candidates)} candidates "
                f"(Openverse {provider_stats['openverse']['accepted']}/{provider_stats['openverse']['raw']} accepted/raw; "
                f"Commons {provider_stats['commons']['accepted']}/{provider_stats['commons']['raw']} accepted/raw)"
            )
    WORK_DIR.mkdir(parents=True, exist_ok=True)
    write_csv(CANDIDATES_CSV, rows, CSV_FIELDS)
    report_fields = [
        "Scope", "Driver", "Driver Slug", "Slot", "Query", "Providers Attempted",
        "Search Queries Tried", "Openverse Raw Results", "Openverse Accepted",
        "Commons Raw Results", "Commons Accepted", "Candidate Count", "Status", "Errors",
    ]
    write_csv(WORK_DIR / "discovery_report.csv", report, report_fields)
    write_review_html(rows, REVIEW_HTML)
    slots_found = sum(1 for row in report if int(row["Candidate Count"]) > 0)
    print(f"\nDiscovery complete: {len(rows)} candidate records for {slots_found}/{total} slots.")
    print(f"Review page: {REVIEW_HTML}")
    print(f"Candidate CSV: {CANDIDATES_CSV}")
    if provider_blocked:
        print("Provider circuit breakers opened for this run:", ", ".join(sorted(provider_blocked)))
    print("No image files, CSVs in the existing audit, or Firestore documents were changed.")
    return 0


def read_approved(path: Path) -> list[dict]:
    rows, _ = read_csv(path)
    selected = [r for r in rows if str(r.get("Use", "")).strip().upper() in {"YES", "Y", "TRUE", "1"}]
    # Wikimedia Commons is a supported direct provider. Only Flickr is removed
    # from the provider lineup, so don't reuse the stricter Openverse-result
    # filter here (doing so incorrectly rejected every direct Commons approval).
    excluded = [r for r in selected if is_removed_source_for_staging(
        f"{r.get('Search Provider', '')} {r.get('Source Provider', '')}",
        str(r.get("Image URL", "")), str(r.get("Preview URL", "")), str(r.get("Source URL", "")),
    )]
    if excluded:
        print(f"[SKIP] Excluded {len(excluded)} approved row(s) from removed Flickr sources; approve replacements from Openverse or Wikimedia Commons.")
        excluded_ids = {id(row) for row in excluded}
        selected = [row for row in selected if id(row) not in excluded_ids]
    if not selected:
        raise ValueError(f"No eligible candidates are approved in {path}. Choose Openverse or Wikimedia Commons candidates; Flickr sources are disabled.")
    return selected


def validate_image_bytes(body: bytes, content_type_header: str) -> tuple[bytes, str]:
    content_type = content_type_header.split(";", 1)[0].strip().lower()
    if content_type not in ALLOWED_MIME_EXT:
        raise ValueError(f"Expected JPEG/PNG/WebP, received {content_type or 'unknown content type'}")
    if len(body) < 1024 or len(body) > MAX_DOWNLOAD_BYTES:
        raise ValueError(f"Image payload size outside limits: {len(body)} bytes")
    valid = (
        content_type == "image/jpeg" and body.startswith(b"\xff\xd8\xff")
        or content_type == "image/png" and body.startswith(b"\x89PNG\r\n\x1a\n")
        or content_type == "image/webp" and body[:4] == b"RIFF" and body[8:12] == b"WEBP"
    )
    if not valid:
        raise ValueError("Downloaded bytes do not match the declared image MIME type")
    return body, content_type


def download_candidate(
    session: requests.Session,
    candidate: dict,
    blocked_hosts: dict[str, float | None] | None = None,
) -> tuple[bytes, str, str, str, list[str]]:
    """Download the original image, then its independent preview/CDN URL.

    Commons often exposes originals on upload.wikimedia.org and resized image
    derivatives on thumb.wikimedia.org. If the original host is rate-limited,
    the preview URL is a useful alternate delivery host while retaining the
    original Commons source URL and licence metadata for attribution.
    """
    blocked_hosts = blocked_hosts if blocked_hosts is not None else {}
    urls = []
    for field in ("Image URL", "Preview URL"):
        value = str(candidate.get(field) or "").strip()
        if value and value not in urls:
            urls.append(value)

    failures: list[str] = []
    attempted_hosts: set[str] = set()
    if not urls:
        raise ValueError("Candidate has neither an Image URL nor a Preview URL")

    for url in urls:
        if not url.lower().startswith("https://"):
            failures.append(f"{field}: only HTTPS image URLs are accepted")
            continue
        requested_host = host_of(url)
        if not requested_host:
            failures.append(f"{url}: could not determine image host")
            continue
        if requested_host in attempted_hosts:
            continue
        attempted_hosts.add(requested_host)
        if requested_host in blocked_hosts:
            failures.append(f"{requested_host}: skipped after an earlier HTTP 429")
            continue

        try:
            with session.get(url, timeout=(15, 90), stream=True) as response:
                effective_url = response.url or url
                effective_host = host_of(effective_url) or requested_host
                retry_after = parse_retry_after(response.headers.get("Retry-After"))
                if response.status_code == 429:
                    blocked_hosts[effective_host] = retry_after
                    blocked_hosts[requested_host] = retry_after
                    failures.append(
                        f"{effective_host}: HTTP 429; host paused for this run; "
                        f"Retry-After={retry_after or 'unspecified'}"
                    )
                    continue
                if effective_host in blocked_hosts:
                    failures.append(f"{effective_host}: redirect target is paused after HTTP 429")
                    continue
                if response.status_code in {502, 503, 504}:
                    failures.append(f"{effective_host}: transient HTTP {response.status_code}")
                    continue
                response.raise_for_status()
                # Stream with an upper size bound rather than buffering unbounded responses.
                chunks = []
                total = 0
                for chunk in response.iter_content(chunk_size=128 * 1024):
                    if not chunk:
                        continue
                    total += len(chunk)
                    if total > MAX_DOWNLOAD_BYTES:
                        raise ValueError(f"Image exceeds {MAX_DOWNLOAD_BYTES} byte size limit")
                    chunks.append(chunk)
                body = b"".join(chunks)
                content_type = response.headers.get("Content-Type", "")
                image_body, mime = validate_image_bytes(body, content_type)
                return image_body, mime, effective_url, effective_host, failures
        except requests.RequestException as exc:
            failures.append(f"{requested_host}: {type(exc).__name__}: {exc}")
        except ValueError as exc:
            failures.append(f"{requested_host}: {exc}")

    raise RuntimeError("No usable image URL. " + " | ".join(failures))


def candidate_from_row(row: dict) -> dict:
    return {field: str(row.get(field, "") or "") for field in CSV_FIELDS}


def command_stage(args) -> int:
    approved_path = args.approved or APPROVED_CSV
    selected = read_approved(approved_path)
    grouped = defaultdict(list)
    for row in selected:
        key = (row["Scope"], row["Driver Slug"], row["Slot"])
        grouped[key].append(row)
    for key in grouped:
        provider_labels = {"Openverse": 0, "Wikimedia Commons": 1}
        grouped[key].sort(key=lambda r:(int(r.get("Candidate Rank") or 999), provider_labels.get(str(r.get("Search Provider", "")), 9)))
    load_environment()
    session = new_session(args.contact or os.getenv("TRACKSIDE_CONTACT", ""))
    blocked_hosts: dict[str, float | None] = {}
    used_assets_by_driver: dict[tuple[str, str], set[str]] = defaultdict(set)
    staged_rows = []
    print(f"Staging approved candidates for {len(grouped)} slots.")
    for i, (key, options) in enumerate(sorted(grouped.items()), 1):
        scope, slug, slot = key
        success = None
        failures = []
        for candidate_row in options:
            candidate = candidate_from_row(candidate_row)
            host = candidate.get("Source Host") or host_of(candidate.get("Image URL", ""))
            try:
                body, mime, downloaded_url, downloaded_host, download_failures = download_candidate(
                    session, candidate, blocked_hosts
                )
                failures.extend(download_failures)
                sha = hashlib.sha256(body).hexdigest()
                driver_key = (scope, slug)
                asset_keys = {sha, candidate.get("Source URL", ""), candidate.get("Image URL", "")}
                if asset_keys.intersection(used_assets_by_driver[driver_key]):
                    failures.append(f"{host}: duplicate image candidate within this driver's six slots")
                    continue
                extension = ALLOWED_MIME_EXT[mime]
                driver_stage_dir = STAGING_DIR / scope / slug
                driver_stage_dir.mkdir(parents=True, exist_ok=True)
                stage_path = driver_stage_dir / f"{slot}{extension}"
                temp = stage_path.with_suffix(stage_path.suffix + ".part")
                temp.write_bytes(body)
                temp.replace(stage_path)
                success = candidate.copy()
                used_assets_by_driver[driver_key].update(k for k in asset_keys if k)
                success.update({
                    "Staged File": stage_path.relative_to(ROOT).as_posix(),
                    "Download Status": "STAGED_OK", "Download Error": " | ".join(failures),
                    "Downloaded URL": downloaded_url, "Downloaded Host": downloaded_host,
                    "Mime Type": mime,
                    "Notes": (candidate.get("Notes", "") + f"; downloaded_from={downloaded_host}; sha256={sha}").strip("; "),
                })
                break
            except HostRateLimited as exc:
                blocked_hosts[exc.host] = exc.retry_after
                if host:
                    blocked_hosts[host] = exc.retry_after
                failures.append(f"{exc.host}: HTTP 429; host paused for this run; Retry-After={exc.retry_after or 'unspecified'}")
                print(f"[429] {exc.host}; trying another approved source for {scope}/{slug}/{slot}.")
            except Exception as exc:
                failures.append(f"{host}: {type(exc).__name__}: {exc}")
        if success:
            staged_rows.append(success)
            print(f"[{i:03d}/{len(grouped):03d}] [OK] {scope}/{slug}/{slot} <- {success['Search Provider']} via {success.get('Downloaded Host', success['Source Host'])}")
        else:
            failed = candidate_from_row(options[0])
            failed.update({"Staged File": "", "Download Status": "FAILED_NO_USABLE_APPROVED_FALLBACK", "Download Error": " | ".join(failures), "Downloaded URL": "", "Downloaded Host": ""})
            staged_rows.append(failed)
            print(f"[{i:03d}/{len(grouped):03d}] [SKIP] {scope}/{slug}/{slot}: no approved candidate downloaded successfully")
    WORK_DIR.mkdir(parents=True, exist_ok=True)
    write_csv(STAGE_REPORT, staged_rows, STAGE_FIELDS)
    write_staged_review_html(staged_rows, STAGED_REVIEW_HTML)
    successful = sum(1 for r in staged_rows if r.get("Download Status") == "STAGED_OK")
    print(f"\nStage complete: {successful}/{len(staged_rows)} slots downloaded.")
    print(f"Staged review: {STAGED_REVIEW_HTML}")
    print(f"Stage report: {STAGE_REPORT}")
    print("Staging does not modify frontend/public, existing reports, or Firestore.")
    return 0


def write_staged_review_html(rows: list[dict], output_path: Path) -> None:
    parts=[]
    for row in rows:
        path = row.get("Staged File", "")
        image_src = "../../" + path.replace("\\", "/") if path else ""
        safe=lambda v:html.escape(str(v or ""),quote=True)
        parts.append(f'''<article class="card"><h3>{safe(row.get('Driver'))} <small>{safe(row.get('Scope'))} · {safe(row.get('Slot'))}</small></h3>
{('<img src="'+safe(image_src)+'" alt="'+safe(row.get('Title'))+'">') if path else '<div class="failed">No staged image</div>'}
<p>{safe(row.get('Title'))}</p><p><b>Source:</b> {safe(row.get('Search Provider'))} / {safe(row.get('Source Provider'))}</p>
<p><b>Creator:</b> {safe(row.get('Attribution'))} · <b>Licence:</b> {safe(row.get('License'))}</p><p class="state">{safe(row.get('Download Status'))} {safe(row.get('Download Error'))}</p>
<p><a href="{safe(row.get('Source URL'))}" target="_blank" rel="noreferrer">Source page ↗</a></p></article>''')
    doc='''<!doctype html><html><head><meta charset="utf-8"><title>TrackSide staged image review</title><style>body{font:14px/1.45 system-ui;background:#0b1018;color:#edf2f8;padding:22px}.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(230px,1fr));gap:12px}.card{background:#111b29;border:1px solid #29384c;border-radius:12px;padding:12px}.card img{width:100%;height:180px;object-fit:contain;background:#05080d}.card h3{font-size:15px}.card small,.state{color:#9baabd}.failed{height:180px;display:grid;place-items:center;background:#271b1b;color:#ffc5c5}a{color:#93c5fd}p{font-size:12px}</style></head><body><h1>TrackSide staged image review</h1><p>Review all staged photos before applying. Incomplete drivers will be skipped by default.</p><div class="grid">'''+''.join(parts)+'''</div></body></html>'''
    output_path.write_text(doc,encoding="utf-8")


def slot_lookup(rows: list[dict], scope: str, slug: str, slot: str) -> int:
    for i, row in enumerate(rows):
        if (row.get("Media Scope"), row.get("Driver Slug"), row.get("Image Slot")) == (scope, slug, slot):
            return i
    raise KeyError(f"No matching media row in report for {scope}/{slug}/{slot}")


def manifest_lookup(rows: list[dict], scope: str, slug: str, slot: str) -> int:
    for i, row in enumerate(rows):
        if (row.get("Media Scope"), row.get("Driver Slug"), row.get("Image Slot")) == (scope, slug, slot):
            return i
    raise KeyError(f"No matching media row in manifest for {scope}/{slug}/{slot}")


def safe_project_path(relative: str) -> Path:
    path = (ROOT / relative.replace("\\", "/")).resolve()
    if ROOT.resolve() not in path.parents:
        raise ValueError(f"Unsafe path outside project root: {relative}")
    return path


def public_url(path: Path) -> str:
    return "/" + path.relative_to(PUBLIC_DIR).as_posix()


def backend_relative_image_path(path: Path) -> str:
    """Return a manifest path that resolves correctly from the backend folder."""
    return Path(os.path.relpath(path, BACKEND_DIR)).as_posix()


def firestore_entry(row: dict, final_path: Path, mime: str) -> dict:
    slot = row["Slot"]
    order = 0 if slot == "profile" else int(slot.split("-")[1])
    search_provider = row.get("Search Provider", "")
    commons_title = "File:" + row["Title"] if search_provider == "Wikimedia Commons" else ""
    return {
        "attribution": row.get("Attribution") or "Creator not listed by source",
        "caption": row.get("Title") or "",
        "commonsTitle": commons_title,
        "driverName": row["Driver"],
        "fileName": final_path.name,
        "license": row.get("License", ""),
        "licenseUrl": row.get("License URL", ""),
        "mimeType": mime,
        "order": order,
        "role": slot,
        "scope": row["Scope"],
        "slug": row["Driver Slug"],
        "sourceUrl": row.get("Source URL", ""),
        "url": public_url(final_path),
        "provider": search_provider,
        "sourceProvider": row.get("Source Provider", ""),
    }


def json_safe(value):
    if isinstance(value, dict):
        return {str(k): json_safe(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [json_safe(v) for v in value]
    if isinstance(value, (str, int, float, bool)) or value is None:
        return value
    if hasattr(value, "isoformat"):
        try:
            return value.isoformat()
        except Exception:
            pass
    return str(value)


def command_apply(args) -> int:
    stage_rows, _ = read_csv(STAGE_REPORT)
    staged = [r for r in stage_rows if r.get("Download Status") == "STAGED_OK" and r.get("Staged File")]

    # Optional allowlist keeps a partial update tightly scoped to the requested
    # driver(s) and scope. This is especially useful for a one-driver repair.
    requested_slugs = parse_driver_slug_list(getattr(args, "driver_slugs", ""))
    requested_scope = getattr(args, "scope", "all")
    if requested_scope != "all":
        staged = [r for r in staged if r.get("Scope") == requested_scope]
    if requested_slugs:
        staged = [r for r in staged if str(r.get("Driver Slug", "")).lower() in requested_slugs]

    gallery_only = bool(getattr(args, "gallery_only", False))
    ignored_profiles = 0
    if gallery_only:
        ignored_profiles = sum(1 for r in staged if r.get("Slot") == "profile")
        staged = [r for r in staged if r.get("Slot") in {"gallery-1", "gallery-2", "gallery-3", "gallery-4", "gallery-5"}]

    if not staged:
        if gallery_only:
            print("No successfully staged gallery images match the selected scope/driver filter. Nothing to apply.")
        else:
            print("No successfully staged images match the selected scope/driver filter. Nothing to apply.")
        return 1

    by_driver = defaultdict(list)
    for row in staged:
        by_driver[(row["Scope"], row["Driver Slug"])].append(row)

    if gallery_only:
        # Gallery-only mode deliberately accepts partial gallery sets. It updates
        # only successfully staged gallery roles. profileImage and every gallery
        # role absent from this stage report remain exactly as they are in Firestore.
        update_groups = by_driver
        print(
            f"GALLERY-ONLY MODE: {len(staged)} staged gallery slot(s) across "
            f"{len(update_groups)} driver document(s). Existing profileImage and "
            "unstaged gallery slots will be preserved."
        )
        if ignored_profiles:
            print(f"[INFO] Ignored {ignored_profiles} staged profile row(s); profile images will not be replaced.")
        for key, values in sorted(update_groups.items()):
            slots = sorted({v["Slot"] for v in values})
            missing = sorted({"gallery-1", "gallery-2", "gallery-3", "gallery-4", "gallery-5"} - set(slots))
            print(f"[READY] {key[0]}/{key[1]}: updating {len(slots)}/5 staged gallery slot(s); leaving {', '.join(missing) if missing else 'no gallery slots'} unchanged.")
    else:
        complete = {key: values for key, values in by_driver.items() if {v["Slot"] for v in values} == {"profile", "gallery-1", "gallery-2", "gallery-3", "gallery-4", "gallery-5"}}
        incomplete = {key: values for key, values in by_driver.items() if key not in complete}
        print(f"Staged slots: {len(staged)}; complete driver sets: {len(complete)}; incomplete driver sets held back: {len(incomplete)}.")
        for key, values in sorted(incomplete.items()):
            print(f"[HOLD] {key[0]}/{key[1]}: {len(values)}/6 slots staged; existing document and files will remain untouched.")
        if not complete:
            print("No complete six-image driver set is ready. Stage missing slots before applying.")
            return 1
        update_groups = complete

    report_rows, report_fields = read_csv(DOWNLOAD_REPORT)
    manifest_rows, manifest_fields = read_csv(UPLOAD_MANIFEST)
    report_fields = ensure_fields(report_rows, report_fields, ["Source Provider", "Source Title"])
    manifest_fields = ensure_fields(manifest_rows, manifest_fields, ["Source Provider"])

    # Every new image is staged before any live file or database write occurs.
    prepared = []
    touched_paths = set()
    for key, values in sorted(update_groups.items()):
        for row in values:
            scope, slug, slot = row["Scope"], row["Driver Slug"], row["Slot"]
            report_index = slot_lookup(report_rows, scope, slug, slot)
            manifest_index = manifest_lookup(manifest_rows, scope, slug, slot)
            old_relative = report_rows[report_index].get("Local File", "")
            old_path = safe_project_path(old_relative) if old_relative else (IMAGE_DIR / scope / slug / (slot + ".jpg"))
            staged_path = safe_project_path(row["Staged File"])
            if not staged_path.is_file():
                raise FileNotFoundError(f"Staged image missing: {staged_path}")
            ext = staged_path.suffix.lower()
            if ext not in {".jpg", ".jpeg", ".png", ".webp"}:
                raise ValueError(f"Unexpected staged image extension: {ext}")
            final_path = (IMAGE_DIR / scope / slug / f"{slot}{ext}").resolve()
            if ROOT.resolve() not in final_path.parents:
                raise ValueError(f"Unsafe destination path: {final_path}")
            touched_paths.add(old_path)
            touched_paths.add(final_path)
            prepared.append({
                "row": row, "scope": scope, "slug": slug, "slot": slot,
                "report_index": report_index, "manifest_index": manifest_index,
                "staged_path": staged_path, "old_path": old_path,
                "final_path": final_path, "mime": {".jpg":"image/jpeg",".jpeg":"image/jpeg",".png":"image/png",".webp":"image/webp"}[ext],
            })

    if not args.apply:
        print("DRY RUN ONLY: no live files, CSVs, or Firestore documents changed.")
        if gallery_only:
            print(f"Would replace {len(prepared)} gallery image file(s) across {len(update_groups)} driver_media document(s).")
            print("Existing profileImage values and all unstaged gallery slots will be preserved.")
        else:
            print(f"Would replace {len(prepared)} image files across {len(update_groups)} complete driver documents.")
        print("Use apply --apply only after checking staged_review.html in a browser.")
        return 0

    # Prepare driver_media document values. Only profileImage/galleryImages and
    # the standard document-level media fields are updated; statistics/ELO are
    # not in this collection and drivers.imageurl is never touched.
    from dotenv import load_dotenv
    load_dotenv(ROOT / ".env", override=False)
    load_dotenv(BACKEND_DIR / ".env", override=False)
    sys.path.insert(0, str(BACKEND_DIR))
    from services.firestore_services import db

    firestore_docs = {}
    for key, values in update_groups.items():
        scope, slug = key
        doc_id = f"{scope}-{slug}"
        ref = db.collection("driver_media").document(doc_id)
        snapshot = ref.get()
        before = snapshot.to_dict() or {}
        after = deepcopy(before)
        for item in values:
            final_path = next(p["final_path"] for p in prepared if p["scope"] == scope and p["slug"] == slug and p["slot"] == item["Slot"])
            entry = firestore_entry(item, final_path, next(p["mime"] for p in prepared if p["scope"] == scope and p["slug"] == slug and p["slot"] == item["Slot"]))
            if item["Slot"] == "profile":
                # This branch is reachable only in the default full-six-slot mode.
                # --gallery-only filters profile rows out before preparation.
                if gallery_only:
                    raise AssertionError("Gallery-only mode must never write profileImage")
                after["profileImage"] = entry
            elif item["Slot"].startswith("gallery-"):
                gallery = [g for g in (after.get("galleryImages") or []) if g.get("role") != item["Slot"]]
                gallery.append(entry)
                after["galleryImages"] = sorted(gallery, key=lambda g:int(g.get("order", 0)))
            else:
                raise ValueError(f"Unsupported staged image slot: {item['Slot']}")
        after.update({
            "driverName": values[0]["Driver"], "scope": scope, "driverSlug": slug,
            "imageHost": "local-static", "schemaVersion": 3, "updatedAt": utc_stamp(),
        })
        firestore_docs[key] = {"ref": ref, "before": deepcopy(before), "after": after, "exists": bool(snapshot.exists)}

    timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    backup_dir = ROOT / "data" / "driver_image_manager_backups" / timestamp
    backup_dir.mkdir(parents=True, exist_ok=True)
    backup_manifest = []
    to_backup = set(touched_paths) | {DOWNLOAD_REPORT, UPLOAD_MANIFEST}
    for path in sorted(to_backup, key=lambda p:str(p)):
        if path.is_file():
            try:
                rel = path.relative_to(ROOT)
            except ValueError:
                rel = Path("external") / path.name
            backup_path = backup_dir / rel
            backup_path.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(path, backup_path)
            backup_manifest.append({"path": rel.as_posix(), "backup": backup_path.relative_to(backup_dir).as_posix()})
    firestore_before = {
        "createdAt": utc_stamp(), "collection": "driver_media",
        "documents": [
            {"documentId": f"{scope}-{slug}", "exists": item["exists"], "dataBeforeApply": json_safe(item["before"])}
            for (scope, slug), item in sorted(firestore_docs.items())
        ],
        "note": "Only driver_media documents are included. drivers, imageurl, stats and ELO were not read or modified.",
    }
    (backup_dir / "FIRESTORE_BEFORE.json").write_text(json.dumps(firestore_before, indent=2, ensure_ascii=False), encoding="utf-8")
    (backup_dir / "BACKUP_MANIFEST.json").write_text(json.dumps(backup_manifest, indent=2), encoding="utf-8")

    try:
        for item in prepared:
            item["final_path"].parent.mkdir(parents=True, exist_ok=True)
            temp = item["final_path"].with_suffix(item["final_path"].suffix + ".new")
            shutil.copy2(item["staged_path"], temp)
            temp.replace(item["final_path"])
            # Old extension is retained in the backup but no longer referenced.

            r = report_rows[item["report_index"]]
            r.update({
                "Status": "MULTI-SOURCE REPLACED",
                "Commons File": ("File:" + item["row"]["Title"]) if item["row"].get("Search Provider") == "Wikimedia Commons" else "",
                "Source URL": item["row"].get("Source URL", ""),
                "Local File": item["final_path"].relative_to(ROOT).as_posix(),
                "Local URL": public_url(item["final_path"]),
                "Attribution": item["row"].get("Attribution", ""),
                "License": item["row"].get("License", ""),
                "License URL": item["row"].get("License URL", ""),
                "Description": item["row"].get("Title", ""),
                "Matched Query": item["row"].get("Query", ""),
                "Error": "", "Source Provider": item["row"].get("Source Provider", ""),
                "Source Title": item["row"].get("Title", ""),
            })
            m = manifest_rows[item["manifest_index"]]
            m.update({
                "Selected Image URL": item["row"].get("Source URL", ""),
                "Attribution": item["row"].get("Attribution", ""),
                "License": item["row"].get("License", ""),
                "Source URL": item["row"].get("Source URL", ""),
                "License URL": item["row"].get("License URL", ""),
                "Caption": item["row"].get("Title", ""),
                "Local Image Path": backend_relative_image_path(item["final_path"]),
                "Source Provider": item["row"].get("Source Provider", ""),
            })

        write_csv(DOWNLOAD_REPORT, report_rows, report_fields)
        write_csv(UPLOAD_MANIFEST, manifest_rows, manifest_fields)
        batch = db.batch()
        for item in firestore_docs.values():
            batch.set(item["ref"], item["after"], merge=True)
        batch.commit()
    except Exception:
        print("[ERROR] Apply failed. Restoring local image files and CSVs from backup.", file=sys.stderr)
        for entry in backup_manifest:
            original = ROOT / entry["path"]
            backup_path = backup_dir / entry["backup"]
            if backup_path.exists():
                original.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(backup_path, original)
        # Remove newly created target files that had no old file to restore.
        backed_up = {str((ROOT / entry["path"]).resolve()) for entry in backup_manifest}
        for path in touched_paths:
            if str(path.resolve()) not in backed_up and path.exists() and path.is_file():
                path.unlink()
        raise

    print("\nApply completed successfully.")
    print(f"Backup: {backup_dir}")
    print(f"Image files replaced: {len(prepared)}")
    print(f"Driver media documents updated: {len(firestore_docs)}")
    if gallery_only:
        print("Gallery-only update: existing profileImage and all unstaged gallery entries were preserved.")
    else:
        print("Only driver_media profileImage/galleryImages metadata was updated.")
    print("drivers.imageurl, driver statistics, ELO history, and unrelated drivers were not changed.")
    print("Old-extension image files may remain on disk for rollback; updated Firestore URLs point to the new files.")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    discover = sub.add_parser("discover", help="Search licensed image sources and produce a review page.")
    discover.add_argument("--scope", choices=["all", "current", "legacy"], default="all")
    discover.add_argument(
        "--providers", nargs="+", choices=list(PROVIDER_ORDER), default=list(PROVIDER_ORDER),
        help="Providers to search, in order. Use --providers commons to avoid Openverse while it is rate-limited; default: openverse commons.",
    )
    discover.add_argument("--include-driver-slugs", default="", help="Optional comma/semicolon-separated allowlist of driver slugs.")
    discover.add_argument("--exclude-driver-slugs", default="", help="Optional comma/semicolon-separated exclusion list; e.g. alexander-albon when already completed.")
    discover.add_argument("--limit-drivers", type=int, default=0, help="Smoke-test only the first N drivers after scope/include/exclude filters.")
    discover.add_argument("--candidates-per-slot", type=int, default=4)
    discover.add_argument("--per-provider", type=int, default=8)
    discover.add_argument("--minimum-hosts", type=int, default=2, help="Keep searching providers until this many distinct image hosts are found, when available.")
    discover.add_argument("--delay", type=float, default=0.8, help="Pause between API requests; keep low concurrency (serial by design).")
    discover.add_argument("--contact", default=os.getenv("TRACKSIDE_CONTACT", ""), help="A public contact URL/email for Wikimedia API User-Agent.")

    stage = sub.add_parser("stage", help="Download approved candidates, falling back across approved hosts on 429.")
    stage.add_argument("--approved", type=Path, default=None, help="Approved CSV exported from review_candidates.html.")
    stage.add_argument("--contact", default=os.getenv("TRACKSIDE_CONTACT", ""))

    apply = sub.add_parser("apply", help="Dry-run by default; add --apply to update local library and Firestore.")
    apply.add_argument("--apply", action="store_true", help="Commit staged images, CSV metadata and driver_media docs.")
    apply.add_argument(
        "--gallery-only", action="store_true",
        help="Update only successfully staged gallery slots; never replace profileImage and leave unstaged gallery slots unchanged.",
    )
    apply.add_argument(
        "--scope", choices=["all", "current", "legacy"], default="all",
        help="Optionally restrict apply to the current or legacy media scope.",
    )
    apply.add_argument(
        "--driver-slugs", default="",
        help="Optional comma/semicolon-separated driver slug allowlist for apply, e.g. liam-lawson.",
    )

    return parser


def main() -> int:
    load_environment()
    args = build_parser().parse_args()
    if args.command == "discover":
        if args.candidates_per_slot < 1 or args.per_provider < 1 or args.minimum_hosts < 1:
            raise SystemExit("Candidate and source-host counts must be at least 1.")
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
        raise SystemExit("Cancelled. No live library or Firestore changes are made before apply --apply.")
