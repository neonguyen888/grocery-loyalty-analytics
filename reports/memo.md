# Who to text, and how much the offer can cost

To: Head of CRM
From: Neo Nguyen
About: the SMS test on 200,039 loyalty members (X5 RetailHero data)

## What happened

The SMS worked. 63.65% of texted members bought afterwards, against 60.33% of the members we held back, a lift of 3.3 points (95% CI 2.9 to 3.8). That is one extra buyer for every 30 texts.

The offer is where the money goes. Every texted member who buys gets it, and 64% of them buy, most of whom would have bought anyway. With a 25% margin and 2 per text, texting everyone only pays if the offer costs less than 0.7% of the basket. At 5% it loses about 2.6M across these members.

## Who responds

The members we usually think of as best respond least. 87% of Champions buy without the SMS, and it adds 1.7 points for them. Members who shop rarely gain 4.5 points. A list of the biggest spenders does worse than picking at random.

An uplift model ranks members by how much the SMS should change their odds of buying. Its top 10% lift 8.6 points. Ranked by expected profit, a send to 30% of members makes 323k with no offer, against 164k for a random 30% and 97k for the biggest spenders. No group buys less because of the SMS.

## What I would do

1. Keep the SMS a plain reminder, or keep the offer well under 1% of the basket.
2. If an offer is needed, send it only to the top of the profit ranking, and try it on a small group first. The model ranks members well but overstates profit: with no offer its picks made about half what it predicted, and with a 2% or 5% offer they lost money where it expected a gain.
3. Stop building send lists from spend.
4. Keep a random holdout in the next campaign so the model can be checked on fresh data.

## Limits

- Margin (25%) and SMS cost (2) are assumptions. The budget page of the dashboard shows how the answer moves with the offer size and the share of members texted.
- The data does not say how long after the SMS a purchase was counted.
- The members in the test were active near the send date, so the results describe active members, not lapsed ones.

Details: [Q1 to Q3](q1_q3_findings.md), [Q4 and Q5](q4_q5_findings.md).
