-- Total spend must be the same in receipts, clients and the RFM table.
with totals as (
    select
        (select sum(receipt_amount) from {{ ref('fct_transactions') }}) as receipts,
        (select sum(lifetime_spend) from {{ ref('dim_client') }})       as clients,
        (select sum(monetary)       from {{ ref('mart_client_rfm') }})  as rfm
)
select * from totals
where receipts <> clients or receipts <> rfm
