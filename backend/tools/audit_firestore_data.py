"""Read-only TrackSide Firestore data-quality audit.

Run from backend with the project's configured ADC credentials:
    python tools/audit_firestore_data.py

Writes exports/trackside_data_audit.json. This script never modifies Firestore.
"""
from __future__ import annotations

import argparse
import json
import re
from collections import defaultdict
from datetime import date, datetime
from difflib import SequenceMatcher
from pathlib import Path
from typing import Any
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from services.firestore_services import db

BACKEND_DIR = Path(__file__).resolve().parents[1]
DEFAULT_COLLECTIONS = [
    "drivers",
    "teams",
    "circuits",
    "news",
    "schedule",
    "race_results",
    "driver_standings",
    "constructor_standings",
    "driver_elo",
]

REQUIRED_FIELDS = {
    "drivers": ["name", "team", "nationality", "summary", "grand_prix_entered", "career_points", "wins", "podiums", "pole_positions", "fastest_laps"],
    "teams": ["name", "nationality", "summary", "currentDrivers", "teamPrincipal", "base", "powerUnit", "championships", "raceWins"],
    "circuits": ["name", "country", "location", "firstGrandPrix", "length", "turns", "laps", "raceDistance", "lapRecord", "currentChampion", "mostWinsDriver", "latitude", "longitude"],
    "news": ["title", "description", "url", "published", "source"],
    "driver_standings": ["year", "driver_id", "name", "position", "points"],
    "constructor_standings": ["year", "constructor_id", "name", "position", "points"],
}

PLACEHOLDER_RE = re.compile(
    r"\b(?:may refer to|not available|unknown|n\s*/?\s*a|none|tbd|to be announced|"
    r"coming soon|no (?:biography|data|summary|information|description)|placeholder|"
    r"not listed|not set|unavailable)\b",
    re.IGNORECASE,
)
SECRET_KEY_RE = re.compile(r"(password|secret|token|credential|private.?key|api.?key)", re.I)
TRACKING_KEYS = {"fbclid", "gclid", "ocid", "ref", "source"}


def normalize_text(value: Any) -> str:
    text = str(value or "").casefold()
    text = re.sub(r"https?://\S+", " ", text)
    text = re.sub(r"[^a-z0-9]+", " ", text)
    return " ".join(text.split())


def normalize_url(value: Any) -> str:
    if not isinstance(value, str) or not value.strip():
        return ""
    try:
        parsed = urlsplit(value.strip())
        host = (parsed.hostname or "").casefold().removeprefix("www.")
        port = f":{parsed.port}" if parsed.port else ""
        query = [
            (key, val)
            for key, val in parse_qsl(parsed.query, keep_blank_values=True)
            if not key.casefold().startswith("utm_") and key.casefold() not in TRACKING_KEYS
        ]
        path = parsed.path.rstrip("/")
        return urlunsplit((parsed.scheme.casefold(), host + port, path, urlencode(sorted(query)), ""))
    except Exception:
        return value.strip().casefold().rstrip("/")


def json_safe(value: Any, key: str = "") -> Any:
    if SECRET_KEY_RE.search(key):
        return "[REDACTED]"
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    if isinstance(value, dict):
        return {str(k): json_safe(v, str(k)) for k, v in value.items() if not SECRET_KEY_RE.search(str(k))}
    if isinstance(value, (list, tuple)):
        return [json_safe(item) for item in value]
    if hasattr(value, "latitude") and hasattr(value, "longitude"):
        return {"latitude": value.latitude, "longitude": value.longitude}
    if hasattr(value, "path") and value.__class__.__name__ == "DocumentReference":
        return value.path
    try:
        json.dumps(value)
        return value
    except TypeError:
        return str(value)


def collect_docs(collection_name: str) -> list[dict[str, Any]]:
    records = []
    for snapshot in db.collection(collection_name).stream():
        payload = snapshot.to_dict() or {}
        payload["_document_id"] = snapshot.id
        records.append(payload)
    return records


def find_field_issues(collection_name: str, records: list[dict[str, Any]]) -> list[dict[str, str]]:
    issues: list[dict[str, str]] = []
    required = REQUIRED_FIELDS.get(collection_name, [])
    for row in records:
        doc_id = str(row.get("_document_id", row.get("id", "")))
        for field in required:
            if row.get(field) in (None, "", [], {}):
                issues.append({"document_id": doc_id, "field": field, "issue": "missing_or_empty"})
        for field, value in row.items():
            if not isinstance(value, str):
                continue
            value = value.strip()
            if not value:
                continue
            if PLACEHOLDER_RE.search(value):
                issues.append({"document_id": doc_id, "field": str(field), "issue": "placeholder_or_vague_text", "value": value[:180]})
            elif field.casefold() in {"summary", "bio", "biography", "description"} and len(value) < 30:
                issues.append({"document_id": doc_id, "field": str(field), "issue": "very_short_text", "value": value[:180]})
    return issues


def duplicate_groups(collection_name: str, records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    groups: dict[str, list[dict[str, Any]]] = defaultdict(list)
    if collection_name == "news":
        for row in records:
            url_key = normalize_url(row.get("url") or row.get("link"))
            title_key = normalize_text(row.get("title") or row.get("headline"))
            published = str(row.get("published") or row.get("publishedAt") or "")
            day = published[:10] or "undated"
            if url_key:
                groups[f"url:{url_key}"].append(row)
            if title_key:
                groups[f"title:{title_key}:{day}"].append(row)
    elif collection_name in {"drivers", "teams", "circuits"}:
        for row in records:
            key = normalize_text(row.get("name") or row.get("Name"))
            if key:
                groups[f"name:{key}"].append(row)
    elif collection_name in {"driver_standings", "constructor_standings"}:
        id_field = "driver_id" if collection_name == "driver_standings" else "constructor_id"
        for row in records:
            year = row.get("year")
            key = normalize_text(row.get(id_field) or row.get("id"))
            if year is not None and key:
                groups[f"season:{year}:{key}"].append(row)

    result = []
    seen_doc_sets = set()
    for key, rows in groups.items():
        ids = sorted({str(row.get("_document_id", row.get("id", ""))) for row in rows})
        if len(ids) < 2:
            continue
        signature = tuple(ids)
        if signature in seen_doc_sets:
            continue
        seen_doc_sets.add(signature)
        result.append({"fingerprint": key, "document_ids": ids, "count": len(ids)})

    # Report near-identical article headlines as candidates, not as confirmed duplicates.
    if collection_name == "news":
        news_rows = [r for r in records if normalize_text(r.get("title") or r.get("headline"))]
        for index, left in enumerate(news_rows):
            left_title = normalize_text(left.get("title") or left.get("headline"))
            for right in news_rows[index + 1:]:
                right_title = normalize_text(right.get("title") or right.get("headline"))
                if left.get("_document_id", left.get("id")) == right.get("_document_id", right.get("id")):
                    continue
                similarity = SequenceMatcher(None, left_title, right_title).ratio()
                if similarity >= 0.90 and left_title != right_title:
                    result.append({
                        "fingerprint": f"near_title_similarity:{similarity:.3f}",
                        "document_ids": [str(left.get("_document_id", left.get("id"))), str(right.get("_document_id", right.get("id")))],
                        "count": 2,
                        "review_required": True,
                    })
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description="Read-only Firestore data-quality audit for TrackSide.")
    parser.add_argument("--output", default=str(BACKEND_DIR / "exports" / "trackside_data_audit.json"))
    parser.add_argument("--collections", nargs="+", default=DEFAULT_COLLECTIONS)
    args = parser.parse_args()

    report: dict[str, Any] = {
        "project": "f1-info-87b20",
        "read_only": True,
        "collections": {},
        "notes": [
            "No Firestore documents were changed or deleted.",
            "Duplicate candidates require review; similar headlines are not automatically deleted.",
            "Sensitive-looking fields are excluded/redacted from the export.",
        ],
    }

    print("TrackSide Firestore data-quality audit (READ ONLY)")
    for collection_name in args.collections:
        try:
            records = collect_docs(collection_name)
        except Exception as exc:
            report["collections"][collection_name] = {"error": str(exc)}
            print(f"- {collection_name}: ERROR — {exc}")
            continue
        issues = find_field_issues(collection_name, records)
        duplicates = duplicate_groups(collection_name, records)
        report["collections"][collection_name] = {
            "document_count": len(records),
            "field_issues": issues,
            "duplicate_candidates": duplicates,
            "documents": [json_safe(row) for row in records],
        }
        print(
            f"- {collection_name}: {len(records)} documents, "
            f"{len(issues)} field issues, {len(duplicates)} duplicate groups"
        )

    output = Path(args.output).expanduser().resolve()
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    print(f"\nAudit written to: {output}")
    print("No Firestore writes/deletes were performed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
