from analytics.elo import expected_score, calculate_race_updates


def test_expected_score_equal_ratings():
    assert expected_score(1500, 1500) == 0.5


def test_expected_scores_sum_to_one():
    assert abs(expected_score(1700, 1500) + expected_score(1500, 1700) - 1) < 1e-9


def test_race_winner_gains_and_last_place_loses():
    ratings = {'a': 1500, 'b': 1500, 'c': 1500}
    updated = calculate_race_updates(ratings, [
        {'driver_id': 'a', 'position': 1},
        {'driver_id': 'b', 'position': 2},
        {'driver_id': 'c', 'position': 3},
    ])
    assert updated['a'] > ratings['a']
    assert updated['c'] < ratings['c']
    assert updated['b'] == ratings['b']


def test_race_updates_do_not_mutate_input():
    ratings = {'a': 1500, 'b': 1500}
    calculate_race_updates(ratings, [
        {'driver_id': 'a', 'position': 1},
        {'driver_id': 'b', 'position': 2},
    ])
    assert ratings == {'a': 1500, 'b': 1500}


def test_invalid_positions_are_ignored():
    ratings = {'a': 1500, 'b': 1500}
    updated = calculate_race_updates(ratings, [
        {'driver_id': 'a', 'position': 1},
        {'driver_id': 'b', 'position': 'R'},
    ])
    assert updated == ratings
