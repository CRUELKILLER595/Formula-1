import pandas as pd

def compare_drivers(
    driver1,
    driver2
):

    comparison = {

        "Statistic": [
            "ELO",
            "Championships",
            "Wins",
            "Podiums"
        ],

        driver1["name"]: [

            driver1["elo"],

            driver1["championships"],

            driver1["wins"],

            driver1["podiums"]
        ],

        driver2["name"]: [

            driver2["elo"],

            driver2["championships"],

            driver2["wins"],

            driver2["podiums"]
        ]
    }

    return pd.DataFrame(comparison)