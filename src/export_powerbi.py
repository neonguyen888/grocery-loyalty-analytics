"""Write the CSVs behind the Power BI report and the report charts to data/powerbi.
Aggregates only: no row describes a single client.
Run after q4_q5_report.py, which builds the analysis tables.
"""
import os
from pathlib import Path

import numpy as np
import pandas as pd
import psycopg

from checks import cuped, diff_ci, lift_by, qini, srm_pvalue
from q1_q3_report import top20_share, weekly_shoppers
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
        totals = q(con, """select count(*) as receipts, count(distinct purchased_at::date) as days
                           from marts.fct_transactions""").iloc[0]
        rfm = q(con, """select count(*) as members, sum(is_lapsing::int) as lapsing, max(lapse_after_days)::int as lapse_days
                        from marts.mart_client_rfm""").iloc[0]
        top20 = top20_share(con)
        weekly = weekly_shoppers(con)
        retention = q(con, "select cohort_quarter, period, active_clients, retention::float from marts.mart_retention_cohort order by 1, 2")
        grid = q(con, "select send_list, budget, offer, profit from analysis.profit_grid order by offer, budget, send_list")
        # chart-only aggregates: visits per member, members and spend by R and F score
        visits = q(con, """select least(frequency, 100) as visits, count(*) as members
                           from marts.mart_client_rfm group by 1 order by 1""")  # 100+ visits in one bar
        rf = q(con, """select r_score, f_score, count(*) as members, avg(monetary)::float as avg_spend
                       from marts.mart_client_rfm group by 1, 2""")
        spend = q(con, "select monetary::float as spend from marts.mart_client_rfm order by 1 desc").spend
        exp = q(con, """select e.*, e.purchased_after as y, r.segment, r.r_score, r.f_score, u.uplift, u.uplift_decile, u.client_group
                        from marts.mart_experiment e
                        join marts.mart_client_rfm r using (client_id)
                        join analysis.client_uplift u using (client_id) order by client_id""")

    # the test result, raw and CUPED-adjusted, as on the SMS test page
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

    # Lorenz curve: share of all spend held by the top x% of members
    top_share = spend.cumsum() / spend.sum()
    lorenz = pd.DataFrame({"members_pct": range(0, 101),
                           "spend_share": [0.0] + [top_share.iloc[round(p / 100 * len(spend)) - 1] for p in range(1, 101)]})
    # SMS lift in each R x F cell
    exp["rf"] = exp.r_score.astype(str) + "-" + exp.f_score.astype(str)
    rf_lift = points(lift_by(exp, "rf"))
    rf_lift[["r_score", "f_score"]] = rf_lift.rf.str.split("-", expand=True).astype(int)
    counts, edges = np.histogram(np.clip(100 * exp.uplift, -10, 29.9), bins=np.arange(-10, 30.5, 1))  # ends hold the tails

    summary = {
        "members": rfm.members, "receipts": totals.receipts, "days": totals.days, "lapsing": rfm.lapsing,
        "lapse_days": rfm.lapse_days, "top20_share": top20, "srm_p": srm_pvalue(len(sms), len(ctrl)),
        "test_members": len(exp), "sms_members": len(sms), "control_members": len(ctrl),
        "sms_rate": sms.mean(), "control_rate": ctrl.mean(),
        "lift": 100 * raw["diff"], "lift_low": 100 * raw["low"], "lift_high": 100 * raw["high"],
        "cuped_lift": 100 * adj["diff"], "cuped_low": 100 * adj["low"], "cuped_high": 100 * adj["high"],
        "break_even_offer": break_even_offer(exp),
    }
    # one CSV per table in the Power BI model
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
        "visits": visits, "lorenz": lorenz,
        "rf": rf.merge(rf_lift.drop(columns=["rf", "clients"]), on=["r_score", "f_score"], how="left"),
        "uplift_hist": pd.DataFrame({"uplift_from": edges[:-1], "members": counts}),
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
