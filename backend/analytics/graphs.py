from pathlib import Path
import re

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt


BACKEND_DIR = Path(__file__).resolve().parents[1]

GRAPH_DIR = BACKEND_DIR / "static" / "graphs"


def generate_elo_graph(history, name, filename):

    GRAPH_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    safe_filename = re.sub(
        r"[^A-Za-z0-9_-]",
        "_",
        str(filename)
    )

    years = sorted(
        history.keys(),
        key=int
    )

    ratings = [
        history[year]
        for year in years
    ]

    fig, ax = plt.subplots(figsize=(8, 5))

    try:

        ax.plot(
            years,
            ratings,
            marker="o"
        )

        ax.set_title(
            f"ELO Rating History of {name}"
        )

        ax.set_xlabel("Year")
        ax.set_ylabel("ELO Rating")
        ax.grid(True, alpha=0.3)

        output_path = GRAPH_DIR / f"{safe_filename}.png"

        fig.savefig(
            output_path,
            bbox_inches="tight"
        )

        return output_path

    finally:

        plt.close(fig)