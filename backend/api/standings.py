from flask import Blueprint, jsonify
from services.firestore_services import db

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


@driver_standings.route("/api/standings/drivers/<int:year>")
def get_driver_standings(year):

    records = load_year_documents(
        "driver_standings",
        year
    )

    for record in records:

        record["driver_id"] = (
            record.get("driver_id")
            or record.get("driverId")
            or record["id"].removeprefix(f"{year}_")
        )

        record["name"] = (
            record.get("name")
            or record.get("Name")
            or record["driver_id"]
        )

        record["position"] = int(
            number(record.get("position"), 9999)
        )

        record["points"] = number(
            record.get("points")
        )

        record["wins"] = int(
            number(record.get("wins"))
        )

    records.sort(
        key=lambda item: (
            item["position"] if item["position"] > 0 else 9999,
            -item["points"],
            item["name"] or ""
        )
    )

    for index, record in enumerate(records, start=1):
        if record["position"] <= 0:
            record["position"] = index

    return jsonify(records)


@constructor_standings.route(
    "/api/standings/constructors/<int:year>"
)
def get_constructor_standings(year):

    records = load_year_documents(
        "constructor_standings",
        year
    )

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

        record["points"] = number(
            record.get("points")
        )

        record["wins"] = int(
            number(record.get("wins"))
        )

        record["position"] = int(
            number(record.get("position"))
        )

    if records and all(r["position"] > 0 for r in records):
        records.sort(key=lambda item: item["position"])
    else:
        records.sort(
            key=lambda item: (
                -item["points"],
                -item["wins"],
                item["name"] or ""
            )
        )

    for index, record in enumerate(records, start=1):
        if record["position"] <= 0:
            record["position"] = index

    return jsonify(records)