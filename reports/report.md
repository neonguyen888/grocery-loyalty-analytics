# Who to text: the full report

A grocery chain sent an SMS promotion to 99,981 loyalty members and held back 100,058 at random. This report goes through the five questions in order, one chart at a time, and says under each chart what it shows and what it means for the CRM team. The numbers come from [the data check](week0_data_check.md), [Q1 to Q3](q1_q3_findings.md) and [Q4 and Q5](q4_q5_findings.md), and every chart is drawn by `src/charts.py` from the same CSVs the Power BI dashboard reads.

Data: X5 RetailHero, 400,162 loyalty members and 8,045,229 receipts from 21 November 2018 to 18 March 2019. The source does not name its currency, so money figures carry no symbol.

## Q1: who brings the money?

![Share of members and spend by segment](figures/q1_spend_concentration.png)

**What it tells us.** Spend is concentrated. Champions, who visited about 38 times in 118 days, are 29% of members and bring 49% of spend. Hibernating members are the mirror image: 23% of members, 9% of spend. Ranked by spend alone, the top 20% of members bring 51% of it and the top half 82%. A team that values members by spend will put Champions first on every list. Q3 shows why that is the wrong list for an SMS.

![Members and spend by recency and frequency score](figures/q1_rf_spend.png)

**What it tells us.** RFM scores each member 1 to 5 on recency and frequency. The left grid shows where members sit. The two biggest cells are the recent, frequent members (top right, 49,000) and those who are neither (bottom left, 29,000). The right grid shows average spend, which climbs from about 2,000 to 17,000 across the frequency columns and changes far less down the recency rows. How often someone shops says most about what they spend.

## Q2: who is drifting away?

![Members shopping each week](figures/q2_weekly_shoppers.png)

**What it tells us.** The number of members shopping each week rose from about 188,000 to 286,000 over the period, apart from a drop in the New Year holiday week. A loyalty base normally loses people over four months. Rising activity suggests the data was drawn from members who were active around the SMS date, so the next two charts describe active members, not the whole programme.

![Retention by card-issue cohort](figures/q2_retention.png)

**What it tells us.** Each row is a group of members by the quarter their card was issued; each cell is the share of those active in the first 28 days who shopped again in a later 28-day period. About 91% did in each of the next two periods, then 98.7% in the last one. All seven cohorts, from cards issued in 2017 to late 2018, follow the same shape. Older cards hold on a little better: 93% for cards from spring 2017, about 90% for 2018 cards. The climb at the end is the sampling effect from the chart above. Lapsed customers do not come back on their own like that.

Members silent for longer than 95% of normal gaps between visits (17 days) are marked as lapsing: 22,315 members, 5.6% of the base, all in the At risk and Hibernating segments. That is a short list for a win-back campaign.

## Q3: did the SMS work?

![Balance before the SMS](figures/q3_balance.png)

**What it tells us.** Before any result can be trusted, the texted and held-back groups have to look alike. They do. On age, card age, days since the last visit, visits, spend and average receipt, the biggest standardised difference is 0.009, far inside the usual 0.1 bar. The split was also 99,981 against 100,058, which a sample ratio test puts at p = 0.86. Any difference after the send can be put down to the SMS.

![SMS lift with confidence intervals](figures/q3_test_result.png)

**What it tells us.** 63.65% of texted members bought afterwards, against 60.33% of the rest: a lift of 3.32 points, 95% CI 2.90 to 3.75. CUPED, which adjusts for each member's visits before the send, gives 3.20 points with an interval 6.6% narrower. The two estimates agree, as they should when the split is random. One extra buyer for every 30 texts.

![Lift by segment](figures/q3_lift_by_segment.png)

**What it tells us.** This is the finding the project is named after. 87% of Champions bought without any SMS, so there was little room to move them: the SMS added 1.7 points. Only 31% of Hibernating members bought without it, and the SMS added 4.5 points, 2.7 times as much. The two intervals do not overlap, and every segment bought more when texted. Neighbouring segments do overlap, so the segments only give a rough order. The uplift model in Q4 ranks individual members instead.

## Q4: which members does the SMS move?

![Predicted and observed lift by decile](figures/q4_deciles.png)

**What it tells us.** Two gradient-boosted models, one trained on texted members and one on the control group, predict each member's chance of buying with and without the SMS. The difference is predicted uplift. Every member is scored by models that never saw them. Sorted into deciles, the top 10% lift 8.6 points against 11.4 predicted, so the model finds the right people and somewhat overstates how much they move. At the bottom it is wrong: it expects the SMS to hurt 16% of members, decile 10 most of all (-2.2 points), and those members actually bought 2.6 points more. Its high predictions are the useful part.

![Share of extra buyers reached by each ranking](figures/q4_gain.png)

**What it tells us.** Texting 30% of members in the model's order reaches 53% of all the extra buyers the SMS creates. The same 30% picked at random reaches 30%, members who have been away longest reach 37%, and the biggest spenders reach only 11%. Ranking by spend is worse than random, because big spenders buy anyway.

![Lift in the four textbook groups](figures/q4_groups.png)

**What it tells us.** The usual uplift picture splits members into persuadables, sure things, lost causes and "do not disturb". Persuadables (14,234 members) lift 7.0 points, more than twice the sure things. Only 676 members land in "do not disturb", and their interval runs from -9.9 to +5.2, so there is no sign of a group the SMS puts off buying.

![SMS lift by recency and frequency score](figures/q4_rf_lift.png)

**What it tells us.** The same RFM grid as in Q1, now coloured by how much the SMS raised the purchase rate in each cell. Members with a frequency score of 1 or 2 gain 3.5 to 5.6 points; frequent, recent members gain about 1 point. The bright corner at the bottom right (+6.2) is a small cell of 3,394 members who used to shop often and have stopped; its interval is wide, so treat it as a lead for a win-back test, not a result. Cells marked * could be zero. Without a model, sorting members from low to high frequency looks like the next best rule, though I have not tested it on profit.

## Q5: which send list pays?

![Break-even offer](figures/q5_break_even.png)

**What it tells us.** With a 25% margin and 2 per text, texting all 200,039 members makes 395k with no offer and stops paying once the offer costs more than 0.7% of the basket (95% CI 0.4% to 0.9%). The reason is in Q3: 64% of texted members buy and would collect the offer, and 95% of those would have bought anyway. At a 5% offer the campaign loses about 2.6M.

![Profit by send list and share of members texted](figures/q5_profit_by_budget.png)

**What it tells us.** With no offer, the list ranked by expected profit makes the most at every budget up to 60% of members: 338k at 30%, against 119k for a random 30% and 97k for the biggest spenders. It peaks at 378k around half the members. Past 60%, the members away longest do better, and texting everyone makes 395k, so without a cap on texts there is little to gain from a list. With a 5% offer every list loses money, and the expected-profit list loses least: 323k at 30%, against 1.4M for the biggest spenders.

## What this means for the CRM team

1. With no offer and no cap, text everyone.
2. With a cap on texts or an offer, text the top of the expected-profit list, and try it on a small group first.
3. Stop building send lists from spend.
4. Hold back a random group in every campaign, so the model can be checked on fresh data.

## Limits

- The 25% margin and the cost of 2 per text are assumptions.
- The source does not say what the SMS offered. The no-offer figures assume the same lift without a discount.
- It does not say how long after the SMS a purchase was counted.
- I added the expected-profit ranking after a first run showed that ranking on uplift alone ignores basket size. Its lead needs confirming on a new campaign.
- The models overstate profit: members they expected to bring 507k brought 366k.
- Members in the data seem to have been active near the send date, so the results may not hold for lapsed members.
