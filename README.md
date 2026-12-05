# Grocery Loyalty Analytics | Stop Paying Customers Who'd Buy Anyway

**Neo Nguyen** · PostgreSQL · dbt · Python · Power BI (planned)

![PostgreSQL](https://img.shields.io/badge/PostgreSQL-4169E1?logo=postgresql&logoColor=white) ![dbt](https://img.shields.io/badge/dbt-FF694B?logo=dbt&logoColor=white) ![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white) [![ci](https://github.com/neonguyen888/grocery-loyalty-analytics/actions/workflows/ci.yml/badge.svg)](https://github.com/neonguyen888/grocery-loyalty-analytics/actions/workflows/ci.yml)

A grocery chain texts a promotion to its loyalty members. Some of them would have shopped anyway, and the discount on their basket is money the chain gives away. This project finds which members the SMS changes, and how much more profit a targeted send list makes than texting everyone on the same budget.

> Work in progress. Weeks 0 to 2 of 6 are done: the data check, the Postgres warehouse and the dbt models. The analysis and the Power BI dashboard come next, and the commit history shows each step.

## Week 0: can this data answer the question?

Yes. The SMS was split 50/50 and the two groups looked the same before the send, so the campaign can be read as a randomised experiment.

- 99,981 clients got the SMS and 100,058 did not. A sample ratio mismatch test against an even split gives p = 0.863.
- On age, card tenure, days since last purchase, number of receipts, total spend and average receipt, every standardised mean difference between the groups is under 0.01. The usual bar for balance is 0.1.
- There are 8,045,229 receipts from 21 November 2018 to 18 March 2019. The receipt total is never missing or negative (median 282; the source does not state the currency).
- 63.65% of texted clients bought afterwards, against 60.33% of the rest. The test with confidence intervals comes in week 4.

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
| `fct_transactions` | receipt (incremental, for a daily replay later) | 8,045,229 |
| `fct_client_month` | client and month | 1,622,222 |
| `dim_client` | loyalty member | 400,162 |
| `mart_experiment` | client in the SMS experiment, with behaviour from before the send | 200,039 |

22 dbt data tests cover keys, accepted values and relationships, plus checks that total spend matches across the three spend tables and that no experiment client is dropped by a join. 7 pytest tests cover the sample ratio and balance calculations. GitHub Actions runs pytest and dbt on every push against a small made-up fixture, then runs dbt a second time to check that the incremental model adds no duplicate rows.

## Roadmap

| Weeks | Step | Status |
|---|---|---|
| 0 | Download, verify checksums, check the experiment and the money columns | Done |
| 1 to 2 | dbt models on PostgreSQL, tests, CI | Done |
| 2 to 3 | Snowflake as the warehouse, Airflow replaying the purchases one day at a time | Next |
| 3 to 5 | Questions 1 to 5: segments, retention, A/B test, uplift model, profit under a budget | |
| 6 | Power BI dashboard, report, one-page memo | |

## Data

[X5 RetailHero](https://ods.ai/competitions/x5-retailhero-uplift-modeling/data), released by X5 Retail Group for a 2019 uplift modelling competition: 400,162 loyalty members, 45,786,568 purchase lines and 200,039 members in an SMS campaign with a treated and a control group. `src/fetch_data.py` downloads it from the [scikit-uplift](https://github.com/maks-sh/scikit-uplift) mirror and checks each file against the MD5 published there. The mirror has no product file, so there are no product categories. Neither source states a licence, so the raw data is not in this repository; only code and aggregate results are.

## Project layout

```
src/
  fetch_data.py     download the three files and verify their checksums
  load_postgres.py  load them into the raw schema with COPY, after checking each header
  checks.py         sample ratio mismatch and standardised mean difference
  week0_checks.py   writes reports/week0_data_check.md
dbt/
  models/staging/   one view per raw file: renamed columns, impossible ages removed
  models/marts/     receipts, client-months, clients, the experiment table
  tests/            reconciliation and row-count tests
tests/              pytest, plus a small made-up fixture for CI
reports/            week 0 results
```

## Reproduce

Needs Python 3.12 (dbt does not install on 3.15 yet) and PostgreSQL running on `localhost:5432` (tested on 18). Connection settings use the standard `PG*` environment variables.

```bash
python3.12 -m venv .venv
.venv/bin/pip install -r requirements.txt
./run_pipeline.sh
```

The script downloads 620 MB, loads 45.8M rows, builds and tests the dbt models, runs pytest and rewrites the week 0 report. On my laptop, loading took about a minute and the dbt build about two.

## Licence

The code is under the [MIT licence](LICENSE). The data belongs to X5 Retail Group and is not redistributed here.
