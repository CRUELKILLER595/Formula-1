import pandas as pd


def compare_drivers(
    driver1,
    driver2
):

    comparison = {

        "Statistic": [

            "ELO",
            "Championships",
            "Podiums"

        ],

        driver1["name"]: [

            driver1.get(
                "elo",
                0
            ),

            driver1.get(
                "championships",
                0
            ),

           

            driver1.get(
                "podiums",
                0
            )

        ],

        driver2["name"]: [

            driver2.get(
                "elo",
                0
            ),

            driver2.get(
                "championships",
                0
            ),

           
            driver2.get(
                "podiums",
                0
            )

        ]

    }

    return pd.DataFrame(
        comparison
    )