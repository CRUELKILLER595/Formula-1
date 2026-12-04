from services.historical_team_history import build_historical_team_data


def race(year, round_number, *results):
    return {
        "year": year,
        "round": round_number,
        "results": list(results),
    }


def result(driver_id, driver_name, constructor_id, constructor_name):
    return {
        "driver_id": driver_id,
        "driver_name": driver_name,
        "constructor_id": constructor_id,
        "constructor_name": constructor_name,
    }


def test_hamilton_2021_is_mercedes_and_not_current_team():
    races = [
        race(2021, 1, result("hamilton", "Lewis Hamilton", "mercedes", "Mercedes")),
        race(2021, 2, result("hamilton", "Lewis Hamilton", "mercedes", "Mercedes")),
        race(2025, 1, result("hamilton", "Lewis Hamilton", "ferrari", "Ferrari")),
    ]

    driver_docs, _ = build_historical_team_data(races)

    assert driver_docs["2021_hamilton"]["team"] == "Mercedes"
    assert driver_docs["2021_hamilton"]["constructor_id"] == "mercedes"
    assert driver_docs["2025_hamilton"]["team"] == "Ferrari"
    assert driver_docs["2025_hamilton"]["constructor_id"] == "ferrari"


def test_midseason_transfer_is_saved_as_two_ordered_stints():
    races = [
        race(2021, 1, result("driver_x", "Driver X", "alphatauri", "AlphaTauri")),
        race(2021, 2, result("driver_x", "Driver X", "alphatauri", "AlphaTauri")),
        race(2021, 3, result("driver_x", "Driver X", "red_bull", "Red Bull")),
        race(2021, 4, result("driver_x", "Driver X", "red_bull", "Red Bull")),
    ]

    driver_docs, constructor_docs = build_historical_team_data(races)
    driver = driver_docs["2021_driver_x"]

    assert driver["team"] == "AlphaTauri → Red Bull"
    assert driver["team_names"] == ["AlphaTauri", "Red Bull"]
    assert driver["constructor_ids"] == ["alphatauri", "red_bull"]
    assert driver["team_history"] == [
        {
            "constructor_id": "alphatauri",
            "constructor_name": "AlphaTauri",
            "from_round": 1,
            "to_round": 2,
            "rounds": [1, 2],
            "race_count": 2,
        },
        {
            "constructor_id": "red_bull",
            "constructor_name": "Red Bull",
            "from_round": 3,
            "to_round": 4,
            "rounds": [3, 4],
            "race_count": 2,
        },
    ]

    assert constructor_docs["2021_alphatauri"]["driver_ids"] == ["driver_x"]
    assert constructor_docs["2021_red_bull"]["driver_ids"] == ["driver_x"]


def test_duplicate_race_result_does_not_double_count_round():
    one_round = race(
        2021,
        1,
        result("driver_x", "Driver X", "mercedes", "Mercedes"),
    )
    duplicate_round = race(
        2021,
        1,
        result("driver_x", "Driver X", "mercedes", "Mercedes"),
    )

    driver_docs, constructor_docs = build_historical_team_data([one_round, duplicate_round])

    assert driver_docs["2021_driver_x"]["races_recorded"] == 1
    assert constructor_docs["2021_mercedes"]["races_recorded"] == 1
    assert constructor_docs["2021_mercedes"]["drivers"][0]["race_count"] == 1


def test_year_filter_does_not_mix_seasons():
    races = [
        race(2021, 1, result("driver_x", "Driver X", "mercedes", "Mercedes")),
        race(2022, 1, result("driver_x", "Driver X", "alfa", "Alfa Romeo")),
    ]

    driver_docs, constructor_docs = build_historical_team_data(
        races,
        start_year=2022,
        end_year=2022,
    )

    assert list(driver_docs) == ["2022_driver_x"]
    assert driver_docs["2022_driver_x"]["team"] == "Alfa Romeo"
    assert list(constructor_docs) == ["2022_alfa"]


def test_malformed_rows_are_ignored_safely():
    driver_docs, constructor_docs = build_historical_team_data([
        {"year": 2021, "round": 1, "results": [None, {}, "bad"]},
        {"year": 2021, "round": 2, "results": "not-a-list"},
    ])

    assert driver_docs == {}
    assert constructor_docs == {}
