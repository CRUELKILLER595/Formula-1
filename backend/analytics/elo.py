"""Transparent pairwise Elo calculations for Formula 1 race classifications."""

def expected_score(rating_a, rating_b):
    return 1.0 / (1.0 + 10 ** ((rating_b - rating_a) / 400.0))


def update_elo(rating_a, rating_b, result_a, k=32):
    expected = expected_score(rating_a, rating_b)
    return rating_a + k * (result_a - expected)


def calculate_race_updates(ratings, classified_results, k=24):
    """Return new ratings after pairwise comparison within one race.

    classified_results is a list of {driver_id, position}. Only numeric
    finishing positions should be passed. Updates are simultaneous: every
    pair compares pre-race ratings, preventing order-dependent iteration.
    """
    clean = []
    seen = set()
    for item in classified_results:
        driver_id = str(item.get('driver_id') or '').strip()
        position = item.get('position')
        if not driver_id or driver_id in seen:
            continue
        try:
            position = int(position)
        except (TypeError, ValueError):
            continue
        if position <= 0:
            continue
        seen.add(driver_id)
        clean.append({'driver_id': driver_id, 'position': position})

    if len(clean) < 2:
        return dict(ratings)

    before = {row['driver_id']: float(ratings.get(row['driver_id'], 1500.0)) for row in clean}
    deltas = {row['driver_id']: 0.0 for row in clean}
    divisor = len(clean) - 1

    for i in range(len(clean)):
        a = clean[i]
        for j in range(i + 1, len(clean)):
            b = clean[j]
            ra = before[a['driver_id']]
            rb = before[b['driver_id']]
            expected_a = expected_score(ra, rb)
            if a['position'] < b['position']:
                actual_a = 1.0
            elif a['position'] > b['position']:
                actual_a = 0.0
            else:
                actual_a = 0.5
            delta = (k / divisor) * (actual_a - expected_a)
            deltas[a['driver_id']] += delta
            deltas[b['driver_id']] -= delta

    updated = dict(ratings)
    for driver_id, delta in deltas.items():
        updated[driver_id] = before[driver_id] + delta
    return updated
