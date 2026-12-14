# Grocery Loyalty Analytics | Stop Paying Customers Who'd Buy Anyway

**Neo Nguyen** · PostgreSQL · dbt · Airflow · Python · Power BI (planned)

![PostgreSQL](https://img.shields.io/badge/PostgreSQL-4169E1?logo=postgresql&logoColor=white) ![dbt](https://img.shields.io/badge/dbt-FF694B?logo=dbt&logoColor=white) ![Airflow](https://img.shields.io/badge/Airflow-017CEE?logo=apacheairflow&logoColor=white) ![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white) [![ci](https://github.com/neonguyen888/grocery-loyalty-analytics/actions/workflows/ci.yml/badge.svg)](https://github.com/neonguyen888/grocery-loyalty-analytics/actions/workflows/ci.yml)

A grocery chain texts a promotion to its loyalty members. Some of them would have shopped anyway, and the discount on their basket is money the chain gives away. This project finds which members the SMS changes, and how much more profit a targeted send list makes than texting everyone on the same budget.

## Results for questions 1 to 3

The SMS raised the purchase rate, and it did the least for the clients a "text our best customers" list would pick first.

- Texted clients bought at 63.65% against 60.33%, a lift of 3.32 points (95% CI 2.90 to 3.75). CUPED, with each client's visits before the send as the covariate, gives 3.20 points and an interval 6.6% narrower. On average, 30 texts produce one extra purchasing client.
- 86.7% of Champions, the top RFM segment, bought without the SMS, and it added 1.68 points for them. Hibernating clients gained 4.52 points, 2.7 times as much, and the two confidence intervals do not overlap.
- The top 20% of clients by spend bring 50.6% of it. Champions are 28.9% of clients and 49.1% of spend.
- 5.6% of clients have gone longer without a visit than 95% of normal gaps between visits (17 days). Retention by card-issue cohort falls to about 90% and climbs back to about 99% in the last 28 days, while weekly shoppers rise toward the end of the data. That fits a sample drawn from clients eligible for the SMS, so these numbers describe active clients and are not a churn rate for the whole loyalty base.

Full tables: [reports/q1_q3_findings.md](reports/q1_q3_findings.md).

## Week 0: can this data answer the question?

Yes. The SMS was split 50/50 and the two groups looked the same before the send, so the campaign can be read as a randomised experiment.

- 99,981 clients got the SMS and 100,058 did not. A sample ratio mismatch test against an even split gives p = 0.863.
- On age, card tenure, days since last purchase, number of receipts, total spend and average receipt, every standardised mean difference between the groups is under 0.01. The usual bar for balance is 0.1.
- There are 8,045,229 receipts from 21 November 2018 to 18 March 2019. The receipt total is never missing or negative (median 282; the source does not state the currency).
- 63.65% of texted clients bought afterwards, against 60.33% of the rest. This is the raw difference, before any significance test.

Full results, including what is still unknown: [reports/week0_data_check.md](reports/week0_data_check.md).

## Data problems found and handled

| Problem | What I did |
|---|---|
| 28 transaction ids are shared by two different clients, in different stores on different dates. That is about the number of random collisions expected for 8.0M ten-character hex ids. | A receipt is keyed on client plus transaction id. The CI fixture includes a shared id so this stays covered. |
| 1,779 clients have an impossible age, such as -7000 or 1900. | Ages outside 14 to 100 become unknown in staging. |
| Product lines add up to 97.7% of receipt totals, and 17.3% of receipts are off by more than 1%. | Spend uses the receipt total (`purchase_sum`). |
| The source does not say how long after the SMS a purchase counts. | Reported as a limit; it does not change the comparison between groups. |

## Questions

1. Who are the loyalty members, and who brings in most of the spend?
2. How long do members keep shopping, and who is drifting away?
3. Did the SMS make people buy more, on average?
4. Which members did it change? Some buy only because of the SMS, some would buy anyway, some never buy, and some buy less after being texted.
5. With a fixed SMS budget, which send list makes the most profit: everyone, the biggest spenders, members drifting away, or the members the model says the SMS will move?

## How it's built

```
X5 CSVs (620 MB gzip) ─► load_postgres.py ─► raw schema ─► dbt staging ─► dbt marts ─► analysis, Power BI
                         (COPY, header check)  (as-is)      (rename, clean)  (tested tables)
```

| dbt model | One row per | Rows |
|---|---|---|
| `fct_transactions` | receipt, built one day at a time | 8,045,229 |
| `fct_client_month` | client and month | 1,622,222 |
| `dim_client` | loyalty member | 400,162 |
| `mart_experiment` | client in the SMS experiment, with behaviour from before the send | 200,039 |
| `mart_client_rfm` | client, scored 1 to 5 on recency, frequency and spend, with a segment | 400,162 |
| `mart_retention_cohort` | card-issue quarter and 28-day period | 28 |

### Daily pipeline in Airflow

The X5 file is a fixed snapshot, so an Airflow DAG replays it as if each day's purchases arrived overnight. Each run covers one day from 21 November 2018 to 18 March 2019:

```
load_day ─► check_day ─► dbt_build
```

- `load_day` copies that day's purchase lines into `raw.purchases`. It replaces the day, so a rerun never doubles it.
- `check_day` counts the day again in `raw` and stops the run if the count differs from what was loaded.
- `dbt_build` builds `fct_transactions` for that day only, rebuilds the tables downstream and runs their tests.

Because each run names its day, rerunning or backfilling an old day replaces exactly that day. Runs go one at a time, in date order.

On my laptop all 118 days ran in 40 minutes, about 20 seconds a day. The replayed tables match the one-shot build exactly: same 8,045,229 receipts, same totals, and the week 0 report regenerates with no changes.

### Tests

29 dbt data tests cover keys, accepted values and relationships, plus checks that total spend matches across the three spend tables, that no experiment client is dropped by a join, and that RFM scores and retention stay in range. 16 pytest tests cover the statistics (sample ratio, balance, confidence interval, CUPED) and the replay: one day only, no duplicates on a rerun, a day with no data fails. A DAG test checks that the DAG loads and that its tasks run in order. GitHub Actions runs all of it on every push against a small made-up fixture, including a replay that reruns one day and backfills an older one.

## Data

[X5 RetailHero](https://ods.ai/competitions/x5-retailhero-uplift-modeling/data), released by X5 Retail Group for a 2019 uplift modelling competition: 400,162 loyalty members, 45,786,568 purchase lines and 200,039 members in an SMS campaign with a treated and a control group. `src/fetch_data.py` downloads it from the [scikit-uplift](https://github.com/maks-sh/scikit-uplift) mirror and checks each file against the MD5 published there. The mirror has no product file, so there are no product categories. Neither source states a licence, so the raw data is not in this repository; only code and aggregate results are.

## Project layout

```
src/
  fetch_data.py     download the three files and verify their checksums
  load_postgres.py  load them into the raw schema with COPY, after checking each header
  checks.py         sample ratio, balance, confidence interval and CUPED
  week0_checks.py   writes reports/week0_data_check.md
  q1_q3_report.py   writes reports/q1_q3_findings.md
  replay.py         sets up the daily replay and loads one day
airflow/
  dags/             grocery_replay: load_day, check_day, dbt_build
  tests/            DAG test
  run_local.sh      starts Airflow on this machine, no Docker
dbt/
  models/staging/   one view per raw file: renamed columns, impossible ages removed
  models/marts/     receipts, client-months, clients, RFM segments, retention cohorts, the experiment table
  tests/            reconciliation, row-count and range tests
tests/              pytest, plus a small made-up fixture for CI
reports/            week 0 and Q1 to Q3 results
```

## Reproduce

Needs Python 3.12 (dbt does not install on 3.15 yet) and PostgreSQL running on `localhost:5432` (tested on 18). Connection settings use the standard `PG*` environment variables.

```bash
python3.12 -m venv .venv
.venv/bin/pip install -r requirements.txt
./run_pipeline.sh
```

The script downloads 620 MB, loads 45.8M rows, builds and tests the dbt models, runs pytest and rewrites both reports. On my laptop, loading took about a minute and the dbt build about two.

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
