# Grocery Loyalty Analytics | Stop Paying Customers Who'd Buy Anyway

**Neo Nguyen** · PostgreSQL · dbt · Airflow · Python (scikit-learn) · Power BI

![PostgreSQL](https://img.shields.io/badge/PostgreSQL-4169E1?logo=postgresql&logoColor=white) ![dbt](https://img.shields.io/badge/dbt-FF694B?logo=dbt&logoColor=white) ![Airflow](https://img.shields.io/badge/Airflow-017CEE?logo=apacheairflow&logoColor=white) ![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white) ![Power BI](https://img.shields.io/badge/Power_BI-F2C811?logo=powerbi&logoColor=black) [![ci](https://github.com/neonguyen888/grocery-loyalty-analytics/actions/workflows/ci.yml/badge.svg)](https://github.com/neonguyen888/grocery-loyalty-analytics/actions/workflows/ci.yml)

**Of every 100 loyalty members who bought after a promo text, 95 would have bought anyway.**

A grocery chain texted half of 200,039 loyalty members and held the other half back. The text worked, but any discount attached to it would go mostly to people who were coming in regardless. I measured what the SMS changed, built a model that finds the members it actually moves, and priced five ways of choosing who to text.

| +3.3 points | 0.7% | 338k vs 97k |
|---|---|---|
| rise in the purchase rate when texted (95% CI 2.9 to 3.7) | the largest discount, as a share of the basket, at which texting everyone still pays | profit from texting the 30% the model picks, against the 30% who spend most, with no discount |

## Questions

1. Who are the loyalty members, and who brings in most of the spend?
2. How long do members keep shopping, and who is drifting away?
3. Did the SMS make people buy more, on average?
4. Which members did it change? Some buy only because of the SMS, some would buy anyway, some never buy, and some buy less after being texted.
5. With a fixed SMS budget, which send list makes the most profit: everyone, the biggest spenders, members drifting away, or the members the model says the SMS will move?

## Results

![SMS lift by customer segment](reports/figures/q3_lift_by_segment.png)

- The SMS works. 63.65% of texted members bought against 60.33% of those held back, a lift of 3.32 points (95% CI 2.90 to 3.75), or one extra buyer for every 30 texts.
- It moves the best customers least. Champions, the top RFM segment, gain 1.68 points because 86.7% of them buy anyway. Hibernating members gain 4.52 points.
- An uplift model finds who responds. Texting its top 30% reaches 53% of the extra buyers. Texting the 30% who spend most reaches 11%, worse than picking at random.
- The offer decides whether a campaign makes money. Texting everyone stops paying once the offer costs more than 0.7% of the basket (95% CI 0.4% to 0.9%).

![Profit by send list and share of members texted](reports/figures/q5_profit_by_budget.png)

| Texting 30% of members | Profit, no offer (95% CI) | Profit, 5% offer (95% CI) |
|---|---|---|
| Ranked by expected profit | 338k (233k to 461k) | -323k (-369k to -275k) |
| Random | 119k (78k to 165k) | -781k (-820k to -739k) |
| Biggest spenders | 97k (-17k to 200k) | -1,427k (-1,527k to -1,334k) |

With no offer and no cap on texts, texting everyone makes 395k, about as much as the best partial list. The ranking pays off when texts are limited or the offer costs something.

Limits on the money figures:

- The 25% margin and the cost of 2 per text are my assumptions. The source names no currency.
- The source does not say what the SMS offered, so the no-offer column assumes the same lift without a discount.
- I added the expected-profit ranking after a first run showed that ranking on uplift alone ignores basket size. Its lead needs confirming on a new campaign.
- The models overstate profit: the members they expected to bring 507k brought 366k.

What I would tell the CRM team:

1. With no offer and no cap on texts, text everyone.
2. With a cap on texts or an offer, text the top of the expected-profit list, and start with a small group.
3. Stop building send lists from spend.
4. Hold back a random group in every campaign, so the model can be checked on fresh data.

[Full report with all 13 charts](reports/report.md), each with a note on what it shows. Tables: [customers and the SMS test](reports/q1_q3_findings.md), [uplift and profit](reports/q4_q5_findings.md). One page for the CRM lead: [memo](reports/memo.md).

## Power BI dashboard

Five pages: overview, customers, the SMS test, who to text, and a budget page where you pick the share of members texted and the cost of the offer. It is saved as a Power BI Project, so the model, the DAX and every visual are text files in this repository, and it reads the aggregate CSVs in `data/powerbi` straight from GitHub. [All five pages, how to open it and the numbers it should show](powerbi/README.md).

The overview page shows what the SMS changed, which segments it moved most, and what I would do next.

![Overview page of the Power BI dashboard](powerbi/screenshots/1_overview.png)

The budget page compares the profit of each send list, here for 30% of members texted and no offer.

![Budget page of the Power BI dashboard](powerbi/screenshots/5_budget.png)

## Can this data answer the question?

Yes. The SMS was split 50/50 and the two groups looked the same before the send, so the campaign can be read as a randomised experiment.

- 99,981 members got the SMS and 100,058 did not. A sample ratio mismatch test against an even split gives p = 0.863.
- On age, card tenure, days since last purchase, number of receipts, total spend and average receipt, every standardised mean difference between the groups is under 0.01. The usual bar for balance is 0.1.
- There are 8,045,229 receipts from 21 November 2018 to 18 March 2019. The receipt total is never missing or negative (median 282; the source does not state the currency).

Full results, including what is still unknown: [reports/week0_data_check.md](reports/week0_data_check.md).

## Data problems found and handled

| Problem | What I did |
|---|---|
| 28 transaction ids are shared by two different members, in different stores on different dates. That is about the number of random collisions expected for 8.0M ten-character hex ids. | A receipt is keyed on member plus transaction id. The CI fixture includes a shared id so this stays covered. |
| 1,779 members have an impossible age, such as -7000 or 1900. | Ages outside 14 to 100 become unknown in staging. |
| Product lines add up to 97.7% of receipt totals, and 17.3% of receipts are off by more than 1%. | Spend uses the receipt total (`purchase_sum`). |
| The source does not say how long after the SMS a purchase counts. | Reported as a limit; it does not change the comparison between groups. |

## How it's built

```
X5 CSVs (620 MB gzip) ─► load_postgres.py ─► raw schema ─► dbt staging ─► dbt marts
                         (COPY, header check)  (as-is)      (rename, clean)  (tested tables)
                                                                                 │
   reports/*.md ◄─ q1_q3_report.py, q4_q5_report.py (stats, uplift model) ◄──────┘
        │
        └─► export_powerbi.py ─► data/powerbi/*.csv ─► charts.py (13 charts), Power BI (5 pages)
```

| dbt model | One row per | Rows |
|---|---|---|
| `fct_transactions` | receipt, built one day at a time | 8,045,229 |
| `dim_client` | loyalty member | 400,162 |
| `mart_experiment` | member in the SMS experiment, with behaviour from before the send | 200,039 |
| `mart_client_rfm` | member, scored 1 to 5 on recency, frequency and spend, with a segment | 400,162 |
| `mart_retention_cohort` | card-issue quarter and 28-day period | 28 |

Columns, tests and lineage for every model are on the [dbt docs site](https://neonguyen888.github.io/grocery-loyalty-analytics/). CI rebuilds it on every push to main.

### Methods

- Experiment checks: a sample ratio mismatch test on the 50/50 split, and standardised mean differences on six pre-send features.
- Lift: difference in purchase rates with a normal 95% confidence interval, and CUPED with visits before the send as the covariate.
- Uplift model: a T-learner, two gradient-boosted classifiers (scikit-learn), one fitted on texted members and one on the control group. Scores come from 2-fold cross-fitting averaged over 10 random splits, so no member is scored by a model that saw them.
- Ranking quality: Qini coefficient and the share of extra buyers reached at each share of members texted.
- Profit: what the texted and control members on each list did, valued at each member's average receipt before the send, with 200 bootstrap resamples for the intervals.

### Daily pipeline in Airflow

The X5 file is a fixed snapshot, so an Airflow DAG replays it as if each day's purchases arrived overnight. Each run covers one day from 21 November 2018 to 18 March 2019:

```
load_day ─► check_day ─► dbt_build
```

- `load_day` copies that day's purchase lines into `raw.purchases`. It replaces the day, so a rerun never doubles it.
- `check_day` counts the day again in `raw` and stops the run if the count differs from what was loaded.
- `dbt_build` builds `fct_transactions` for that day only, rebuilds the tables downstream and runs their tests.

Because each run names its day, rerunning or backfilling an old day replaces exactly that day. Runs go one at a time, in date order.

On my laptop all 118 days ran in 40 minutes, about 20 seconds a day. The replayed tables match the one-shot build exactly: same 8,045,229 receipts, same totals, and the data check report regenerates with no changes.

### Tests

- 28 dbt data tests: keys, accepted values and relationships, total spend matching across receipts, members and the RFM table, no experiment member dropped by a join, and RFM scores and retention staying in range.
- 31 pytest tests: the statistics (sample ratio, balance, confidence interval, CUPED, Qini), the profit formula, the replay (one day only, no duplicates on a rerun, a day with no data fails) and the Power BI project, where every field and measure a page uses must exist and numbers typed into page text must match the data.
- A DAG test checks that the DAG loads and that its tasks run in order.

GitHub Actions runs all of it on every push against a small made-up fixture, including a replay that reruns one day and backfills an older one.

## Data

[X5 RetailHero](https://ods.ai/competitions/x5-retailhero-uplift-modeling/data), released by X5 Retail Group for a 2019 uplift modelling competition: 400,162 loyalty members, 45,786,568 purchase lines and 200,039 members in an SMS campaign with a treated and a control group. `src/fetch_data.py` downloads it from the [scikit-uplift](https://github.com/maks-sh/scikit-uplift) mirror and checks each file against the MD5 published there. The mirror has no product file, so there are no product categories. Neither source states a licence, so the raw data is not in this repository; only code and aggregate results are.

## Project layout

```
src/
  fetch_data.py     download the three files and verify their checksums
  load_postgres.py  load them into the raw schema with COPY, after checking each header
  checks.py         sample ratio, balance, confidence interval, CUPED and Qini
  week0_checks.py   data check; writes reports/week0_data_check.md
  q1_q3_report.py   writes reports/q1_q3_findings.md
  q4_q5_report.py   uplift model and profit; writes reports/q4_q5_findings.md and the analysis schema
  export_powerbi.py writes the aggregate CSVs in data/powerbi, for the dashboard and charts
  charts.py         draws the 13 charts in reports/report.md
  replay.py         sets up the daily replay and loads one day
airflow/
  dags/             grocery_replay: load_day, check_day, dbt_build
  tests/            DAG test
  run_local.sh      starts Airflow on this machine, no Docker
dbt/
  models/staging/   one view per raw file: renamed columns, impossible ages removed
  models/marts/     receipts, clients, RFM segments, retention cohorts, the experiment table
  tests/            reconciliation, row-count and range tests
tests/              pytest, plus a small made-up fixture for CI
powerbi/            GroceryLoyalty.pbip, and build_pbip.py and pbip.py, which write it
data/powerbi/       aggregate CSVs the dashboard and charts read, no client rows
reports/            the full report, results for each step, the memo and the charts
```

## Reproduce

Needs Python 3.12 (dbt does not install on 3.15 yet) and PostgreSQL running on `localhost:5432` (tested on 18). Connection settings use the standard `PG*` environment variables.

```bash
python3.12 -m venv .venv
.venv/bin/pip install -r requirements.txt
./run_pipeline.sh
```

The script downloads 620 MB, loads 45.8M rows, builds and tests the dbt models, rewrites the reports, charts and Power BI project, and runs pytest. The whole run took about five minutes on my laptop.

To run the daily pipeline instead, Airflow goes in its own environment so its dependencies do not clash with dbt's:

```bash
python3.12 -m venv .venv-airflow
.venv-airflow/bin/pip install -r airflow/requirements.txt --constraint https://raw.githubusercontent.com/apache/airflow/constraints-3.4.1/constraints-3.12.txt
.venv/bin/python src/replay.py setup
.venv/bin/dbt build --full-refresh --project-dir dbt --profiles-dir dbt
./airflow/run_local.sh
```

Then turn on `grocery_replay` at http://localhost:8080 and it works through the 118 days in order.

## Licence

The code is under the [MIT licence](LICENSE). The data belongs to X5 Retail Group and is not redistributed here.
