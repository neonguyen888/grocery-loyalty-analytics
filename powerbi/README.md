# Power BI dashboard

| Page | Question | What you can change |
|---|---|---|
| Overview | What did the SMS change, and what should CRM do? | |
| Customers | Who brings the money, and who is drifting away? | |
| SMS test | Did it work, and were the two groups alike? | |
| Who to text | Who does the SMS move? | |
| Budget | Which send list pays? | Share of members texted (10% to 100%), cost of the offer (0% to 5%) |

## Pages

### Overview

What the SMS changed, which segments it moved most, and what I would do next.

![Overview page](screenshots/1_overview.png)

### Customers

How spend splits across the segments, how many members shop each week, and how many keep coming back.

![Customers page](screenshots/2_customers.png)

### SMS test

Purchase rates with and without the SMS, and a check that the two groups were alike before it was sent.

![SMS test page](screenshots/3_sms_test.png)

### Who to text

How well the model's ranking finds the members the SMS moves, compared with simpler ways of choosing them.

![Who to text page](screenshots/4_who_to_text.png)

### Budget

The profit of each send list at the share of members and offer you pick, here 30% and no offer.

![Budget page](screenshots/5_budget.png)

## Open it

Needs Power BI Desktop, 2025 or later, on Windows.

1. Clone the repository and open `powerbi/GroceryLoyalty.pbip`.
2. Select Home > Refresh. If Power BI asks how to connect to `raw.githubusercontent.com`, choose Anonymous.

The report reads the CSVs in `data/powerbi` from GitHub. To use a local copy, change `DataFolder` under Transform data > Edit parameters.

## Numbers to check after a refresh

| Page | Card | Value |
|---|---|---|
| Overview | SMS lift | +3.3 pts (2.9 to 3.7) |
| Overview | Largest offer that pays | 0.7% |
| Customers | Spend from the top 20% | 50.6% |
| Who to text | Extra buyers reached by the model's top 30% | 53% |
| Budget, 30% and no offer | Expected profit / Random / Biggest spenders | 338k / 119k / 97k |
| Budget, 30% and 5% offer | Expected profit / Random / Biggest spenders | -323k / -781k / -1,427k |

## Change it

`build_pbip.py` holds the tables, the DAX and the page layouts, and `pbip.py` writes the files. Edit and run:

```bash
.venv/bin/python powerbi/build_pbip.py
```

A rebuild overwrites changes made in Power BI Desktop.
