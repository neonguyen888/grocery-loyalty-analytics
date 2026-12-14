# Power BI dashboard

Power BI Desktop connects to the Postgres database (Get data, PostgreSQL database, server `localhost`, database `grocery_loyalty`, Import mode). Every table below is built by `run_pipeline.sh`, so the dashboard only reads and never recalculates the analysis.

Relationships: `client_id` links `marts.dim_client`, `marts.mart_client_rfm`, `marts.mart_experiment` and `analysis.client_uplift`, one to one.

| Page | Question | Tables | Visuals |
|---|---|---|---|
| Customers | Q1: who brings the money? | `mart_client_rfm` | spend share by segment (bar), clients vs spend share (100% bar), RFM score matrix |
| Retention | Q2: who is drifting away? | `mart_retention_cohort`, `fct_transactions` | cohort x period matrix with retention as colour, weekly active clients (line), lapsing clients by segment |
| Experiment | Q3: did the SMS work? | `mart_experiment`, `mart_client_rfm` | purchase rate by group with the lift and CI as a card, lift by segment (bar with error bars) |
| Who to text | Q4: who does it move? | `client_uplift`, `mart_experiment` | observed lift by uplift decile, client count by group |
| Budget | Q5: which list pays? | `profit_grid` | slicers for budget (10% to 100%) and offer (0% to 5%), profit by send list (bar) |

Measures for the experiment page:

```
Purchase rate = AVERAGE(mart_experiment[purchased_after])
Rate SMS      = CALCULATE([Purchase rate], mart_experiment[is_treated] = 1)
Rate control  = CALCULATE([Purchase rate], mart_experiment[is_treated] = 0)
Lift (pts)    = ([Rate SMS] - [Rate control]) * 100
```

The same lift measure works on the Who to text page with `uplift_decile` or `client_group` on the axis.

The budget page reads `profit_grid` as it is. Margin (25%) and SMS cost (2) are fixed in `src/q4_q5_report.py`; change them there and rerun to rebuild the grid.
