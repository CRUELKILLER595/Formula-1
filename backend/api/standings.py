from flask import Blueprint, jsonify

from services.firestore_services import db
from services.historical_team_history import build_historical_team_data


driver_standings = Blueprint("driverstandings", __name__)
constructor_standings = Blueprint("constructorstandings", __name__)


def number(value, default=0):
    try:
        if value is None:
            return default
        result = float(value)
        if result != result:
            return default
        return result
    except (TypeError, ValueError):
        return default


def load_year_documents(collection_name, year):
    docs = (
        db.collection(collection_name)
        .where("year", "==", year)
        .stream()
    )

    records = []
    for doc in docs:
        record = doc.to_dict() or {}
        record["id"] = doc.id
        records.append(record)
    return records


def _normalise_key(value):
    return "".join(character for character in str(value or "").lower() if character.isalnum())


def load_historical_maps(year):
    """Load persisted histories, falling back to source race_results.

    The fallback means the leaderboard becomes season-correct immediately after
    this API patch is deployed; the backfill script only materializes the same
    derived data to make it reusable by other pages and future endpoints.
    """
    driver_records = load_year_documents("driver_team_history", year)
    constructor_records = load_year_documents("constructor_season_history", year)

    # If either derived collection has not been backfilled yet, reconstruct the
    # season from the existing race_results collection. Never read drivers.team
    # here: that field represents the driver's current profile affiliation.
    if not driver_records or not constructor_records:
        race_records = load_year_documents("race_results", year)
        derived_drivers, derived_constructors = build_historical_team_data(
            race_records,
            start_year=year,
            end_year=year,
        )
        if not driver_records:
            driver_records = list(derived_drivers.values())
        if not constructor_records:
            constructor_records = list(derived_constructors.values())

    driver_map = {}
    for record in driver_records:
        driver_id = str(record.get("driver_id") or "").strip().lower()
        if driver_id:
            driver_map[driver_id] = record

    constructor_map = {}
    for record in constructor_records:
        constructor_id = record.get("constructor_id")
        constructor_name = record.get("constructor_name") or record.get("name")
        for key in (constructor_id, constructor_name):
            normalized = _normalise_key(key)
            if normalized:
                constructor_map[normalized] = record

    return driver_map, constructor_map


@driver_standings.route("/api/standings/drivers/<int:year>")
def get_driver_standings(year):
    records = load_year_documents("driver_standings", year)
    driver_history, _ = load_historical_maps(year)

    for record in records:
        record["driver_id"] = (
            record.get("driver_id")
            or record.get("driverId")
            or record["id"].removeprefix(f"{year}_")
        )
        record["driver_id"] = str(record["driver_id"]).lower()
        record["name"] = (
            record.get("name")
            or record.get("Name")
            or record["driver_id"]
        )
        record["position"] = int(number(record.get("position"), 9999))
        record["points"] = number(record.get("points"))
        record["wins"] = int(number(record.get("wins")))

        history = driver_history.get(record["driver_id"])
        if history:
            # `team` intentionally overrides any legacy/stale value that may
            # already exist in driver_standings. The selected season is the
            # only authority for this relationship.
            record["team"] = history.get("team")
            record["team_display"] = history.get("team_display")
            record["team_names"] = history.get("team_names", [])
            record["team_sequence"] = history.get("team_sequence", [])
            record["constructor_ids"] = history.get("constructor_ids", [])
            record["constructor_names"] = history.get("constructor_names", [])
            record["constructor_id"] = history.get("constructor_id")
            record["constructor_name"] = history.get("constructor_name")
            record["team_history"] = history.get("team_history", [])
            record["races_recorded"] = history.get("races_recorded", 0)
        else:
            # Do not fall back to drivers.team: it can be a 2026 team while the
            # user is viewing an earlier season. Missing historical attribution
            # is explicitly represented as unavailable, not guessed.
            record["team"] = None
            record["team_display"] = None
            record["team_names"] = []
            record["team_sequence"] = []
            record["constructor_ids"] = []
            record["constructor_names"] = []
            record["constructor_id"] = None
            record["constructor_name"] = None
            record["team_history"] = []
            record["races_recorded"] = 0

    records.sort(
        key=lambda item: (
            item["position"] if item["position"] > 0 else 9999,
            -item["points"],
            item["name"] or "",
        )
    )

    for index, record in enumerate(records, start=1):
        if record["position"] <= 0:
            record["position"] = index

    return jsonify(records)


@constructor_standings.route("/api/standings/constructors/<int:year>")
def get_constructor_standings(year):
    records = load_year_documents("constructor_standings", year)
    _, constructor_history = load_historical_maps(year)

    for record in records:
        record["constructor_id"] = (
            record.get("constructor_id")
            or record.get("Constructor_id")
            or record.get("constructorId")
            or record["id"].removeprefix(f"{year}_")
        )
        record["name"] = (
            record.get("name")
            or record.get("Name")
            or record["constructor_id"]
        )
        record["points"] = number(record.get("points"))
        record["wins"] = int(number(record.get("wins")))
        record["position"] = int(number(record.get("position")))

        history = (
            constructor_history.get(_normalise_key(record["constructor_id"]))
            or constructor_history.get(_normalise_key(record["name"]))
        )
        if history:
            record["driver_ids"] = history.get("driver_ids", [])
            record["driver_names"] = history.get("driver_names", [])
            record["drivers"] = history.get("drivers", [])
            record["races_recorded"] = history.get("races_recorded", 0)
            record["first_round"] = history.get("first_round")
            record["last_round"] = history.get("last_round")
        else:
            record["driver_ids"] = []
            record["driver_names"] = []
            record["drivers"] = []
            record["races_recorded"] = 0
            record["first_round"] = None
            record["last_round"] = None

    if records and all(record["position"] > 0 for record in records):
        records.sort(key=lambda item: item["position"])
    else:
        records.sort(
            key=lambda item: (
                -item["points"],
                -item["wins"],
                item["name"] or "",
            )
        )

    for index, record in enumerate(records, start=1):
        if record["position"] <= 0:
            record["position"] = index

    return jsonify(records)
