# Who to text, and how much the offer can cost

To: Head of CRM
From: Neo Nguyen
About: the SMS test on 200,039 loyalty members (X5 RetailHero data)

## What happened

The SMS worked. 63.65% of texted members bought afterwards, against 60.33% of the members held back, a lift of 3.3 points (95% CI 2.9 to 3.7). That is one extra buyer for every 30 texts.

Most of any discount would go to people who were coming in anyway. 64% of texted members buy and would collect it, and 95% of those would have bought without the SMS. With a 25% margin and 2 per text, texting everyone pays only while the offer costs less than 0.7% of the basket. At 5% it loses about 2.6M across these members.

## Who responds

Our best customers respond least. 87% of Champions buy without the SMS, and it adds only 1.7 points for them. Hibernating members gain 4.5 points. A list of the biggest spenders does worse than picking at random.

An uplift model ranks members by how much the SMS should change their odds of buying. Its top 10% lift 8.6 points. Ranked by expected profit, texting 30% of members makes 338k with no offer, against 119k for a random 30% and 97k for the biggest spenders. I found no group that clearly buys less because of the SMS.

## What I would do

1. With no offer, text everyone. It makes 395k, about as much as the best partial list.
2. If texts are capped or the offer is bigger, text the top of the expected-profit list, and start with a small group. At a 5% offer this list still loses money, though less than the others.
3. Stop building send lists from spend.
4. Hold back a random group in the next campaign, so the model can be checked on fresh data.

## Limits

- The 25% margin and the cost of 2 per text are assumptions, in a currency the source does not name.
- The source does not say what the SMS offered. The no-offer figures assume the same lift without a discount, so test a plain reminder before relying on them.
- It does not say how long after the SMS a purchase was counted either.
- The model overstates profit: members it expected to bring 507k brought 366k.
- Members in the data seem to have been active near the send date, so the results may not hold for lapsed ones.

Details: [Q1 to Q3](q1_q3_findings.md), [Q4 and Q5](q4_q5_findings.md).
