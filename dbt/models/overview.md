{% docs __overview__ %}
# Grocery Loyalty Analytics

dbt models for an SMS test on X5 RetailHero loyalty members. The question is which members the text moves, and what targeting them is worth.

- `staging`: the three raw files renamed and cleaned, one view each.
- `marts`: receipts (built one day at a time), members, the experiment table, RFM segments and retention cohorts.

This site is built in CI from a small made-up fixture, so column types are real and the data is not. Code, results and the report: [github.com/neonguyen888/grocery-loyalty-analytics](https://github.com/neonguyen888/grocery-loyalty-analytics).
{% enddocs %}
