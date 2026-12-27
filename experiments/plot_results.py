import argparse
import csv
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt


ROOT = Path(__file__).resolve().parents[1]
SIZES = [10, 100, 1000, 10000]
LABELS = ["10 MB", "100 MB", "1 GB", "10 GB"]
QUERIES = ["Rare keyword", "No match"]


def load_results(directory):
    results = {}

    for size in SIZES:
        path = directory / f"benchmark_{size}MB.csv"

        with path.open(newline="", encoding="utf-8-sig") as file:
            rows = list(csv.DictReader(file))

        results[size] = {row["query_type"]: row for row in rows}

    return results


def values(results, query, field):
    return [float(results[size][query][field]) for size in SIZES]


def format_axis(ax, title, ylabel):
    ax.set(
        title=title,
        xlabel="Dataset size",
        ylabel=ylabel,
        yscale="log",
        xticks=range(len(SIZES)),
        xticklabels=LABELS,
    )
    ax.grid(axis="y", alpha=0.25)


def plot_search_times(results, output):
    fig, axes = plt.subplots(
        1, 2, figsize=(8.6, 3.8), layout="constrained"
    )

    for ax, query in zip(axes, QUERIES):
        ax.plot(
            range(4),
            values(results, query, "full_scan_s"),
            marker="o",
            color="#B45333",
            linewidth=2,
            label="Full scan",
        )

        ax.plot(
            range(4),
            values(results, query, "indexed_search_s"),
            marker="s",
            color="#28659B",
            linewidth=2,
            label="Indexed search",
        )

        format_axis(ax, query, "Search time (s, log scale)")
        ax.legend(loc="upper left", frameon=False)

    fig.savefig(
        output / "Search_Time_Comparison.png",
        dpi=250,
        bbox_inches="tight",
        facecolor="white",
    )

    plt.close(fig)


def plot_speedup_and_build(results, output):
    fig, axes = plt.subplots(
        1, 2, figsize=(8.6, 3.8), layout="constrained"
    )

    for query, color, marker in zip(
        QUERIES, ["#28659B", "#25805A"], ["o", "s"]
    ):
        axes[0].plot(
            range(4),
            values(results, query, "speedup"),
            marker=marker,
            color=color,
            linewidth=2,
            label=query,
        )

    format_axis(
        axes[0], "Search speedup", "Speedup (×, log scale)"
    )
    axes[0].legend(loc="upper left", frameon=False)

    axes[1].plot(
        range(4),
        values(results, "Rare keyword", "index_build_s"),
        marker="o",
        color="#785AA0",
        linewidth=2,
    )

    format_axis(
        axes[1], "Index construction time", "Build time (s, log scale)"
    )

    fig.savefig(
        output / "Search_Speedup_and_Index_Build.png",
        dpi=250,
        bbox_inches="tight",
        facecolor="white",
    )

    plt.close(fig)


def main():
    parser = argparse.ArgumentParser(
        description="Plot benchmark results."
    )

    parser.add_argument(
        "--results", type=Path, default=ROOT / "results"
    )
    parser.add_argument(
        "--output", type=Path, default=ROOT / "figures"
    )

    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)

    plt.rcParams.update({
        "font.size": 11,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.titlesize": 12,
        "legend.fontsize": 10,
    })

    results = load_results(args.results)

    plot_search_times(results, args.output)
    plot_speedup_and_build(results, args.output)

    print(f"Figures saved to: {args.output}")


if __name__ == "__main__":
    main()