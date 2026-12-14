{{ config(severity='warn') }}
-- Warning only: a negative receipt could be a return. The week 0 report counts them.
select * from {{ ref('fct_transactions') }} where receipt_amount < 0
