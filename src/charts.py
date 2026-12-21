"""Every chart in reports/report.md, drawn from data/powerbi so they match the dashboard.
Each title states what the chart shows."""
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.colors import LinearSegmentedColormap

DATA, OUT = Path("data/powerbi"), Path("reports/figures")
INK, INK2, GRID, GREY = "#17241D", "#4B5C52", "#E3E8E5", "#9DAAA2"
GREEN, BLUE, ORANGE, PLUM = "#1A8A5A", "#3C5CC8", "#E0601F", "#A8327F"  # passes the colour-blind check as a set
# one colour per send list, the same in the dashboard (tests/test_powerbi.py checks)
LISTS = {"Expected profit": GREEN, "Predicted uplift": BLUE, "Longest since last visit": PLUM,
         "Random": GREY, "Biggest spenders": ORANGE}
RAMP = LinearSegmentedColormap.from_list("green", ["#F1F7F3", "#9FD0B5", "#1A8A5A", "#0B4A30"])  # one hue, light to dark
SEGMENTS = ["Champions", "Loyal", "New or occasional", "Needs attention", "At risk", "Hibernating"]


def read(name):
    return pd.read_csv(DATA / f"{name}.csv")


def figure(title, subtitle, ncols=1, height=4.4):
    """Figure with the finding as its title and the units as a grey subtitle."""
    fig, axes = plt.subplots(1, ncols, figsize=(9, height), dpi=150, squeeze=False)
    fig.subplots_adjust(left=0.17 if ncols == 1 else 0.09, right=0.95, top=0.8, bottom=0.14, wspace=0.25)
    fig.text(0.02, 0.94, title, fontsize=13, weight="bold", color=INK)
    fig.text(0.02, 0.885, subtitle, fontsize=9.5, color=INK2)
    for ax in axes[0]:
        ax.spines[["top", "right"]].set_visible(False)
        ax.spines[["left", "bottom"]].set_color(GREY)
        ax.tick_params(length=0, labelsize=9.5, colors=INK2)
        ax.grid(axis="y", color=GRID, lw=0.8)
        ax.set_axisbelow(True)
    return fig, axes[0] if ncols > 1 else axes[0][0]


def save(fig, name):
    OUT.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUT / name, metadata={"Software": None})  # no Software tag, so a rebuild writes the same file
    plt.close(fig)


def hbars(ax, labels, values, colours, fmt):
    """Horizontal bars, first label on top, value printed at the end of each bar."""
    ax.barh(labels, values, color=colours, height=0.62)
    ax.invert_yaxis()
    ax.grid(False)
    for i, v in enumerate(values):
        ax.text(v, i, " " + fmt(v), va="center", fontsize=9.5, color=INK)


def forest(ax, labels, mid, low, high, colours):
    """Point and 95% interval per row, with a zero line."""
    for i, (m, lo, hi, c) in enumerate(zip(mid, low, high, colours)):
        ax.plot([lo, hi], [i, i], color=c, lw=2.2, solid_capstyle="round")
        ax.plot(m, i, "o", color=c, ms=8, mec="white", mew=1.5)
        ax.text(hi, i, f"  {m:+.1f}", va="center", fontsize=9.5, color=INK)
    ax.axvline(0, color=INK, lw=0.8)
    ax.set_yticks(range(len(labels)), labels)
    ax.set_ylim(len(labels) - 0.4, -0.6)  # first row on top, with a little room
    ax.grid(axis="y", visible=False)
    ax.grid(axis="x", color=GRID, lw=0.8)


def heatmap(ax, grid, fmt, xlabels, ylabels, muted=None):
    """Grid of cells shaded by value, each labelled. muted: cells marked with * (e.g. interval includes zero)."""
    im = ax.imshow(grid, cmap=RAMP, aspect="auto")
    lo, hi = np.nanmin(grid), np.nanmax(grid)
    for (i, j), v in np.ndenumerate(grid):
        dark = (v - lo) / (hi - lo) > 0.55  # white text on the darker half of the ramp
        star = "*" if muted is not None and muted[i, j] else ""
        ax.text(j, i, fmt(v) + star, ha="center", va="center", fontsize=8.5, color="white" if dark else INK)
    ax.set_xticks(range(len(xlabels)), xlabels)
    ax.set_yticks(range(len(ylabels)), ylabels)
    ax.grid(False)
    ax.spines[:].set_visible(False)
    return im


# ---- Q1: who brings the money
def spend_concentration():
    s = read("segments").sort_values("sort")
    members, spend = s.members / s.members.sum() * 100, s.spend / s.spend.sum() * 100
    fig, ax = figure("Champions are 29% of members and bring 49% of spend",
                     "Share of members and share of spend by RFM segment, %")
    y = range(len(s))
    ax.barh([i - 0.19 for i in y], members, 0.36, color=GREY, label="Members")
    ax.barh([i + 0.19 for i in y], spend, 0.36, color=GREEN, label="Spend")
    for i, (m, v) in enumerate(zip(members, spend)):
        ax.text(m, i - 0.19, f" {m:.0f}%", va="center", fontsize=8.5, color=INK2)
        ax.text(v, i + 0.19, f" {v:.0f}%", va="center", fontsize=8.5, color=INK)
    ax.set_yticks(list(y), s.segment)
    ax.invert_yaxis()
    ax.grid(False)
    ax.legend(frameon=False, fontsize=9, loc="lower right")
    save(fig, "q1_spend_concentration.png")


def lorenz():
    d = read("lorenz")
    at = d.set_index("members_pct").spend_share * 100
    fig, ax = figure(f"The top 20% of members bring {at[20]:.0f}% of spend, the top half {at[50]:.0f}%",
                     "Cumulative share of spend, members ordered from the biggest spender down, %")
    ax.plot(d.members_pct, d.spend_share * 100, color=GREEN, lw=2.6)
    ax.plot([0, 100], [0, 100], color=GREY, lw=1, ls="--")
    ax.text(62, 55, "if everyone spent the same", color=INK2, fontsize=9, rotation=33)
    for p in (20, 50):
        ax.plot(p, at[p], "o", color=GREEN, ms=7, mec="white", mew=1.5)
        ax.annotate(f"top {p}%: {at[p]:.0f}% of spend", (p, at[p]), xytext=(8, -16), textcoords="offset points", fontsize=9, color=INK)
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 102)
    fig.subplots_adjust(left=0.08)
    save(fig, "q1_lorenz.png")


def visits_hist():
    v = read("visits")
    median = v.visits[v.members.cumsum() >= v.members.sum() / 2].iloc[0]
    fig, ax = figure(f"Half of members visited {median} times or fewer in 118 days",
                     "Members by number of receipts in the period; the last bar holds 100 or more")
    ax.bar(v.visits, v.members / 1000, width=0.85, color=GREEN)
    ax.axvline(median, color=ORANGE, lw=1.2, ls="--")
    ax.text(median, v.members.max() / 1000, f"  median {median}", color=INK, fontsize=9, va="top")
    ax.set_xlabel("receipts per member", fontsize=9.5, color=INK2)
    ax.set_ylabel("members, thousands", fontsize=9.5, color=INK2)
    fig.subplots_adjust(left=0.09)
    save(fig, "q1_visits.png")


def rf_spend():
    rf = read("rf")
    spend = rf.pivot(index="r_score", columns="f_score", values="avg_spend").sort_index(ascending=False)
    members = rf.pivot(index="r_score", columns="f_score", values="members").sort_index(ascending=False)
    fig, axes = figure("Spend follows frequency; recency adds little", "Recency score (rows, 5 = most recent) by frequency score "
                       "(columns, 5 = most visits)", ncols=2, height=4.6)
    fig.subplots_adjust(left=0.07, right=0.98, top=0.74, bottom=0.12, wspace=0.18)
    for ax, grid, title, fmt in ((axes[0], members / 1000, "Members, thousands", lambda v: f"{v:.0f}k"),
                                 (axes[1], spend / 1000, "Average spend per member, thousands", lambda v: f"{v:.1f}k")):
        heatmap(ax, grid.to_numpy(), fmt, grid.columns, grid.index)
        ax.set_title(title, fontsize=10.5, loc="left", color=INK)
        ax.set_xlabel("frequency score", fontsize=9, color=INK2)
    axes[0].set_ylabel("recency score", fontsize=9, color=INK2)
    save(fig, "q1_rf_spend.png")


# ---- Q2: who is drifting away
def weekly_shoppers():
    w = read("weekly")
    w["week_start"] = pd.to_datetime(w.week_start)
    fig, ax = figure("More members shopped each week toward the end of the data",
                     "Members with at least one receipt in each full week, thousands")
    ax.plot(w.week_start, w.shoppers / 1000, color=GREEN, lw=2.2, marker="o", ms=4)
    # the lowest week around New Year; Russian public holidays run to 8 January
    r = w.loc[w[w.week_start.between("2018-12-20", "2019-01-15")].shoppers.idxmin()]
    ax.annotate("New Year holidays", (r.week_start, r.shoppers / 1000), xytext=(0, -30), textcoords="offset points",
                ha="center", fontsize=9, color=INK2, arrowprops={"arrowstyle": "-", "color": GREY})
    ax.set_ylim(0, w.shoppers.max() / 1000 * 1.15)
    ax.xaxis.set_major_formatter(matplotlib.dates.DateFormatter("%d %b"))
    save(fig, "q2_weekly_shoppers.png")


def retention():
    r = read("retention")
    grid = r[r.period > 0].pivot(index="cohort", columns="period", values="retention") * 100
    fig, ax = figure("Retention dips to about 90%, then climbs back near 99% in every cohort",
                     "Share of each card-issue cohort, active in days 1 to 28, that shopped again in each 28-day period, %")
    heatmap(ax, grid.to_numpy(), lambda v: f"{v:.1f}%", ["Days 29-56", "57-84", "85-112"], grid.index)
    ax.set_ylabel("Card issued", color=INK2, fontsize=9.5)
    save(fig, "q2_retention.png")


def lapsing():
    s = read("segments").sort_values("lapsing", ascending=False)
    fig, ax = figure("Lapsing members sit only in At risk and Hibernating",
                     "Share of each segment with no visit for longer than 95% of gaps between visits (17 days), %")
    hbars(ax, s.segment, s.lapsing * 100, [ORANGE if v > 0 else GREY for v in s.lapsing], lambda v: f"{v:.1f}%")
    save(fig, "q2_lapsing.png")


# ---- Q3: did the SMS work
def balance():
    b = read("balance")
    fig, ax = figure("The two groups looked the same before the SMS",
                     "Standardised mean difference, texted minus held back. |SMD| under 0.1 counts as balanced")
    ax.axvspan(-0.1, 0.1, color=GRID, lw=0)
    ax.scatter(b.smd, range(len(b)), color=GREEN, s=55, zorder=3, edgecolor="white", linewidth=1.2)
    for i, v in enumerate(b.smd):
        ax.text(v, i, f"   {v:+.3f}", va="center", fontsize=9, color=INK)
    ax.axvline(0, color=INK, lw=0.8)
    ax.set_yticks(range(len(b)), b.feature)
    ax.invert_yaxis()
    ax.set_xlim(-0.12, 0.12)
    ax.grid(False)
    save(fig, "q3_balance.png")


def test_result():
    s = read("summary").set_index("metric").value
    fig, ax = figure("The SMS added 3.3 points to the purchase rate",
                     "Lift in percentage points with 95% confidence interval; CUPED adjusts for visits before the SMS",
                     height=3.4)
    forest(ax, ["Raw difference", "CUPED"], [s.lift, s.cuped_lift], [s.lift_low, s.cuped_low],
           [s.lift_high, s.cuped_high], [GREEN, BLUE])
    ax.set_xlim(0, 4.5)
    fig.subplots_adjust(top=0.72, bottom=0.18)
    save(fig, "q3_test_result.png")


def rate_by_segment():
    s = read("segments").sort_values("sort")
    fig, ax = figure("Every segment bought more when texted",
                     "Share who bought after the send, held back against texted, %")
    x = range(len(s))
    ax.bar([i - 0.2 for i in x], s.control_rate * 100, 0.38, color=GREY, label="Held back")
    ax.bar([i + 0.2 for i in x], s.sms_rate * 100, 0.38, color=GREEN, label="Texted")
    for i, (c, t) in enumerate(zip(s.control_rate, s.sms_rate)):
        ax.text(i + 0.2, t * 100 + 1, f"{t * 100:.0f}", ha="center", fontsize=8.5, color=INK)
    ax.set_xticks(list(x), [n.replace(" or ", "\nor ").replace("Needs ", "Needs\n") for n in s.segment])
    ax.legend(frameon=False, fontsize=9, ncol=2, loc="upper right")
    fig.subplots_adjust(left=0.08, bottom=0.17)
    save(fig, "q3_rate_by_segment.png")


def lift_by_segment():
    s = read("segments").sort_values("lift", ascending=False)
    fig, ax = figure("The best customers are the ones the SMS moves least",
                     "Points added to the purchase rate by the SMS, with 95% confidence intervals")
    forest(ax, s.segment, s.lift, s.low, s.high, [ORANGE if n == "Champions" else GREEN for n in s.segment])
    ax.set_xlim(0, 7.5)
    save(fig, "q3_lift_by_segment.png")


# ---- Q4: who does the SMS move
def deciles():
    d = read("deciles")
    fig, ax = figure("The top decile responds most, but the model is wrong about the bottom",
                     "Lift by decile of predicted uplift, points. Decile 1 = highest predicted. Bars show 95% intervals")
    x = d.uplift_decile
    ax.bar(x - 0.2, d.predicted, 0.38, color=GREY, label="Predicted")
    ax.bar(x + 0.2, d.lift, 0.38, color=GREEN, label="Observed",
           yerr=[d.lift - d.low, d.high - d.lift], error_kw={"ecolor": INK, "lw": 1, "capsize": 2})
    ax.axhline(0, color=INK, lw=0.8)
    ax.set_xticks(x)
    ax.legend(frameon=False, fontsize=9, ncol=2, loc="upper right")
    fig.subplots_adjust(left=0.08)
    save(fig, "q4_deciles.png")


def gain():
    g = read("gain")
    fig, ax = figure("Texting the model's top 30% reaches 53% of the extra buyers",
                     "Share of all extra buyers reached, by share of members texted in each ranking's order, %")
    for name in ("Predicted uplift", "Longest since last visit", "Biggest spenders", "Random"):
        s = g[g.ranking == name]
        ax.plot(s.share_texted, s.share_of_extra_buyers * 100, color=LISTS[name], lw=2.6 if name == "Predicted uplift" else 1.8,
                ls="--" if name == "Random" else "-")
        at30 = s[s.share_texted == 30].share_of_extra_buyers.iloc[0] * 100
        ax.text(31, at30, f"{name}, {at30:.0f}%", va="center", fontsize=9, color=INK,
                bbox={"fc": "white", "ec": "none", "pad": 1})  # keeps the label readable over the lines
    ax.axvline(30, color=GREY, lw=0.8, ls=":")
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 100)
    fig.subplots_adjust(left=0.08)
    save(fig, "q4_gain.png")


def groups():
    g = read("groups").sort_values("lift", ascending=False)
    labels = [f"{n} ({c:,})" for n, c in zip(g.client_group, g.clients)]
    fig, ax = figure("Persuadables lift most; the 'do not disturb' group is too small to call",
                     "Observed lift with 95% interval in the four textbook groups, points (members in brackets)")
    forest(ax, labels, g.lift, g.low, g.high, [GREEN if n == "Persuadable" else GREY for n in g.client_group])
    fig.subplots_adjust(left=0.25)
    save(fig, "q4_groups.png")


def rf_lift():
    rf = read("rf")
    lift = rf.pivot(index="r_score", columns="f_score", values="lift").sort_index(ascending=False)
    unsure = (rf.pivot(index="r_score", columns="f_score", values="low").sort_index(ascending=False) <= 0).to_numpy()
    fig, ax = figure("The SMS moves infrequent members most; frequent, recent ones barely move",
                     "SMS lift in points by recency and frequency score. * the 95% interval includes zero")
    heatmap(ax, lift.to_numpy(), lambda v: f"{v:+.1f}", lift.columns, lift.index, muted=unsure)
    ax.set_xlabel("frequency score (5 = most visits)", fontsize=9.5, color=INK2)
    ax.set_ylabel("recency score (5 = most recent)", fontsize=9.5, color=INK2)
    fig.subplots_adjust(left=0.12)
    save(fig, "q4_rf_lift.png")


def uplift_hist():
    u = read("uplift_hist")
    negative = u[u.uplift_from < 0].members.sum() / u.members.sum() * 100
    fig, ax = figure(f"The model expects the SMS to hurt {negative:.0f}% of members; the test says it does not",
                     "Members by predicted uplift, 1-point bins; the end bars hold everything beyond -10 and +30")
    ax.bar(u.uplift_from + 0.5, u.members / 1000, width=0.9, color=[ORANGE if x < 0 else GREEN for x in u.uplift_from])
    ax.axvline(0, color=INK, lw=0.8)
    ax.set_xlabel("predicted uplift, points", fontsize=9.5, color=INK2)
    ax.set_ylabel("members, thousands", fontsize=9.5, color=INK2)
    fig.subplots_adjust(left=0.09)
    save(fig, "q4_uplift_hist.png")


# ---- Q5: which list pays
def break_even():
    d = read("profit_grid")
    d = d[(d.budget_pct == 100) & (d.send_list == "Random")].sort_values("offer_bps")
    zero = read("summary").set_index("metric").value.break_even_offer * 100
    fig, ax = figure(f"Texting everyone stops paying once the offer passes {zero:.1f}% of the basket",
                     "Profit of texting all 200,039 members, by what the offer costs, thousands. Assumes a 25% margin and 2 per text")
    ax.plot(d.offer_bps / 100, d.profit / 1000, color=GREEN, lw=2.4, marker="o", ms=5)
    ax.axhline(0, color=INK, lw=0.8)
    ax.axvline(zero, color=ORANGE, lw=1, ls="--")
    ax.text(zero, d.profit.min() / 1000 * 0.9, f"  break-even {zero:.1f}%", color=INK, fontsize=9)
    ax.xaxis.set_major_formatter("{x:.0f}%")
    ax.yaxis.set_major_formatter("{x:,.0f}k")
    fig.subplots_adjust(left=0.1)
    save(fig, "q5_break_even.png")


def profit_by_budget():
    d = read("profit_grid")
    fig, axes = figure("With texts capped, the expected-profit list makes the most; with a 5% offer, every list loses",
                       "Profit by share of members texted, thousands. Assumes a 25% margin and 2 per text",
                       ncols=2, height=4.6)
    fig.subplots_adjust(top=0.76, bottom=0.21)
    for ax, (bps, title) in zip(axes, {0: "No offer", 500: "Offer worth 5% of the basket"}.items()):
        for name, colour in LISTS.items():
            s = d[(d.offer_bps == bps) & (d.send_list == name)]
            ax.plot(s.budget_pct, s.profit / 1000, color=colour, label=name, lw=2.8 if name == "Expected profit" else 1.8,
                    ls="--" if name == "Random" else "-")
        ax.axhline(0, color=INK, lw=0.8)
        ax.set_title(title, fontsize=10.5, loc="left", color=INK)
        ax.yaxis.set_major_formatter("{x:,.0f}k")
        ax.xaxis.set_major_formatter("{x:.0f}%")
    fig.legend(*axes[0].get_legend_handles_labels(), loc="lower center", ncol=5, fontsize=8.5, frameon=False)
    save(fig, "q5_profit_by_budget.png")


CHARTS = [spend_concentration, lorenz, visits_hist, rf_spend, weekly_shoppers, retention, lapsing,
          balance, test_result, rate_by_segment, lift_by_segment, deciles, uplift_hist, gain, groups, rf_lift,
          break_even, profit_by_budget]

if __name__ == "__main__":
    for chart in CHARTS:
        chart()
    print(f"wrote {len(CHARTS)} charts to {OUT}")
