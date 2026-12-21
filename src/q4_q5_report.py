"""Q4-Q5: which clients does the SMS move, and which send list makes the most money?
Writes reports/q4_q5_findings.md and the tables analysis.client_uplift and analysis.profit_grid.
Run after dbt build. Every number in the report comes from here.
"""
import os
from pathlib import Path

import numpy as np
import pandas as pd
import psycopg
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.model_selection import StratifiedKFold

from checks import diff_ci, lift_by, qini
from q1_q3_report import pct
from week0_checks import q

FEATURES = ["age", "is_female", "card_tenure_days", "has_redeemed_points", "days_since_last_purchase",
            "receipts", "lifetime_spend", "avg_receipt", "r_score", "f_score", "m_score"]
# Assumptions for Q5, not in the data
MARGIN = 0.25    # gross margin on a basket
SMS_COST = 2.0   # cost of one text, same currency as receipts
OFFERS = np.arange(0, 0.051, 0.005).round(3)  # what the offer costs, as a share of the basket of every texted buyer
BUDGETS = np.arange(0.1, 1.01, 0.1).round(1)  # share of clients texted
SPLITS = 10      # a single split moved the 30% profit by about 75k, so scores are averaged over ten
PROFIT_LIST, UPLIFT_LIST, SPEND_LIST, AWAY_LIST, RANDOM_LIST = (
    "Expected profit", "Predicted uplift", "Biggest spenders", "Longest since last visit", "Random")


def t_learner(df):
    """P(buy | SMS) and P(buy | no SMS) for every client: one model fitted on texted clients, one on control.
    2-fold cross-fitting, so no client is scored by a model that saw them, averaged over SPLITS random splits."""
    p1, p0 = np.zeros(len(df)), np.zeros(len(df))
    x, y, t = df[FEATURES].to_numpy(float), df.y.to_numpy(), df.is_treated.to_numpy()
    for seed in range(SPLITS):
        for train, test in StratifiedKFold(2, shuffle=True, random_state=seed).split(x, 2 * t + y):
            for arm, out in ((1, p1), (0, p0)):
                fit = train[t[train] == arm]
                model = HistGradientBoostingClassifier(max_iter=300, learning_rate=0.05, min_samples_leaf=200,
                                                       random_state=0).fit(x[fit], y[fit])
                out[test] += model.predict_proba(x[test])[:, 1] / SPLITS
    return p1, p0


def basket_per_client(sel):
    """Average basket per client in the selection, zero for clients who did not buy: (texted, control)."""
    return sel.value[sel.is_treated == 1].mean(), sel.value[sel.is_treated == 0].mean()


def profit(sel, offer):
    """Profit of texting everyone in the selection, from what its texted and control clients did."""
    sms, ctrl = basket_per_client(sel)
    return len(sel) * (MARGIN * (sms - ctrl) - SMS_COST - offer * sms)


def break_even_offer(sel):
    """Largest offer, as a share of the basket, at which texting the selection pays for itself."""
    sms, ctrl = basket_per_client(sel)
    return (MARGIN * (sms - ctrl) - SMS_COST) / sms


def top(df, score, share):
    return df.loc[score.rank(ascending=False, method="first") <= share * len(df)]


def list_profits(df, budget, offer):
    """Profit of each send list. Random is its expected value: the same share of texting everyone."""
    scores = {PROFIT_LIST: df.avg_receipt * (MARGIN * df.uplift - offer * df.p1) - SMS_COST,
              UPLIFT_LIST: df.uplift, SPEND_LIST: df.lifetime_spend, AWAY_LIST: df.days_since_last_purchase}
    out = {name: profit(top(df, s, budget), offer) for name, s in scores.items()}
    return out | {RANDOM_LIST: budget * profit(df, offer)}


def money(v):
    return f"{v / 1000:,.0f}k"


def ci(values, fmt=money):
    lo, hi = np.percentile(values, [2.5, 97.5])
    return f"{fmt(lo)} to {fmt(hi)}"


def lift_rows(lifts):
    return [f"{pct(r.control_rate)} | {pct(r.sms_rate)} | {100 * r.lift:+.1f} ({100 * r.low:+.1f} to {100 * r.high:+.1f}) |"
            for r in lifts.itertuples()]


def main() -> None:
    os.environ.setdefault("PGHOST", "localhost")
    os.environ.setdefault("PGDATABASE", "grocery_loyalty")
    with psycopg.connect() as con:
        df = q(con, """select e.client_id, e.is_treated, e.purchased_after as y, e.age, (e.gender = 'F')::int as is_female,
                              e.card_tenure_days, e.has_redeemed_points::int as has_redeemed_points,
                              e.days_since_last_purchase, e.receipts, e.lifetime_spend, e.avg_receipt,
                              r.r_score, r.f_score, r.m_score
                       from marts.mart_experiment e left join marts.mart_client_rfm r using (client_id)
                       order by e.client_id""")
    df[FEATURES] = df[FEATURES].astype(float)
    df["p1"], df["p0"] = t_learner(df)
    df["uplift"] = df.p1 - df.p0
    df["value"] = df.y * df.avg_receipt  # a purchase is worth the client's average receipt before the SMS

    # Q4: does the ranking find the clients the SMS moves?
    # decile 1 holds the 10% with the highest predicted uplift
    df["decile"] = 10 - (df.uplift.rank(method="first") * 10 // (len(df) + 1)).astype(int)
    # the four textbook groups, from the two predicted probabilities cut at 50%
    df["client_group"] = np.select(
        [(df.p1 >= 0.5) & (df.p0 < 0.5), (df.p1 >= 0.5) & (df.p0 >= 0.5), (df.p1 < 0.5) & (df.p0 >= 0.5)],
        ["Persuadable", "Sure thing", "Do not disturb"], "Lost cause")
    deciles, groups = lift_by(df, "decile"), lift_by(df, "client_group").sort_values("lift", ascending=False)
    predicted = df.groupby("decile").uplift.mean()
    low = df[df.decile >= 9]  # where the model expects the SMS to do least, or harm
    low_lift = diff_ci(low.y[low.is_treated == 1], low.y[low.is_treated == 0])
    qinis = {name: qini(df.y, df.is_treated, df[col])[1] for name, col in
             {UPLIFT_LIST: "uplift", SPEND_LIST: "lifetime_spend", AWAY_LIST: "days_since_last_purchase"}.items()}

    # Q5: every list x budget x offer, then a bootstrap at 30% of clients with no offer and with a 5% offer
    grid = [(name, float(b), float(o), float(v)) for o in OFFERS for b in BUDGETS
            for name, v in list_profits(df, b, o).items()]
    point = {o: list_profits(df, 0.3, o) for o in (0.0, 0.05)}
    # resample clients 200 times to put intervals on profit and on the break-even offer
    rng, boot, everyone, even = np.random.default_rng(1), {o: [] for o in point}, [], []
    for _ in range(200):
        s = df.iloc[rng.integers(0, len(df), len(df))].reset_index(drop=True)
        for o in boot:
            boot[o].append(list_profits(s, 0.3, o))
        everyone.append(profit(s, 0.0))
        even.append(break_even_offer(s))
    boot = {o: pd.DataFrame(v) for o, v in boot.items()}
    # clients the models expect to pay for their own text, with no offer
    expected = df.avg_receipt * MARGIN * df.uplift - SMS_COST
    picked = df[expected > 0]

    # scores and the profit grid go back to Postgres, for export_powerbi.py
    with psycopg.connect() as con:
        con.execute("create schema if not exists analysis")
        con.execute("drop table if exists analysis.client_uplift, analysis.profit_grid")
        con.execute("create table analysis.client_uplift (client_id text primary key, p_buy_with_sms float,"
                    " p_buy_without_sms float, uplift float, uplift_decile int, client_group text)")
        with con.cursor().copy("copy analysis.client_uplift from stdin") as copy:
            for r in df[["client_id", "p1", "p0", "uplift", "decile", "client_group"]].itertuples(index=False):
                copy.write_row(r)
        con.execute("create table analysis.profit_grid (send_list text, budget float, offer float, profit float)")
        with con.cursor().copy("copy analysis.profit_grid from stdin") as copy:
            for r in grid:
                copy.write_row(r)

    # ---- report text
    def budget_table(offer):
        """Markdown table: each list's profit at 30% of clients, and how far the expected-profit list leads it."""
        p, b = point[offer], boot[offer]
        return ["| send list | profit (95% CI) | lead of the expected-profit list (95% CI) |", "|---|---|---|",
                *[f"| {n} | {money(v)} ({ci(b[n])}) | " +
                  ("" if n == PROFIT_LIST else f"{money(p[PROFIT_LIST] - v)} ({ci(b[PROFIT_LIST] - b[n])})") + " |"
                  for n, v in sorted(p.items(), key=lambda kv: -kv[1])]]

    sms_rate, ctrl_rate = df.y[df.is_treated == 1].mean(), df.y[df.is_treated == 0].mean()
    lines = [
        "# Q4-Q5 findings",
        "",
        "Generated by `src/q4_q5_report.py`. Do not edit by hand.",
        "",
        "## Q4: which clients does the SMS move?",
        "",
        "Two gradient-boosted models (a T-learner): one predicts buying with the SMS and is trained on texted clients, "
        "the other predicts buying without it and is trained on the control group. Predicted uplift is the difference. "
        f"Clients are scored only by models that never saw them (2-fold cross-fitting, averaged over {SPLITS} random "
        f"splits), so all {len(df):,} experiment clients can be used to check the ranking. Features are behaviour "
        "from before the SMS: " + ", ".join(f"`{f}`" for f in FEATURES) + ".",
        "",
        "Lift by decile of predicted uplift (decile 1 = highest predicted):",
        "",
        "| decile | predicted uplift (pts) | control bought | SMS bought | observed lift, pts (95% CI) |",
        "|---|---|---|---|---|",
        *[f"| {d} | {100 * predicted[d]:+.1f} | {row}" for d, row in zip(deciles.decile, lift_rows(deciles))],
        "",
        f"The top decile lifts {100 * deciles.lift[0]:.1f} points, {deciles.lift[0] / low_lift['diff']:.1f} times the "
        f"bottom two ({100 * low_lift['diff']:.1f} points, 95% CI {100 * low_lift['low']:.1f} to "
        f"{100 * low_lift['high']:.1f}). "
        + ("The model expects the SMS to hurt part of that bottom group, and the data does not back it up: "
           "they still buy more when texted." if low_lift["low"] > 0 else
           "The bottom two show no clear lift."),
        "",
        "Qini coefficient (how well a ranking puts the clients the SMS moves first; random order scores 0):",
        "",
        "| ranking | Qini |",
        "|---|---|",
        *[f"| {n} | {v:+.4f} |" for n, v in sorted(qinis.items(), key=lambda kv: -kv[1])],
        "",
        "The four textbook groups, from the two predicted probabilities cut at 50%:",
        "",
        "| group | clients | control bought | SMS bought | observed lift, pts (95% CI) |",
        "|---|---|---|---|---|",
        *[f"| {r.client_group} | {r.clients:,} ({pct(r.clients / len(df))}) | {row}"
          for r, row in zip(groups.itertuples(), lift_rows(groups))],
        "",
        "## Q5: which send list makes the most money?",
        "",
        f"Assumptions, not in the data: a {pct(MARGIN, 0)} gross margin, {SMS_COST:.0f} per text, and an offer that "
        "costs a share of the basket of every texted client who buys, including those who would have bought anyway. "
        "A purchase is valued at the client's average receipt before the SMS. Profit comes from what the texted and "
        f"control clients on each list did, scaled to texting the whole list. It covers the {len(df):,} experiment clients.",
        "",
        f"Texting everyone with no offer makes {money(profit(df, 0.0))} (95% CI {ci(everyone)}). It breaks even at an "
        f"offer worth {pct(break_even_offer(df))} of the basket (95% CI {ci(even, pct)}): {pct(sms_rate, 0)} of texted "
        f"clients buy and collect the offer, and {pct(ctrl_rate / sms_rate, 0)} of those would have bought without the SMS.",
        "",
        "The source does not say what the SMS contained. The no-offer case assumes the same lift without a discount, "
        "which is only true if the SMS in the test was a plain reminder or the discount did not matter.",
        "",
        "With no offer, texting everyone makes about as much as the best partial list, so a ranking only pays when the "
        "number of texts is capped or the offer has a cost.",
        "",
        "Texting 30% of clients, no offer:",
        "",
        *budget_table(0.0),
        "",
        "Texting 30% of clients, offer worth 5% of the basket:",
        "",
        *budget_table(0.05),
        "",
        "The 30% budget and the 5% offer were picked before any result was in. The expected-profit list was not: I "
        "added it after a first run showed that ranking on uplift alone ignores how much a client spends. Treat its "
        "lead as something to confirm on a new campaign.",
        "",
        f"The models overstate profit. They expect {len(picked):,} clients ({pct(len(picked) / len(df))}) to pay for "
        f"their own text with no offer, and {money(expected[expected > 0].sum())} in total; those clients brought "
        f"{money(profit(picked, 0.0))}.",
        "",
        "The bootstrap resamples clients 200 times with their scores fixed. It covers noise in measuring each list, "
        "and leaves out noise in fitting the models.",
    ]
    out = Path("reports/q4_q5_findings.md")
    out.write_text("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
