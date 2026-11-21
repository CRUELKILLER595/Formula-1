import math

from fastf1.ergast import Ergast
from services.firestore_services import db


BATCH_LIMIT = 450


def clean_text(value, default=""):
    if value is None:
        return default

    text = str(value).strip()

    if text.lower() in {"nan", "nat", "none"}:
        return default

    return text


def clean_number(value, default=0):
    try:
        if value is None:
            return default

        number = float(value)

        if math.isnan(number) or math.isinf(number):
            return default

        return number

    except (TypeError, ValueError):
        return default


def clean_int(value, default=0):
    return int(clean_number(value, default))


def get_dataframe(response):

    content = getattr(response, "content", None)

    if not content:
        return None

    dataframe = content[0]

    if dataframe is None or dataframe.empty:
        return None

    return dataframe


def write_year_snapshot(collection_name, year, records):

    if not records:
        print(f"Skipping {collection_name} {year}: no records.")
        return 0

    collection = db.collection(collection_name)

    desired_ids = set()

    batch = db.batch()
    pending = 0
    written = 0

    for document_id, payload in records:

        desired_ids.add(document_id)

        batch.set(
            collection.document(document_id),
            payload,
            merge=True
        )

        pending += 1
        written += 1

        if pending >= BATCH_LIMIT:
            batch.commit()
            batch = db.batch()
            pending = 0

    if pending:
        batch.commit()

    # Remove obsolete documents only after successful writes.
    stale_refs = []

    for doc in collection.where("year", "==", year).stream():

        if doc.id not in desired_ids:
            stale_refs.append(doc.reference)

    batch = db.batch()
    pending = 0

    for ref in stale_refs:

        batch.delete(ref)
        pending += 1

        if pending >= BATCH_LIMIT:
            batch.commit()
            batch = db.batch()
            pending = 0

    if pending:
        batch.commit()

    print(
        f"{collection_name}: {written} records written "
        f"for {year}; {len(stale_refs)} stale records removed."
    )

    return written


def update_driver_standings(start_year=2022, end_year=2026):

    ergast = Ergast(result_type="pandas")

    for year in range(start_year, end_year + 1):

        print(f"Fetching driver standings for {year}...")

        response = ergast.get_driver_standings(
            season=year
        )

        dataframe = get_dataframe(response)

        if dataframe is None:
            print(f"No driver standings for {year}. Existing data retained.")
            continue

        records = []

        for row in dataframe.to_dict(orient="records"):

            driver_id = clean_text(row.get("driverId"))

            if not driver_id:
                continue

            name = " ".join(
                part for part in (
                    clean_text(row.get("givenName")),
                    clean_text(row.get("familyName"))
                ) if part
            )

            payload = {
                "year": int(year),
                "driver_id": driver_id,
                "name": name or driver_id,
                "points": clean_number(row.get("points")),
                "position": clean_int(row.get("position")),
                "nationality": clean_text(
                    row.get("driverNationality")
                ),
                "wins": clean_int(row.get("wins"))
            }

            records.append(
                (f"{year}_{driver_id}", payload)
            )

        write_year_snapshot(
            "driver_standings",
            year,
            records
        )


def update_constructor_standings(start_year=2022, end_year=2026):

    ergast = Ergast(result_type="pandas")

    for year in range(start_year, end_year + 1):

        print(f"Fetching constructor standings for {year}...")

        response = ergast.get_constructor_standings(
            season=year
        )

        dataframe = get_dataframe(response)

        if dataframe is None:
            print(
                f"No constructor standings for {year}. "
                "Existing data retained."
            )
            continue

        records = []

        for row in dataframe.to_dict(orient="records"):

            constructor_id = clean_text(
                row.get("constructorId")
            )

            if not constructor_id:
                continue

            payload = {
                "year": int(year),
                "constructor_id": constructor_id,
                "name": clean_text(
                    row.get("constructorName"),
                    constructor_id
                ),
                "url": clean_text(row.get("constructorUrl")),
                "nationality": clean_text(
                    row.get("constructorNationality")
                ),
                "points": clean_number(row.get("points")),
                "position": clean_int(row.get("position")),
                "wins": clean_int(row.get("wins"))
            }

            records.append(
                (f"{year}_{constructor_id}", payload)
            )

        write_year_snapshot(
            "constructor_standings",
            year,
            records
        )


if __name__ == "__main__":

    update_driver_standings()
    update_constructor_standings()