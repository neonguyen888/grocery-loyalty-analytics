-- Total spend must be the same in receipts, client-months and clients.
with totals as (
    select
        (select sum(receipt_amount) from {{ ref('fct_transactions') }}) as receipts,
        (select sum(spend)          from {{ ref('fct_client_month') }}) as months,
        (select sum(lifetime_spend) from {{ ref('dim_client') }})       as clients
)
select * from totals
where receipts <> months or receipts <> clients
