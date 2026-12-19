"""Write the CSVs behind the Power BI report to data/powerbi. Aggregates only: no row describes a single client.
Run after q4_q5_report.py, which builds the analysis tables.
"""
import os
from pathlib import Path

import numpy as np
import pandas as pd
import psycopg

from checks import cuped, diff_ci, lift_by, qini
from q4_q5_report import break_even_offer
from week0_checks import balance_table, q

OUT = Path("data/powerbi")
SEGMENTS = ["Champions", "Loyal", "New or occasional", "Needs attention", "At risk", "Hibernating"]
FEATURE_LABELS = {"age": "Age", "card_tenure_days": "Days since card issue", "days_since_last_purchase": "Days since last visit",
                  "receipts": "Visits", "lifetime_spend": "Spend", "avg_receipt": "Average receipt"}


def points(lifts: pd.DataFrame) -> pd.DataFrame:
    """Lift in percentage points, with the interval as text for tables."""
    out = lifts.assign(**{c: 100 * lifts[c] for c in ("lift", "low", "high")})
    out["ci"] = [f"{r.low:+.1f} to {r.high:+.1f}" for r in out.itertuples()]
    return out


def main() -> None:
    os.environ.setdefault("PGHOST", "localhost")
    os.environ.setdefault("PGDATABASE", "grocery_loyalty")
    with psycopg.connect() as con:
        segments = q(con, """select segment, count(*) as members, sum(monetary)::float as spend, avg(frequency)::float as visits,
                                    avg(recency_days)::float as days_since_visit, avg(is_lapsing::int)::float as lapsing
                             from marts.mart_client_rfm group by 1""")
        totals = q(con, """select count(*) as receipts, min(purchased_at)::date as first_day, max(purchased_at)::date as last_day
                           from marts.fct_transactions""").iloc[0]
        rfm = q(con, """select count(*) as members, sum(is_lapsing::int) as lapsing, max(lapse_after_days)::int as lapse_days,
                               (sum(monetary) filter (where q = 1) / sum(monetary))::float as top20
                        from (select *, ntile(5) over (order by monetary desc) as q from marts.mart_client_rfm) s""").iloc[0]
        weekly = q(con, """select min(purchased_at)::date as week_start, count(distinct client_id) as shoppers
                           from marts.fct_transactions
                           group by (purchased_at::date - (select min(purchased_at)::date from marts.fct_transactions)) / 7
                           having count(distinct purchased_at::date) = 7 order by 1""")
        retention = q(con, "select cohort_quarter, period, active_clients, retention::float from marts.mart_retention_cohort order by 1, 2")
        grid = q(con, "select send_list, budget, offer, profit from analysis.profit_grid order by offer, budget, send_list")
        exp = q(con, """select e.*, e.purchased_after as y, r.segment, u.uplift, u.uplift_decile, u.client_group
                        from marts.mart_experiment e
                        join marts.mart_client_rfm r using (client_id)
                        join analysis.client_uplift u using (client_id) order by client_id""")

    sms, ctrl = exp.y[exp.is_treated == 1], exp.y[exp.is_treated == 0]
    raw = diff_ci(sms, ctrl)
    adj_y = pd.Series(cuped(exp.y, exp.receipts), index=exp.index)
    adj = diff_ci(adj_y[exp.is_treated == 1], adj_y[exp.is_treated == 0])
    exp["value"] = exp.y * exp.avg_receipt.astype(float)

    # share of all extra buyers reached by texting the top x% of each ranking
    gain = []
    for name, col in {"Predicted uplift": "uplift", "Longest since last visit": "days_since_last_purchase",
                      "Biggest spenders": "lifetime_spend"}.items():
        curve, _ = qini(exp.y, exp.is_treated, exp[col])
        # the curve counts texted clients only, so scale each point to everyone in the top x%
        order = np.argsort(-exp[col].astype(float).to_numpy(), kind="stable")
        texted = np.cumsum(exp.is_treated.to_numpy()[order])
        for share in range(0, 101, 5):
            k = round(share / 100 * len(exp)) - 1
            extra = 0.0 if share == 0 else curve[k] * (k + 1) / texted[k]
            gain.append((name, share, extra / (curve[-1] * len(exp) / texted[-1])))
    gain += [("Random", share, share / 100) for share in range(0, 101, 5)]

    summary = {
        "members": rfm.members, "receipts": totals.receipts, "lapsing": rfm.lapsing, "lapse_days": rfm.lapse_days,
        "top20_share": rfm.top20, "test_members": len(exp), "sms_members": len(sms), "control_members": len(ctrl),
        "sms_rate": sms.mean(), "control_rate": ctrl.mean(),
        "lift": 100 * raw["diff"], "lift_low": 100 * raw["low"], "lift_high": 100 * raw["high"],
        "cuped_lift": 100 * adj["diff"], "cuped_low": 100 * adj["low"], "cuped_high": 100 * adj["high"],
        "break_even_offer": break_even_offer(exp),
    }
    tables = {
        "summary": pd.DataFrame(summary.items(), columns=["metric", "value"]),
        "segments": segments.merge(points(lift_by(exp, "segment")).drop(columns="clients"), on="segment")
                            .assign(sort=lambda d: d.segment.map(SEGMENTS.index)).sort_values("sort"),
        "weekly": weekly,
        "retention": retention.assign(cohort=[f"{d:%Y} Q{(d.month - 1) // 3 + 1}" for d in retention.cohort_quarter]),
        "balance": balance_table(exp).assign(feature=lambda d: d.feature.map(FEATURE_LABELS),
                                             smd=lambda d: d.smd.round(3) + 0.0),  # + 0.0 turns -0.0 into 0.0
        "deciles": points(lift_by(exp, "uplift_decile")).assign(
            predicted=100 * exp.groupby("uplift_decile").uplift.mean().to_numpy()),
        "groups": points(lift_by(exp, "client_group")).sort_values("clients", ascending=False),
        "gain": pd.DataFrame(gain, columns=["ranking", "share_texted", "share_of_extra_buyers"]),
        # whole numbers, so slicer choices match exactly
        "profit_grid": grid.assign(budget_pct=(100 * grid.budget).round().astype(int),
                                   offer_bps=(10_000 * grid.offer).round().astype(int)).drop(columns=["budget", "offer"]),
    }
    OUT.mkdir(parents=True, exist_ok=True)
    for name, t in tables.items():
        t.to_csv(OUT / f"{name}.csv", index=False, float_format="%.6f")
    print(f"wrote {len(tables)} CSVs to {OUT}")


if __name__ == "__main__":
    main()
