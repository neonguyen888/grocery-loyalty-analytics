with activity as (
    select
        client_id,
        min(purchased_at)   as first_purchase_at,
        max(purchased_at)   as last_purchase_at,
        count(*)            as receipts,
        sum(receipt_amount) as lifetime_spend
    from {{ ref('fct_transactions') }}
    group by 1
)

select
    c.*,
    a.first_purchase_at,
    a.last_purchase_at,
    coalesce(a.receipts, 0)       as receipts,
    coalesce(a.lifetime_spend, 0) as lifetime_spend
from {{ ref('stg_clients') }} c
left join activity a using (client_id)
