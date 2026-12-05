-- One row per client in the SMS experiment, with behaviour from before the SMS.
-- X5 says purchases.csv is history "prior to communication", so all of it is pre-period;
-- the last purchase date in the data stands in for the send date.
with send_date as (
    select max(purchased_at) as sent_at from {{ ref('fct_transactions') }}
)

select
    e.client_id,
    e.is_treated,
    e.purchased_after,
    c.age,
    c.gender,
    extract(day from s.sent_at - c.card_issued_at)::int    as card_tenure_days,
    c.first_redeemed_at is not null                        as has_redeemed_points,
    extract(day from s.sent_at - c.last_purchase_at)::int  as days_since_last_purchase,
    c.receipts,
    c.lifetime_spend,
    c.lifetime_spend / nullif(c.receipts, 0)               as avg_receipt
from {{ ref('stg_uplift_train') }} e
join {{ ref('dim_client') }} c using (client_id)
cross join send_date s
