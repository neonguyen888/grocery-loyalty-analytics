"""Q4-Q5: which clients does the SMS move, and which send list makes the most money?
Writes reports/q4_q5_findings.md and two tables for Power BI: analysis.client_uplift and analysis.profit_grid.
Run after dbt build. Every number in the report comes from here.
"""
import os
from pathlib import Path

import numpy as np
import psycopg
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.model_selection import StratifiedKFold

from checks import diff_ci, qini
from q1_q3_report import pct, table
from week0_checks import q

FEATURES = ["age", "is_female", "card_tenure_days", "has_redeemed_points", "days_since_last_purchase",
            "receipts", "lifetime_spend", "avg_receipt", "r_score", "f_score", "m_score"]
# Assumptions for Q5, not in the data. Change them here; the report shows how the answer moves.
MARGIN = 0.25        # gross margin on an extra basket
SMS_COST = 2.0       # cost of one text, same currency as receipts
DISCOUNTS = [0.0, 0.02, 0.05]  # what the offer costs, as a share of the basket of every texted buyer
BUDGETS = [0.1, 0.2, 0.3, 0.5]
HEADLINE = (0.3, 0.05)  # budget and offer the report leads with, fixed before looking at results


def t_learner(df):
    """Fit one model on treated clients and one on control, with 2-fold cross-fitting so every
    client is scored by models that never saw them. Returns P(buy | SMS) and P(buy | no SMS)."""
    p1, p0 = np.zeros(len(df)), np.zeros(len(df))
    x, y, t = df[FEATURES].to_numpy(float), df.y.to_numpy(), df.is_treated.to_numpy()
    for train, test in StratifiedKFold(2, shuffle=True, random_state=42).split(x, 2 * t + y):
        for arm, out in ((1, p1), (0, p0)):
            fit = train[t[train] == arm]
            model = HistGradientBoostingClassifier(max_iter=300, learning_rate=0.05, min_samples_leaf=200,
                                                   random_state=0).fit(x[fit], y[fit])
            out[test] = model.predict_proba(x[test])[:, 1]
    return p1, p0


def profit(sel, discount):
    """Profit of texting the selected clients, from what treated and control clients in the selection did.
    Value of a purchase = the client's average receipt before the SMS."""
    vt = sel.value[sel.is_treated == 1].mean()
    vc = sel.value[sel.is_treated == 0].mean()
    return len(sel) * (MARGIN * (vt - vc) - SMS_COST - discount * vt)


def break_even_offer(sel):
    """Largest offer, as a share of the basket, at which texting the selection still pays for itself."""
    vt = sel.value[sel.is_treated == 1].mean()
    return (MARGIN * (vt - sel.value[sel.is_treated == 0].mean()) - SMS_COST) / vt


def top(df, score, share):
    return df.loc[df[score].rank(ascending=False, method="first") <= share * len(df)]


def main() -> None:
    os.environ.setdefault("PGHOST", "localhost")
    os.environ.setdefault("PGDATABASE", "grocery_loyalty")
    with psycopg.connect() as con:
        df = q(con, """select e.client_id, e.is_treated, e.purchased_after as y, e.age, (e.gender = 'F')::int as is_female,
                              e.card_tenure_days, e.has_redeemed_points::int as has_redeemed_points,
                              e.days_since_last_purchase, e.receipts, e.lifetime_spend, e.avg_receipt,
                              r.r_score, r.f_score, r.m_score, r.segment
                       from marts.mart_experiment e left join marts.mart_client_rfm r using (client_id)
                       order by e.client_id""")
    for c in FEATURES:
        df[c] = df[c].astype(float)

    df["p1"], df["p0"] = t_learner(df)
    df["uplift"] = df.p1 - df.p0
    df["value"] = df.y * df.avg_receipt
    # textbook four groups from the two predicted probabilities
    df["group"] = np.select(
        [(df.p1 >= 0.5) & (df.p0 < 0.5), (df.p1 >= 0.5) & (df.p0 >= 0.5), (df.p1 < 0.5) & (df.p0 >= 0.5)],
        ["Persuadable", "Sure thing", "Do not disturb"], "Lost cause")
    df["random"] = np.random.default_rng(0).random(len(df))
    rules = {"uplift model": "uplift", "biggest spenders": "lifetime_spend",
             "drifting away (longest since last visit)": "days_since_last_purchase", "random": "random"}
    # expected profit per text from the same two models; the offer is paid on every texted buyer
    for d in DISCOUNTS:
        df[f"profit_{d}"] = df.avg_receipt * (MARGIN * df.uplift - d * df.p1) - SMS_COST

    def lists(d):
        return {"uplift model, ranked by expected profit": f"profit_{d}", **rules}

    # Q4: does the ranking find the clients the SMS moves?
    qinis = {name: qini(df.y, df.is_treated, df[col])[1] for name, col in rules.items()}
    df["decile"] = 10 - (df.uplift.rank(method="first") * 10 // (len(df) + 1)).astype(int)
    deciles = []
    for d, g in df.groupby("decile"):
        r = diff_ci(g.y[g.is_treated == 1], g.y[g.is_treated == 0])
        deciles.append((d, f"{100 * g.uplift.mean():+.1f}", pct(g.y[g.is_treated == 0].mean()),
                        pct(g.y[g.is_treated == 1].mean()), f"{100 * r['diff']:+.1f} ({100 * r['low']:+.1f} to {100 * r['high']:+.1f})"))
    bottom = df[df.decile >= 9]
    bottom_lift = diff_ci(bottom.y[bottom.is_treated == 1], bottom.y[bottom.is_treated == 0])
    top_lift = diff_ci(df.y[(df.decile == 1) & (df.is_treated == 1)], df.y[(df.decile == 1) & (df.is_treated == 0)])
    groups = []
    for name in ["Persuadable", "Sure thing", "Lost cause", "Do not disturb"]:
        g = df[df.group == name]
        r = diff_ci(g.y[g.is_treated == 1], g.y[g.is_treated == 0]) if len(g) > 50 else None
        groups.append((name, f"{len(g):,} ({pct(len(g) / len(df))})",
                       f"{100 * r['diff']:+.1f} ({100 * r['low']:+.1f} to {100 * r['high']:+.1f})" if r else "too few"))

    # Q5: profit of each send list at each budget
    profits = {(n, b, d): profit(top(df, col, b), d) for d in DISCOUNTS for n, col in lists(d).items() for b in BUDGETS}
    everyone = {d: profit(df, d) for d in DISCOUNTS}
    positive = {d: df[df[f"profit_{d}"] > 0] for d in DISCOUNTS}

    # bootstrap the headline: how sure is the gap between each list and the best one?
    b, d = HEADLINE
    hl = lists(d)
    best = max(hl, key=lambda n: profits[(n, b, d)])
    rng, gaps = np.random.default_rng(1), {n: [] for n in hl if n != best}
    for _ in range(200):
        s = df.iloc[rng.integers(0, len(df), len(df))].reset_index(drop=True)
        best_profit = profit(top(s, hl[best], b), d)
        for n in gaps:
            gaps[n].append(best_profit - profit(top(s, hl[n], b), d))
    gaps = {n: np.percentile(v, [2.5, 97.5]) for n, v in gaps.items()}

    # every list x budget x offer, for the Power BI budget simulator
    grid = []
    for offer in np.arange(0, 0.051, 0.005).round(3):
        if f"profit_{offer}" not in df:
            df[f"profit_{offer}"] = df.avg_receipt * (MARGIN * df.uplift - offer * df.p1) - SMS_COST
        grid += [(n, budget, offer, profit(top(df, col, budget), offer))
                 for n, col in {"uplift model, ranked by expected profit": f"profit_{offer}", **rules}.items()
                 for budget in np.arange(0.1, 1.01, 0.1).round(1)]

    with psycopg.connect() as con:
        con.execute("create schema if not exists analysis")
        con.execute("drop table if exists analysis.client_uplift")
        con.execute("create table analysis.client_uplift (client_id text primary key, p_buy_with_sms float,"
                    " p_buy_without_sms float, uplift float, uplift_decile int, client_group text)")
        with con.cursor().copy("copy analysis.client_uplift from stdin") as copy:
            for r in df[["client_id", "p1", "p0", "uplift", "decile", "group"]].itertuples(index=False):
                copy.write_row(r)
        con.execute("drop table if exists analysis.profit_grid")
        con.execute("create table analysis.profit_grid (send_list text, budget float, offer float, profit float)")
        with con.cursor().copy("copy analysis.profit_grid from stdin") as copy:
            for r in grid:
                copy.write_row([r[0], float(r[1]), float(r[2]), float(r[3])])

    def money(v):
        return f"{v / 1000:,.0f}k"

    lines = [
        "# Q4-Q5 findings",
        "",
        "Generated by `src/q4_q5_report.py`. Do not edit by hand.",
        "",
        "## Q4: which clients does the SMS move?",
        "",
        "Two gradient-boosted models (a T-learner): one predicts buying with the SMS, trained on texted clients, "
        "the other without it, trained on the control group. Predicted uplift is the difference. "
        "With 2-fold cross-fitting every client is scored by models that never saw them, so all "
        f"{len(df):,} experiment clients are used to check the ranking. Features are behaviour from before the "
        "SMS: " + ", ".join(f"`{f}`" for f in FEATURES) + ".",
        "",
        "Observed lift by decile of predicted uplift (decile 1 = highest predicted):",
        "",
        "| decile | predicted uplift (pts) | control bought | SMS bought | observed lift, pts (95% CI) |",
        "|---|---|---|---|---|",
        *[f"| {' | '.join(str(v) for v in r)} |" for r in deciles],
        "",
        f"The top decile lifts {100 * top_lift['diff']:.1f} points, {top_lift['diff'] / bottom_lift['diff']:.1f} times "
        f"the bottom two deciles ({100 * bottom_lift['diff']:.1f} points). The model finds who the SMS moves most. "
        + ("Its negative predictions are wrong, though: the bottom two deciles still lift, with a 95% CI of "
           f"{100 * bottom_lift['low']:.1f} to {100 * bottom_lift['high']:.1f} points, so this data shows no group "
           "the SMS puts off buying." if bottom_lift["low"] > 0 else
           "The bottom two deciles show no clear lift, which leaves room for a group the SMS puts off."),
        "",
        "Qini coefficient on the same clients (higher means the ranking puts the clients the SMS moves first; "
        "random targeting is about 0):",
        "",
        "| ranking | Qini |",
        "|---|---|",
        *[f"| {n} | {v:+.4f} |" for n, v in sorted(qinis.items(), key=lambda kv: -kv[1])],
        "",
        "The four groups, from the two predicted probabilities (cut at 50%), with the lift actually observed in each:",
        "",
        "| group | clients | observed lift, pts (95% CI) |",
        "|---|---|---|",
        *[f"| {' | '.join(r)} |" for r in groups],
        "",
        "## Q5: which send list makes the most money?",
        "",
        f"Assumptions, not in the data: gross margin {pct(MARGIN, 0)} on an extra basket, {SMS_COST:.0f} per text, "
        "and the offer costs a share of the basket of every texted client who buys, including those who would have "
        "bought anyway. A purchase is valued at the client's average receipt before the SMS. Profit is measured on "
        f"what treated and control clients in each list actually did, for the {len(df):,} experiment clients.",
        "",
        f"Texting everyone: {', '.join(f'{money(everyone[d])} with a {pct(d, 0)} offer' for d in DISCOUNTS)}. "
        f"It breaks even at an offer worth {pct(break_even_offer(df))} of the basket, because the offer is paid to "
        f"the {pct(df.y[df.is_treated == 1].mean(), 0)} of texted clients who buy, while the SMS adds only "
        f"{100 * (df.y[df.is_treated == 1].mean() - df.y[df.is_treated == 0].mean()):.1f} points of buyers.",
        "",
        *[line for d in DISCOUNTS for line in (
            f"Offer costing {pct(d, 0)} of the basket, profit by share of clients texted:",
            "",
            "| send list | " + " | ".join(pct(b, 0) for b in BUDGETS) + " |",
            "|---|" + "---|" * len(BUDGETS),
            *[f"| {n} | " + " | ".join(money(profits[(n, b, d)]) for b in BUDGETS) + " |" for n in lists(d)],
            "",
            f"Texting only the {len(positive[d]):,} clients ({pct(len(positive[d]) / len(df))}) with positive "
            f"expected profit: {money(profit(positive[d], d))} observed, against {money(positive[d][f'profit_{d}'].sum())} "
            "the models expected.",
            "")],
        f"Headline, set before the results: {pct(b, 0)} of clients and a {pct(d, 0)} offer. The best list there is "
        f"the {best}. Bootstrap 95% intervals for its lead: "
        + "; ".join(f"over {n}, {money(lo)} to {money(hi)}" for n, (lo, hi) in gaps.items()) + ". "
        "The bootstrap resamples clients with their scores fixed, so it covers noise in the evaluation, "
        "not in fitting the models.",
    ]
    out = Path("reports/q4_q5_findings.md")
    out.write_text("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
