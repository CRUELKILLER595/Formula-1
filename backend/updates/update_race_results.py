"""Download completed race classifications and persist normalized snapshots."""
from datetime import date

from services.firestore_services import db
from services.jolpica_service import fetch_season_schedule, fetch_round_results


def _int_or_none(value):
    try:
        value = int(value)
        return value if value > 0 else None
    except (TypeError, ValueError):
        return None


def _float(value, default=0.0):
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def normalize_result(row):
    driver = row.get('Driver') or {}
    constructor = row.get('Constructor') or {}
    driver_id = driver.get('driverId')
    if not driver_id:
        return None
    full_name = ' '.join(
        value for value in [driver.get('givenName', ''), driver.get('familyName', '')]
        if value
    ).strip()
    return {
        'driver_id': str(driver_id),
        'driver_code': str(driver.get('code') or '').upper(),
        'driver_name': full_name or str(driver_id),
        'nationality': driver.get('nationality') or '',
        'constructor_id': str(constructor.get('constructorId') or ''),
        'constructor_name': constructor.get('name') or '',
        'grid': _int_or_none(row.get('grid')),
        'position': _int_or_none(row.get('position')),
        'position_text': str(row.get('positionText') or ''),
        'points': _float(row.get('points')),
        'laps': _int_or_none(row.get('laps')),
        'status': str(row.get('status') or ''),
    }


def update_race_results(start_year=2014, end_year=None, refresh=False):
    if end_year is None:
        end_year = date.today().year

    collection = db.collection('race_results')
    total_saved = 0

    for year in range(int(start_year), int(end_year) + 1):
        print(f'Fetching Jolpica schedule for {year}...')
        races = fetch_season_schedule(year, refresh=refresh)
        if not races:
            print(f'No races returned for {year}; skipping.')
            continue

        for scheduled_race in races:
            round_number = _int_or_none(scheduled_race.get('round'))
            if round_number is None:
                continue

            existing_ref = collection.document(f'{year}_{round_number:02d}')
            if existing_ref.get().exists and not refresh:
                continue

            race = fetch_round_results(year, round_number, refresh=refresh)
            if not race:
                print(f'{year} round {round_number}: no result payload yet; skipped.')
                continue

            raw_results = race.get('Results') or []
            normalized = [item for row in raw_results if (item := normalize_result(row))]
            if not normalized:
                print(f'{year} round {round_number}: no classified results; skipped.')
                continue

            circuit = race.get('Circuit') or {}
            location = circuit.get('Location') or {}
            payload = {
                'year': int(year),
                'round': int(round_number),
                'race_name': race.get('raceName') or scheduled_race.get('raceName') or '',
                'date': race.get('date') or scheduled_race.get('date') or '',
                'circuit_id': circuit.get('circuitId') or '',
                'circuit_name': circuit.get('circuitName') or '',
                'locality': location.get('locality') or '',
                'country': location.get('country') or '',
                'results': normalized,
                'source': 'Jolpica-F1 (Ergast-compatible API)',
            }
            existing_ref.set(payload, merge=True)
            total_saved += 1
            print(f'Saved {year} round {round_number}: {len(normalized)} results.')

    print(f'Race-result ingestion finished. Newly saved races: {total_saved}.')
    return total_saved


if __name__ == '__main__':
    update_race_results()
