"""Read-only historical career-stat proxy for TrackSide's legacy driver profiles."""

from __future__ import annotations

import threading
import time
from typing import Any

import requests
from flask import Blueprint, jsonify

legacy_driver_stats_bp = Blueprint("legacy_driver_stats", __name__)

JOLPICA_BASE = "https://api.jolpi.ca/ergast/f1"
PAGE_SIZE = 100
CACHE_TTL_SECONDS = 24 * 60 * 60
REQUEST_TIMEOUT = (5, 25)
USER_AGENT = "TrackSide/1.0.0 (+https://f1-v2-seven.vercel.app)"

# Restrict the proxy to the 24 historical drivers supplied for this feature.
ALLOWED_DRIVER_REFS = {
    "senna",
    "michael_schumacher",
    "prost",
    "lauda",
    "fangio",
    "clark",
    "stewart",
    "vettel",
    "raikkonen",
    "piquet",
    "mansell",
    "hakkinen",
    "gilles_villeneuve",
    "hunt",
    "emerson_fittipaldi",
    "rindt",
    "hill",
    "mario_andretti",
    "reutemann",
    "jules_bianchi",
    "moss",
    "damon_hill",
    "rosberg",
    "surtees",
}

_cache: dict[str, tuple[float, dict[str, Any]]] = {}
_cache_lock = threading.Lock()
_rate_lock = threading.Lock()
_next_request_at = 0.0


def _number(value: Any) -> float:
    try:
        parsed = float(value)
    except (TypeError, ValueError):
        return 0.0
    return parsed if parsed == parsed and abs(parsed) != float("inf") else 0.0


def _wait_for_rate_slot() -> None:
    """Keep this backend worker below Jolpica's documented burst rate."""
    global _next_request_at
    with _rate_lock:
        now = time.monotonic()
        delay = max(0.0, _next_request_at - now)
        _next_request_at = max(now, _next_request_at) + 0.28
    if delay:
        time.sleep(delay)


def _fetch_json(url: str) -> dict[str, Any]:
    headers = {
        "Accept": "application/json",
        "User-Agent": USER_AGENT,
    }

    for attempt in range(3):
        _wait_for_rate_slot()
        response = requests.get(url, headers=headers, timeout=REQUEST_TIMEOUT)
        if response.status_code == 429 and attempt < 2:
            retry_after = response.headers.get("Retry-After", "1")
            try:
                delay = min(max(float(retry_after), 1.0), 30.0)
            except (TypeError, ValueError):
                delay = 1.0
            time.sleep(delay)
            continue
        response.raise_for_status()
        payload = response.json()
        if not isinstance(payload, dict):
            raise ValueError("Unexpected response from the historical data provider.")
        return payload

    raise RuntimeError("The historical data provider is rate-limiting requests.")


def _fetch_all_rows(driver_ref: str, endpoint: str, row_field: str) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    offset = 0
    total = 0

    while offset == 0 or offset < total:
        url = (
            f"{JOLPICA_BASE}/drivers/{driver_ref}/{endpoint}.json"
            f"?limit={PAGE_SIZE}&offset={offset}"
        )
        payload = _fetch_json(url)
        metadata = payload.get("MRData") or {}
        race_table = metadata.get("RaceTable") or {}
        races = race_table.get("Races") or []
        total = int(metadata.get("total") or 0)
        page_limit = int(metadata.get("limit") or PAGE_SIZE)

        for race in races:
            for row in race.get(row_field) or []:
                enriched = dict(row)
                enriched["_season"] = race.get("season")
                enriched["_race_name"] = race.get("raceName")
                rows.append(enriched)

        if not races or page_limit <= 0:
            break
        offset += page_limit

    return rows


def _calculate_stats(driver_ref: str) -> dict[str, Any]:
    results = _fetch_all_rows(driver_ref, "results", "Results")
    qualifying = _fetch_all_rows(driver_ref, "qualifying", "QualifyingResults")

    driver = (results[0].get("Driver") if results else None) or (
        qualifying[0].get("Driver") if qualifying else None
    ) or {}

    career_teams: list[str] = []
    for row in results:
        team_name = (row.get("Constructor") or {}).get("name")
        if team_name and team_name not in career_teams:
            career_teams.append(team_name)

    seasons = sorted(
        {str(row.get("_season")) for row in results if row.get("_season")},
        key=int,
    )

    qualifying_poles = sum(1 for row in qualifying if str(row.get("position")) == "1")
    pole_positions = qualifying_poles if qualifying else sum(
        1 for row in results if str(row.get("grid")) == "1"
    )

    return {
        "grand_prix_entered": len(results),
        "career_points": round(sum(_number(row.get("points")) for row in results), 2),
        "wins": sum(1 for row in results if str(row.get("position")) == "1"),
        "podiums": sum(
            1 for row in results if str(row.get("position")) in {"1", "2", "3"}
        ),
        "pole_positions": pole_positions,
        "fastest_laps": sum(
            1 for row in results if str((row.get("FastestLap") or {}).get("rank")) == "1"
        ),
        "nationality": driver.get("nationality", ""),
        "date_of_birth": driver.get("dateOfBirth", ""),
        "number": driver.get("permanentNumber", ""),
        "career_teams": career_teams,
        "first_season": seasons[0] if seasons else "",
        "last_season": seasons[-1] if seasons else "",
    }


def _get_cached_stats(driver_ref: str) -> dict[str, Any]:
    now = time.time()
    with _cache_lock:
        cached = _cache.get(driver_ref)
        if cached and now - cached[0] < CACHE_TTL_SECONDS:
            return cached[1]

    stats = _calculate_stats(driver_ref)
    with _cache_lock:
        _cache[driver_ref] = (time.time(), stats)
    return stats


@legacy_driver_stats_bp.get("/api/legacy-drivers/<driver_ref>/career-stats")
def legacy_driver_career_stats(driver_ref: str):
    """Return career stats only for a configured legacy-driver reference."""
    if driver_ref not in ALLOWED_DRIVER_REFS:
        return jsonify({"error": "Unknown legacy driver."}), 404

    try:
        return jsonify(_get_cached_stats(driver_ref))
    except Exception as error:
        # Keep upstream diagnostics in server logs, not in the public API response.
        print(f"[legacy-driver-stats] {driver_ref}: {error}")
        return jsonify({
            "error": "Historical career data is temporarily unavailable."
        }), 502
