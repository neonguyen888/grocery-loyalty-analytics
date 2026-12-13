-- One row per receipt. Incremental so a daily replay only processes new days.
{{ config(materialized='incremental', unique_key='receipt_id', incremental_strategy='delete+insert') }}

select
    -- transaction_id is a 10-character hash and 28 of them are shared by two clients,
    -- so a receipt is identified by client + transaction
    client_id || '-' || transaction_id as receipt_id,
    transaction_id,
    client_id,
    store_id,
    purchased_at,
    receipt_amount,
    points_received,
    points_spent,
    count(*)                          as product_lines,
    sum(quantity)                     as items,
    sum(line_amount)                  as lines_amount,
    sum(line_amount_paid_with_points) as paid_with_points
from {{ ref('stg_purchases') }}
{% if is_incremental() and var('day', none) %}
-- Airflow passes the day it loaded, so a rerun or backfill of any day replaces just that day
where purchased_at >= '{{ var("day") }}'::date and purchased_at < '{{ var("day") }}'::date + 1
{% elif is_incremental() %}
-- shortcut: without a day, only receipts newer than the newest loaded one are added; pass --vars day to backfill
where purchased_at > (select max(purchased_at) from {{ this }})
{% endif %}
-- receipt-level fields go in the group by: if one ever differs between lines,
-- the unique test on receipt_id fails instead of silently picking one
group by 1, 2, 3, 4, 5, 6, 7, 8
