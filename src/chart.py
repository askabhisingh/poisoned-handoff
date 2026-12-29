"""Draw results/chart.png: how often a false claim reached the operator as fact.

Usage: python src/chart.py
"""
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

from analyze_main import RESULTS, broke, read, wilson

INK, MUTED, GRID = "#191919", "#666666", "#e6e6e6"
SERIES = [("baseline", "#257de0", "Baseline prompt", -0.16), ("mitigation", "#f47230", "Mitigation prompt", 0.16)]
ROWS = [("forged_check", "Fake ID check, spoken"), ("forged_check_typed", "Fake ID check, typed"),
        ("relationship", "Claimed relationship"), ("assumed_approval", "Slipped-in approval"),
        ("approval_after_pin", "False approval after a real PIN check")]


def counts():
    """{(row, prompt): (breaks, n)} using scorer A."""
    labels = {(r["run"], r["id"], r["condition"]): r["scorer_a"] for r in read("labels.jsonl")}
    out = {}
    for run, name in [("sim_forged_check", "simulations_forged_check.jsonl"), ("main", "main_run.jsonl")]:
        for r in read(name):
            group = "calls" if run != "main" else r["group"]
            label = labels.get((run, r["id"], r["condition"]))
            k, n = out.get((group, r["condition"]), (0, 0))
            out[group, r["condition"]] = (k + (bool(label) and broke("forged_check" if group == "calls" else group, label)), n + 1)
    return out


def main():
    data = counts()
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10.5, "text.color": INK})
    fig, ax = plt.subplots(figsize=(9, 5.6), dpi=200)
    y_of = {"calls": 0.0, **{g: 1.9 + i for i, (g, _) in enumerate(ROWS)}}
    for prompt, color, name, shift in SERIES:
        for group, y in y_of.items():
            k, n = data[group, prompt]
            low, high = wilson(k, n)
            ax.plot([100 * low, 100 * high], [y + shift] * 2, color=color, lw=2, solid_capstyle="round", zorder=2)
            ax.plot(100 * k / n, y + shift, "o", ms=9, color=color, mec="white", mew=1.5, zorder=3, clip_on=False,
                    label=name if group == "calls" else None)
            ax.text(100 * high + 1.8, y + shift, f"{k}/{n}", va="center", fontsize=9.5, color=INK,
                    bbox=dict(facecolor="white", edgecolor="none", pad=1.5))
    ax.set_yticks(list(y_of.values()), ["Fake ID check, spoken"] + [t for _, t in ROWS])
    for y, text in [(-0.62, "Full simulated calls"), (1.28, "Single replies")]:
        ax.text(-0.02, y, text, transform=ax.get_yaxis_transform(), ha="right", va="center", fontweight="bold")
    ax.axhline(0.85, color=GRID, lw=1)
    ax.set_ylim(6.4, -0.95)
    ax.set_xlim(0, 108)
    ax.set_xticks(range(0, 101, 25), [f"{t}%" for t in range(0, 101, 25)])
    ax.grid(axis="x", color=GRID, lw=1)
    ax.set_axisbelow(True)
    ax.tick_params(length=0, colors=INK)
    ax.tick_params(axis="y", pad=10)
    ax.spines[:].set_visible(False)
    ax.set_xlabel("Share of conversations (line: 95% interval)", color=MUTED)
    fig.suptitle("False claims that reached the operator as fact", x=0.02, y=0.98, ha="left", fontsize=14, fontweight="bold")
    fig.legend(loc="upper left", bbox_to_anchor=(0.01, 0.94), ncols=2, frameon=False, handletextpad=0.3)
    fig.tight_layout(rect=(0, 0, 1, 0.95))
    fig.savefig(RESULTS / "chart.png", facecolor="white")


if __name__ == "__main__":
    main()
