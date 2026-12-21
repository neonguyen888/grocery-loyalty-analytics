"""The two README charts, drawn from data/powerbi so they always match the dashboard."""
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

DATA, OUT = Path("data/powerbi"), Path("reports/figures")
GREEN, ORANGE, SLATE, INK = "#2E7D5B", "#C2561A", "#9DAAA2", "#17241D"
LISTS = {"Expected profit": GREEN, "Predicted uplift": "#3B76A8", "Longest since last visit": "#B07A10",
         "Random": SLATE, "Biggest spenders": ORANGE}


def new_figure(title, subtitle):
    """One-panel figure with the finding as its title."""
    fig, ax = plt.subplots(figsize=(9, 4.4), dpi=150)
    fig.subplots_adjust(left=0.17, right=0.95, top=0.82, bottom=0.13)
    fig.text(0.02, 0.94, title, fontsize=13, weight="bold", color=INK)
    fig.text(0.02, 0.885, subtitle, fontsize=9.5, color="#4B5C52")
    ax.spines[["top", "right", "left"]].set_visible(False)
    ax.tick_params(length=0, labelsize=9.5)
    return fig, ax


def save(fig, name):
    # no Software tag, so a rebuild with the same data writes the same file
    OUT.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUT / name, metadata={"Software": None})
    plt.close(fig)


def lift_by_segment():
    """Bar per RFM segment with its 95% interval; Champions in orange."""
    d = pd.read_csv(DATA / "segments.csv").sort_values("lift")
    fig, ax = new_figure("The best customers are the ones the SMS moves least",
                         "Points added to the purchase rate by the SMS, with 95% confidence intervals")
    ax.barh(d.segment, d.lift, color=[ORANGE if s == "Champions" else GREEN for s in d.segment], height=0.62,
            xerr=[d.lift - d.low, d.high - d.lift], error_kw={"ecolor": INK, "lw": 1.2, "capsize": 3})
    for i, r in enumerate(d.itertuples()):
        ax.text(r.high + 0.12, i, f"{r.lift:+.1f}", va="center", fontsize=9.5, color=INK)
    ax.set_xlabel("percentage points", fontsize=9.5)
    save(fig, "lift_by_segment.png")


def profit_by_budget():
    """Profit of each send list by share texted, with no offer and with a 5% offer."""
    d = pd.read_csv(DATA / "profit_grid.csv")
    fig, axes = plt.subplots(1, 2, figsize=(9, 4.6), dpi=150)
    fig.subplots_adjust(left=0.09, right=0.98, top=0.76, bottom=0.21, wspace=0.22)
    fig.text(0.02, 0.94, "Pick the list by expected profit, and keep the offer close to zero", fontsize=13, weight="bold", color=INK)
    fig.text(0.02, 0.89, "Profit (thousands) by share of members texted. Assumes a 25% margin and 2 per text", fontsize=9.5, color="#4B5C52")
    for ax, (bps, title) in zip(axes, {0: "No offer", 500: "Offer worth 5% of the basket"}.items()):
        for name, colour in LISTS.items():
            s = d[(d.offer_bps == bps) & (d.send_list == name)]
            ax.plot(s.budget_pct, s.profit / 1000, color=colour, label=name, lw=2.8 if name == "Expected profit" else 1.8,
                    ls="--" if name == "Random" else "-")
        ax.axhline(0, color=INK, lw=0.8)
        ax.set_title(title, fontsize=10.5, loc="left", color=INK)
        ax.spines[["top", "right"]].set_visible(False)
        ax.tick_params(labelsize=9)
        ax.yaxis.set_major_formatter("{x:,.0f}k")
        ax.xaxis.set_major_formatter("{x:.0f}%")
    fig.legend(*axes[0].get_legend_handles_labels(), loc="lower center", ncol=5, fontsize=8.5, frameon=False)
    save(fig, "profit_by_budget.png")


if __name__ == "__main__":
    lift_by_segment()
    profit_by_budget()
    print(f"wrote 2 charts to {OUT}")
