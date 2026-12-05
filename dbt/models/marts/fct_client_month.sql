-- One row per client per month with at least one purchase.
select
    client_id,
    date_trunc('month', purchased_at)::date as month,
    count(*)                                as receipts,
    sum(receipt_amount)                     as spend,
    sum(points_received)                    as points_received,
    sum(points_spent)                       as points_spent
from {{ ref('fct_transactions') }}
group by 1, 2
