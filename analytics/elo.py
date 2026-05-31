def expected_score(rating_a, rating_b):

    return 1 / (
        1 + 10 ** ((rating_b-rating_a)/400)
    )

def update_elo(
    rating_a,
    rating_b,
    result_a,
    k=32
):

    expected = expected_score(
        rating_a,
        rating_b
    )

    return rating_a + k * (
        result_a - expected
    )