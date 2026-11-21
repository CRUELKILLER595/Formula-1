"""Compute driver Elo ratings from stored race classifications.

Methodology: start each driver at 1500; compare every pair of numerically
classified drivers in each race; apply a simultaneous pairwise Elo update
(K=24). DNF rows without a numeric classification position are excluded.
This is a project-defined rating, not an official FIA/F1 rating.
"""
from services.firestore_services import db
from analytics.elo import calculate_race_updates


def _flush(batch, pending):
    if pending:
        batch.commit()


def update_elo_from_results(start_year=2014, end_year=2026, k=24):
    docs = db.collection('race_results').where('year', '>=', int(start_year)).stream()
    races = []
    for doc in docs:
        race = doc.to_dict() or {}
        year = int(race.get('year') or 0)
        if year > int(end_year):
            continue
        race['id'] = doc.id
        races.append(race)

    races.sort(key=lambda item: (int(item.get('year') or 0), int(item.get('round') or 0)))
    if not races:
        raise RuntimeError('No race_results found. Run update_race_results.py first.')

    ratings = {}
    drivers = {}
    history = {}
    last_year = None
    active_in_year = set()
    processed_races = 0

    for race in races:
        year = int(race.get('year') or 0)
        if last_year is not None and year != last_year:
            for driver_id in active_in_year:
                history.setdefault(driver_id, {})[str(last_year)] = round(ratings[driver_id], 2)
            active_in_year = set()

        classified = []
        for result in race.get('results') or []:
            driver_id = str(result.get('driver_id') or '').strip()
            position = result.get('position')
            if not driver_id or not position:
                continue
            classified.append({'driver_id': driver_id, 'position': position})
            active_in_year.add(driver_id)
            drivers[driver_id] = {
                'driver_id': driver_id,
                'code': str(result.get('driver_code') or '').upper(),
                'name': result.get('driver_name') or driver_id,
                'nationality': result.get('nationality') or '',
            }
            ratings.setdefault(driver_id, 1500.0)

        if len(classified) >= 2:
            ratings = calculate_race_updates(ratings, classified, k=k)
            processed_races += 1
        last_year = year

    if last_year is not None:
        for driver_id in active_in_year:
            history.setdefault(driver_id, {})[str(last_year)] = round(ratings[driver_id], 2)

    # Match project profile documents by their code field or uppercase doc ID.
    profile_docs = list(db.collection('drivers').stream())
    profile_by_code = {}
    for doc in profile_docs:
        data = doc.to_dict() or {}
        code = str(data.get('code') or data.get('driver_code') or doc.id).upper()
        profile_by_code[code] = doc.reference

    elo_collection = db.collection('driver_elo')
    batch = db.batch()
    pending = 0
    written = 0

    for driver_id, rating in ratings.items():
        metadata = drivers.get(driver_id, {})
        per_year = history.get(driver_id, {})
        code = metadata.get('code') or ''
        elo_payload = {
            **metadata,
            'elo': round(rating, 2),
            'peak_elo': round(max(per_year.values()) if per_year else rating, 2),
            'elo_history': per_year,
            'method': 'pairwise-race-elo-v1',
            'k_factor': int(k),
            'source': 'Jolpica-F1 race classifications',
        }
        batch.set(elo_collection.document(driver_id), elo_payload, merge=True)
        pending += 1
        written += 1

        profile_ref = profile_by_code.get(code) if code else None
        if profile_ref:
            batch.set(profile_ref, {
                'elo': elo_payload['elo'],
                'peak_elo': elo_payload['peak_elo'],
                'elo_history': per_year,
                'elo_method': elo_payload['method'],
            }, merge=True)
            pending += 1

        if pending >= 450:
            batch.commit()
            batch = db.batch()
            pending = 0

    if pending:
        batch.commit()

    print(
        f'Elo calculation complete: {processed_races} races, '
        f'{written} driver ratings written. Drivers without matching profile '
        'codes still exist in driver_elo collection.'
    )
    return written


if __name__ == '__main__':
    update_elo_from_results()
