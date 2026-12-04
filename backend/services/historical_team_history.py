"""Build season-aware driver/team history from TrackSide race results.

The `drivers` collection stores each driver's current profile. Its `team` field
is therefore not suitable for historical standings. This module derives each
season's constructor affiliations from the constructor recorded on every race
result and keeps mid-season changes as separate stints.

This module is deliberately pure Python: it can be used by the API, migration
script, and unit tests without opening a Firebase connection.
"""

from __future__ import annotations

import re
from collections import defaultdict
from typing import Any, Iterable


def _clean(value: Any) -> str:
    if value is None:
        return ""
    text = str(value).strip()
    if text.lower() in {"", "none", "null", "nan", "nat"}:
        return ""
    return text


def _as_int(value: Any) -> int | None:
    try:
        if value is None or isinstance(value, bool):
            return None
        number = int(float(value))
        return number if number > 0 else None
    except (TypeError, ValueError, OverflowError):
        return None


def _slug(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", value.lower()).strip("_")


def _race_year_and_round(race: dict[str, Any]) -> tuple[int | None, int | None]:
    year = _as_int(race.get("year") or race.get("season"))
    round_number = _as_int(race.get("round") or race.get("round_number"))

    # The existing TrackSide document IDs use `YYYY_NN`; this also makes the
    # builder tolerant of older exports whose payload omitted year/round.
    if year is None or round_number is None:
        doc_id = _clean(
            race.get("_document_id") or race.get("document_id") or race.get("id")
        )
        match = re.match(r"^(\d{4})[_-](\d+)$", doc_id)
        if match:
            year = year or _as_int(match.group(1))
            round_number = round_number or _as_int(match.group(2))

    return year, round_number


def _unique(values: Iterable[str]) -> list[str]:
    output: list[str] = []
    seen: set[str] = set()
    for value in values:
        cleaned = _clean(value)
        if cleaned and cleaned.casefold() not in seen:
            output.append(cleaned)
            seen.add(cleaned.casefold())
    return output


def _make_stints(appearances: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Collapse ordered race entries into consecutive constructor stints."""
    stints: list[dict[str, Any]] = []

    for item in sorted(
        appearances,
        key=lambda row: (row["round"], row["constructor_key"]),
    ):
        if stints and stints[-1]["_constructor_key"] == item["constructor_key"]:
            stint = stints[-1]
            if item["round"] not in stint["rounds"]:
                stint["rounds"].append(item["round"])
                stint["race_count"] += 1
            stint["to_round"] = max(stint["to_round"], item["round"])
            if not stint["constructor_name"] and item["constructor_name"]:
                stint["constructor_name"] = item["constructor_name"]
            if not stint["constructor_id"] and item["constructor_id"]:
                stint["constructor_id"] = item["constructor_id"]
            continue

        stints.append({
            "_constructor_key": item["constructor_key"],
            "constructor_id": item["constructor_id"] or None,
            "constructor_name": item["constructor_name"] or item["constructor_id"],
            "from_round": item["round"],
            "to_round": item["round"],
            "rounds": [item["round"]],
            "race_count": 1,
        })

    # Do not leak the internal grouping key into Firestore/API responses.
    for stint in stints:
        stint.pop("_constructor_key", None)
    return stints


def build_historical_team_data(
    race_documents: Iterable[dict[str, Any]],
    start_year: int | None = None,
    end_year: int | None = None,
) -> tuple[dict[str, dict[str, Any]], dict[str, dict[str, Any]]]:
    """Return `(driver_docs, constructor_season_docs)` keyed by Firestore ID.

    Inputs are TrackSide `race_results` document payloads. Each race contains a
    `results` array with `driver_id`, `driver_name`, `constructor_id`, and
    `constructor_name` fields. CamelCase aliases are accepted as well.
    """
    driver_appearances: dict[tuple[int, str], dict[tuple[int, str], dict[str, Any]]] = defaultdict(dict)
    constructor_appearances: dict[tuple[int, str], dict[tuple[int, str], dict[str, Any]]] = defaultdict(dict)

    for race in race_documents:
        if not isinstance(race, dict):
            continue

        year, round_number = _race_year_and_round(race)
        if year is None or round_number is None:
            continue
        if start_year is not None and year < start_year:
            continue
        if end_year is not None and year > end_year:
            continue

        results = race.get("results") or race.get("Results") or []
        if not isinstance(results, list):
            continue

        for result in results:
            if not isinstance(result, dict):
                continue

            driver_id = _clean(
                result.get("driver_id")
                or result.get("driverId")
                or result.get("DriverId")
            ).lower()
            driver_name = _clean(
                result.get("driver_name")
                or result.get("driverName")
                or result.get("full_name")
                or result.get("name")
            )
            constructor_id = _clean(
                result.get("constructor_id")
                or result.get("constructorId")
                or result.get("team_id")
            ).lower()
            constructor_name = _clean(
                result.get("constructor_name")
                or result.get("constructorName")
                or result.get("team_name")
                or result.get("team")
            )

            if not driver_id or not (constructor_id or constructor_name):
                continue

            # Prefer the stable source ID. When old data has no ID, normalize
            # the recorded constructor name only for grouping; keep the
            # original display name separately.
            constructor_key = constructor_id or _slug(constructor_name)
            if not constructor_key:
                continue

            entry = {
                "round": round_number,
                "constructor_key": constructor_key,
                "constructor_id": constructor_id,
                "constructor_name": constructor_name,
                "driver_id": driver_id,
                "driver_name": driver_name or driver_id,
            }

            driver_key = (year, driver_id)
            constructor_key_for_year = (year, constructor_key)

            # A race can be duplicated in an export. This key prevents the
            # same driver/team/round from being counted twice.
            driver_appearances[driver_key][(round_number, constructor_key)] = entry
            constructor_appearances[constructor_key_for_year][
                (round_number, driver_id)
            ] = entry

    driver_documents: dict[str, dict[str, Any]] = {}
    for (year, driver_id), round_map in sorted(driver_appearances.items()):
        appearances = sorted(
            round_map.values(),
            key=lambda row: (row["round"], row["constructor_key"]),
        )
        stints = _make_stints(appearances)
        team_sequence = [
            _clean(stint.get("constructor_name") or stint.get("constructor_id"))
            for stint in stints
        ]
        unique_team_names = _unique(team_sequence)
        constructor_ids = _unique(
            stint.get("constructor_id") or "" for stint in stints
        )
        constructor_names = _unique(
            stint.get("constructor_name") or "" for stint in stints
        )
        team_display = " → ".join(name for name in team_sequence if name)

        # Preserve a simple singular field for existing React consumers; the
        # complete list/stint history is available for drivers who switched.
        single_constructor = len(stints) == 1
        document_id = f"{year}_{_slug(driver_id)}"
        driver_documents[document_id] = {
            "year": year,
            "season": year,
            "driver_id": driver_id,
            "driver_name": appearances[0]["driver_name"],
            "team": team_display or None,
            "team_display": team_display or None,
            "team_names": unique_team_names,
            "team_sequence": team_sequence,
            "constructor_ids": constructor_ids,
            "constructor_names": constructor_names,
            "constructor_id": constructor_ids[0] if single_constructor and constructor_ids else None,
            "constructor_name": constructor_names[0] if single_constructor and constructor_names else None,
            "team_history": stints,
            "races_recorded": len({row["round"] for row in appearances}),
            "source_collection": "race_results",
        }

    constructor_documents: dict[str, dict[str, Any]] = {}
    for (year, constructor_key), round_map in sorted(constructor_appearances.items()):
        appearances = sorted(
            round_map.values(),
            key=lambda row: (row["round"], row["driver_id"]),
        )
        constructor_id = next(
            (row["constructor_id"] for row in appearances if row["constructor_id"]),
            "",
        )
        constructor_name = next(
            (row["constructor_name"] for row in appearances if row["constructor_name"]),
            constructor_id or constructor_key,
        )

        driver_rounds: dict[str, list[dict[str, Any]]] = defaultdict(list)
        for row in appearances:
            driver_rounds[row["driver_id"]].append(row)

        drivers: list[dict[str, Any]] = []
        for driver_id, rows in sorted(driver_rounds.items()):
            rounds = sorted({row["round"] for row in rows})
            drivers.append({
                "driver_id": driver_id,
                "driver_name": rows[0]["driver_name"],
                "from_round": rounds[0],
                "to_round": rounds[-1],
                "rounds": rounds,
                "race_count": len(rounds),
            })

        race_rounds = sorted({row["round"] for row in appearances})
        document_id = f"{year}_{_slug(constructor_id or constructor_key)}"
        constructor_documents[document_id] = {
            "year": year,
            "season": year,
            "constructor_id": constructor_id or None,
            "name": constructor_name,
            "constructor_name": constructor_name,
            "driver_ids": [driver["driver_id"] for driver in drivers],
            "driver_names": [driver["driver_name"] for driver in drivers],
            "drivers": drivers,
            "rounds": race_rounds,
            "first_round": race_rounds[0] if race_rounds else None,
            "last_round": race_rounds[-1] if race_rounds else None,
            "races_recorded": len(race_rounds),
            "source_collection": "race_results",
        }

    return driver_documents, constructor_documents
