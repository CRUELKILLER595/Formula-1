"""Apply narrowly scoped, audit-backed TrackSide Firestore repairs.

Default invocation is a dry run. Writes are enabled only by one or more
explicit action flags. No Firestore document is deleted by this script.

Examples (run from backend):
  python tools/apply_audit_repairs.py
  python tools/apply_audit_repairs.py --apply-profiles
  python tools/apply_audit_repairs.py --mark-exact-news-url-duplicates
  python tools/apply_audit_repairs.py --mark-circuit-alias
  python tools/apply_audit_repairs.py --apply-profiles --mark-exact-news-url-duplicates --mark-circuit-alias
"""
from __future__ import annotations

import argparse
import json
import re
from collections import defaultdict
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from services.firestore_services import db

BACKEND_DIR = Path(__file__).resolve().parents[1]
EXPORT_DIR = BACKEND_DIR / "exports"
VERIFIED_DATE = "2026-11-22"

TEAM_NATIONALITIES = {
    "ALP": ("Alpine", "French"),
    "CAD": ("Cadillac", "American"),
    "RBR": ("Red Bull Racing", "Austrian"),
    "VCARB": ("Racing Bulls", "Italian"),
}

DRIVER_FIXES = {
    "RUS": {
        "name": "George Russell",
        "fields": {
            "summary": (
                "George Russell is a British Formula One driver who made his Grand Prix "
                "debut with Williams in 2019 and joined Mercedes as a full-time race "
                "driver in 2022. He won his first Grand Prix at the 2022 São Paulo Grand "
                "Prix. By the end of the 2026 season, his career record includes eight "
                "Grand Prix wins, 32 podiums and 13 pole positions. He races for Mercedes."
            ),
            "wins": 8,
            "podiums": 32,
            "pole_positions": 13,
            "championships": 0,
        },
        "source": "https://www.formula1.com/en/drivers/george-russell",
    },
    "SAI": {
        "name": "Carlos Sainz",
        "fields": {
            "summary": (
                "Carlos Sainz is a Spanish Formula One driver who made his Grand Prix "
                "debut with Toro Rosso in 2015. He went on to race for Renault, McLaren "
                "and Ferrari before joining Williams in 2025. His career record includes "
                "four Grand Prix victories, 29 podiums and six pole positions. He races "
                "for Williams in 2026."
            ),
            "wins": 4,
            "podiums": 29,
            "pole_positions": 6,
            "championships": 0,
        },
        "source": "https://www.formula1.com/en/drivers/carlos-sainz",
    },
}

AMR_FIX = {
    "name": "Aston Martin",
    "fields": {
        # The official F1 team profile uses 2018 as the first entry for the
        # current Silverstone-based team lineage; Aston Martin branding started 2021.
        "identitySince": 2021,
        "firstTeamEntry": 2018,
        "joinedF1": 2018,
        "entryHistoryNote": (
            "The current team entry traces back to 2018. The team adopted the Aston "
            "Martin identity for the 2021 Formula One season."
        ),
    },
    "sources": [
        "https://www.formula1.com/en/teams/aston-martin",
        "https://www.formula1.com/en/latest/article/racing-point-set-to-become-aston-martin-racing-for-2021.2YwShWhMbZr2NK1M4Q1nMn",
    ],
}

TRACKING_KEYS = {"fbclid", "gclid", "ocid", "ref", "source"}
BATCH_LIMIT = 400


def normalize_text(value: Any) -> str:
    return re.sub(r"[^a-z0-9]+", " ", str(value or "").casefold()).strip()


def normalize_url(value: Any) -> str:
    """Normalize only unambiguously equivalent URL variants."""
    if not isinstance(value, str) or not value.strip():
        return ""
    try:
        parsed = urlsplit(value.strip())
        host = (parsed.hostname or "").casefold().removeprefix("www.")
        if not host:
            return value.strip().casefold().rstrip("/")
        port = f":{parsed.port}" if parsed.port else ""
        query = [
            (key, val)
            for key, val in parse_qsl(parsed.query, keep_blank_values=True)
            if not key.casefold().startswith("utm_") and key.casefold() not in TRACKING_KEYS
        ]
        return urlunsplit((parsed.scheme.casefold() or "https", host + port,
                           parsed.path.rstrip("/"), urlencode(sorted(query)), ""))
    except Exception:
        return value.strip().casefold().rstrip("/")


def json_safe(value: Any) -> Any:
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    if isinstance(value, dict):
        return {str(k): json_safe(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [json_safe(v) for v in value]
    if hasattr(value, "latitude") and hasattr(value, "longitude"):
        return {"latitude": value.latitude, "longitude": value.longitude}
    try:
        json.dumps(value)
        return value
    except TypeError:
        return str(value)


def write_backup(label: str, records: list[dict[str, Any]]) -> Path:
    EXPORT_DIR.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    path = EXPORT_DIR / f"firestore_backup_{label}_{stamp}.json"
    path.write_text(
        json.dumps({"project": "f1-info-87b20", "created_at": datetime.now(timezone.utc).isoformat(),
                    "records": json_safe(records)}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print(f"Backup written: {path}")
    return path


def fetch_doc(collection: str, document_id: str):
    snapshot = db.collection(collection).document(document_id).get()
    if not snapshot.exists:
        return None
    return snapshot


def profile_plan() -> tuple[list[tuple[Any, dict[str, Any]]], list[dict[str, Any]]]:
    updates: list[tuple[Any, dict[str, Any]]] = []
    backups: list[dict[str, Any]] = []

    print("\nPROFILE FIELDS")
    for document_id, (expected_name, nationality) in TEAM_NATIONALITIES.items():
        snapshot = fetch_doc("teams", document_id)
        if snapshot is None:
            print(f"[NOT FOUND] teams/{document_id}; skipped")
            continue
        current = snapshot.to_dict() or {}
        if normalize_text(current.get("name")) != normalize_text(expected_name):
            print(f"[NAME MISMATCH] teams/{document_id}: {current.get('name')!r}; skipped")
            continue
        if str(current.get("nationality") or "").strip() == nationality:
            print(f"[UNCHANGED] teams/{document_id} {expected_name}: nationality already {nationality}")
            continue
        payload = {
            "nationality": nationality,
            "dataVerifiedAt": VERIFIED_DATE,
            "dataSources": {"team_profile": "https://www.formula1.com/en/teams"},
        }
        print(f"[TEAM] teams/{document_id}: {current.get('nationality')!r} -> {nationality}")
        updates.append((snapshot.reference, payload))
        backups.append({"collection": "teams", "document_id": document_id, "data": current})

    for document_id, fix in DRIVER_FIXES.items():
        snapshot = fetch_doc("drivers", document_id)
        if snapshot is None:
            print(f"[NOT FOUND] drivers/{document_id}; skipped")
            continue
        current = snapshot.to_dict() or {}
        if normalize_text(current.get("name")) != normalize_text(fix["name"]):
            print(f"[NAME MISMATCH] drivers/{document_id}: {current.get('name')!r}; skipped")
            continue
        payload = {
            **fix["fields"],
            "dataVerifiedAt": VERIFIED_DATE,
            "dataSources": {"official_f1_profile": fix["source"]},
        }
        print(f"[DRIVER] drivers/{document_id}: summary and official career totals -> update")
        updates.append((snapshot.reference, payload))
        backups.append({"collection": "drivers", "document_id": document_id, "data": current})

    amr = fetch_doc("teams", "AMR")
    if amr is not None:
        current = amr.to_dict() or {}
        if normalize_text(current.get("name")) == normalize_text(AMR_FIX["name"]):
            payload = {
                **AMR_FIX["fields"],
                "dataVerifiedAt": VERIFIED_DATE,
                "dataSources": {
                    "team_profile": AMR_FIX["sources"][0],
                    "team_identity_history": AMR_FIX["sources"][1],
                },
            }
            print("[TEAM] teams/AMR: identitySince=2021; firstTeamEntry/joinedF1=2018")
            updates.append((amr.reference, payload))
            backups.append({"collection": "teams", "document_id": "AMR", "data": current})

    return updates, backups


def collect_exact_news_url_groups():
    groups: dict[str, list[Any]] = defaultdict(list)
    snapshots = list(db.collection("news").stream())
    for snapshot in snapshots:
        data = snapshot.to_dict() or {}
        # Already marked aliases are left alone; their canonical document is retained.
        if data.get("duplicateOf"):
            continue
        key = normalize_url(data.get("url") or data.get("link"))
        if key:
            groups[key].append(snapshot)
    return [rows for rows in groups.values() if len(rows) > 1]


def news_quality(data: dict[str, Any]) -> int:
    description = str(data.get("description") or "").strip()
    content = str(data.get("content") or "").strip()
    return (
        min(len(description), 1000)
        + min(len(content), 2500) // 2
        + (250 if data.get("image") or data.get("imageUrl") else 0)
        + (100 if data.get("source") else 0)
        + (50 if data.get("published") or data.get("publishedAt") else 0)
    )


def merge_news_payload(snapshots: list[Any], canonical_snapshot: Any) -> dict[str, Any]:
    ordered = sorted(
        snapshots,
        key=lambda snap: (news_quality(snap.to_dict() or {}), snap.id == canonical_snapshot.id, snap.id),
        reverse=True,
    )
    merged: dict[str, Any] = {}
    excluded = {"duplicateOf", "isDuplicate", "duplicateReason", "duplicateMergedAt"}
    all_sources: list[str] = []
    for snapshot in ordered:
        data = snapshot.to_dict() or {}
        source = str(data.get("source") or "").strip()
        if source and source not in all_sources:
            all_sources.append(source)
        for key, value in data.items():
            if key in excluded or key.startswith("_"):
                continue
            if key not in merged or merged[key] in (None, "", [], {}):
                if value not in (None, "", [], {}):
                    merged[key] = value
    if all_sources:
        merged["alternateSources"] = all_sources
    merged["duplicateDocumentIds"] = sorted(s.id for s in snapshots if s.id != canonical_snapshot.id)
    merged["duplicateCount"] = len(snapshots)
    return merged


def print_news_duplicate_plan(groups: list[list[Any]]) -> None:
    duplicate_docs = sum(len(group) - 1 for group in groups)
    print(f"\nEXACT NEWS URL DUPLICATES: {len(groups)} groups; {duplicate_docs} extra documents")
    for group in sorted(groups, key=lambda g: len(g), reverse=True)[:12]:
        ordered = sorted(group, key=lambda s: (news_quality(s.to_dict() or {}), s.id), reverse=True)
        canonical = ordered[0]
        data = canonical.to_dict() or {}
        title = data.get("title") or "(untitled)"
        print(f"  canonical={canonical.id}; copies={len(group)}; title={title[:100]}")
    if len(groups) > 12:
        print(f"  ... and {len(groups) - 12} more exact-URL groups")


def mark_exact_news_url_duplicates() -> None:
    groups = collect_exact_news_url_groups()
    if not groups:
        print("No unmarked exact-canonical-URL duplicate groups found.")
        return

    backup_records = []
    for group in groups:
        for snapshot in group:
            backup_records.append({"collection": "news", "document_id": snapshot.id,
                                   "data": snapshot.to_dict() or {}})
    write_backup("news_exact_url_duplicates", backup_records)

    batch = db.batch()
    pending = 0
    now = datetime.now(timezone.utc).isoformat()
    marked = 0
    for group in groups:
        ordered = sorted(group, key=lambda s: (news_quality(s.to_dict() or {}), s.id), reverse=True)
        canonical = ordered[0]
        merged = merge_news_payload(group, canonical)
        batch.set(canonical.reference, merged, merge=True)
        pending += 1
        if pending >= BATCH_LIMIT:
            batch.commit(); batch = db.batch(); pending = 0
        for duplicate in ordered[1:]:
            batch.set(duplicate.reference, {
                "duplicateOf": canonical.id,
                "isDuplicate": True,
                "duplicateReason": "same_canonical_url",
                "duplicateMergedAt": now,
            }, merge=True)
            pending += 1
            marked += 1
            if pending >= BATCH_LIMIT:
                batch.commit(); batch = db.batch(); pending = 0
    if pending:
        batch.commit()
    print(f"Marked {marked} exact-URL duplicate documents. No document was deleted.")



def media_normalization_plan() -> tuple[list[tuple[Any, dict[str, Any]]], list[dict[str, Any]]]:
    """Trim driver image URLs and make legacy circuit imageurl match imageUrl."""
    updates: list[tuple[Any, dict[str, Any]]] = []
    backups: list[dict[str, Any]] = []

    print("\nMEDIA FIELD NORMALIZATION")
    for collection in ("drivers", "circuits"):
        for snapshot in db.collection(collection).stream():
            current = snapshot.to_dict() or {}
            payload: dict[str, Any] = {}

            if collection == "drivers":
                legacy_url = current.get("imageurl")
                if isinstance(legacy_url, str) and legacy_url != legacy_url.strip():
                    payload["imageurl"] = legacy_url.strip()
            else:
                # `imageUrl` is the canonical field used by the frontend and was
                # valid for the affected circuit records in the supplied audit.
                canonical_url = current.get("imageUrl")
                legacy_url = current.get("imageurl")
                if isinstance(canonical_url, str) and canonical_url.strip().startswith(("/static/", "https://", "http://")):
                    canonical_url = canonical_url.strip()
                    if legacy_url != canonical_url:
                        payload["imageurl"] = canonical_url

                for field in ("name", "location"):
                    value = current.get(field)
                    if isinstance(value, str) and value != value.strip():
                        payload[field] = value.strip()

            if payload:
                print(f"[{collection}] {snapshot.id}: normalize {', '.join(sorted(payload))}")
                updates.append((snapshot.reference, payload))
                backups.append({"collection": collection, "document_id": snapshot.id, "data": current})

    print(f"Media/text normalization plan: {len(updates)} documents would be updated.")
    return updates, backups


def apply_media_normalization() -> None:
    updates, backups = media_normalization_plan()
    if not updates:
        print("No media/text normalization needed.")
        return

    write_backup("media_field_normalization", backups)
    batch = db.batch()
    pending = 0
    for reference, payload in updates:
        batch.set(reference, payload, merge=True)
        pending += 1
        if pending >= BATCH_LIMIT:
            batch.commit(); batch = db.batch(); pending = 0
    if pending:
        batch.commit()
    print(f"Normalized media/text fields in {len(updates)} documents. No documents were deleted.")

def circuit_alias_plan() -> tuple[Any | None, Any | None]:
    canonical = fetch_doc("circuits", "villeneuve")
    alias = fetch_doc("circuits", "montreal")
    print("\nCIRCUIT DUPLICATE")
    if canonical is None or alias is None:
        print("[NOT FOUND] expected circuits/villeneuve and circuits/montreal documents")
        return None, None
    canonical_data = canonical.to_dict() or {}
    alias_data = alias.to_dict() or {}
    if normalize_text(canonical_data.get("name")) != normalize_text(alias_data.get("name")):
        print("[NAME MISMATCH] the two circuit documents no longer have the same name; skipped")
        return None, None
    print("Canonical: circuits/villeneuve")
    print("Alias: circuits/montreal")
    print("Both represent Circuit Gilles-Villeneuve. Alias will remain as a redirect record.")
    return canonical, alias


def mark_circuit_alias() -> None:
    canonical, alias = circuit_alias_plan()
    if canonical is None or alias is None:
        return
    canonical_data = canonical.to_dict() or {}
    alias_data = alias.to_dict() or {}
    backup = [
        {"collection": "circuits", "document_id": canonical.id, "data": canonical_data},
        {"collection": "circuits", "document_id": alias.id, "data": alias_data},
    ]
    write_backup("circuit_gilles_villeneuve_alias", backup)

    # Only copy useful fields missing in the canonical document; deliberately
    # ignore the malformed legacy `imageurl` field in circuits/montreal.
    updates: dict[str, Any] = {}
    for key in ("location", "mostWinsDriver", "currentChampion", "summary", "country", "firstGrandPrix"):
        current = canonical_data.get(key)
        source = alias_data.get(key)
        if current in (None, "", [], {}) and source not in (None, "", [], {}):
            updates[key] = source
    updates.setdefault("location", "Parc Jean-Drapeau, Montréal, Québec")
    updates["name"] = "Circuit Gilles-Villeneuve"
    updates["dataVerifiedAt"] = VERIFIED_DATE
    updates["dataSources"] = {"duplicate_resolution": "Firestore audit: identical normalized circuit name"}

    now = datetime.now(timezone.utc).isoformat()
    batch = db.batch()
    batch.set(canonical.reference, updates, merge=True)
    batch.set(alias.reference, {
        "aliasOf": canonical.id,
        "isDuplicate": True,
        "duplicateReason": "same_circuit_name",
        "duplicateMergedAt": now,
    }, merge=True)
    batch.commit()
    print("Circuit alias marked. Both documents are preserved; API routes resolve montreal -> villeneuve.")


def main() -> int:
    parser = argparse.ArgumentParser(description="Dry-run or apply reviewed TrackSide Firestore repairs.")
    parser.add_argument("--apply-profiles", action="store_true",
                        help="Write missing team nationalities, repaired driver bios/career totals, and Aston Martin timeline fields.")
    parser.add_argument("--mark-exact-news-url-duplicates", action="store_true",
                        help="Merge duplicate data by identical canonical URL and mark duplicate documents as aliases; does not delete.")
    parser.add_argument("--mark-circuit-alias", action="store_true",
                        help="Mark circuits/montreal as an alias of circuits/villeneuve; does not delete.")
    parser.add_argument("--normalize-media-fields", action="store_true",
                        help="Trim driver image paths, repair legacy circuit imageurl mirrors, and trim circuit names/locations.")
    args = parser.parse_args()
    applying = (args.apply_profiles or args.mark_exact_news_url_duplicates
                or args.mark_circuit_alias or args.normalize_media_fields)
    print("TrackSide audit-backed repairs")
    print("PROJECT: f1-info-87b20")
    print("MODE:", "APPLY SELECTED OPERATIONS" if applying else "DRY RUN (no writes)")
    print("No Firestore documents will be deleted by this tool.")

    updates, profile_backups = profile_plan()
    news_groups = collect_exact_news_url_groups()
    print_news_duplicate_plan(news_groups)
    circuit_alias_plan()
    media_updates, media_backups = media_normalization_plan()

    if args.apply_profiles:
        if updates:
            write_backup("profile_repairs", profile_backups)
            batch = db.batch()
            pending = 0
            for reference, payload in updates:
                batch.set(reference, payload, merge=True)
                pending += 1
                if pending >= BATCH_LIMIT:
                    batch.commit(); batch = db.batch(); pending = 0
            if pending:
                batch.commit()
            print(f"Applied {len(updates)} profile document updates.")
        else:
            print("No profile updates needed.")

    if args.mark_exact_news_url_duplicates:
        mark_exact_news_url_duplicates()

    if args.mark_circuit_alias:
        mark_circuit_alias()

    if args.normalize_media_fields:
        if media_updates:
            write_backup("media_field_normalization", media_backups)
            batch = db.batch()
            pending = 0
            for reference, payload in media_updates:
                batch.set(reference, payload, merge=True)
                pending += 1
                if pending >= BATCH_LIMIT:
                    batch.commit(); batch = db.batch(); pending = 0
            if pending:
                batch.commit()
            print(f"Normalized media/text fields in {len(media_updates)} documents. No documents were deleted.")
        else:
            print("No media/text normalization needed.")

    if not applying:
        print("\nDry run complete. Choose the explicit action flags only after reviewing the plan.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
