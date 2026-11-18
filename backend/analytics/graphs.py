import matplotlib.pyplot as plt
def generate_elo_graph(
    history,
    name,
    filename
):

    years = sorted(
        history.keys(),
        key=int
    )

    ratings = [
        history[year]
        for year in years
    ]

    plt.figure(figsize=(8,5))

    plt.plot(
        years,
        ratings,
        marker="o"
    )

    plt.title(
        f"Elo Rating History of {name}"
    )

    plt.xlabel("Year")

    plt.ylabel("ELO Rating")

    plt.grid(True)

    plt.savefig(
        f"static/graphs/{filename}.png"
    )

    plt.close()