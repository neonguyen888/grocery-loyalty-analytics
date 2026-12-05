{{ config(severity='warn') }}
-- Warn, not fail: returns may be legitimate. Week 0 checks how many there are.
select * from {{ ref('fct_transactions') }} where receipt_amount < 0
