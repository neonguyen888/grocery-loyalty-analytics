-- One row per product line in a receipt. Receipt-level fields repeat on every line.
select
    transaction_id,
    client_id,
    store_id,
    product_id,
    transaction_datetime    as purchased_at,
    purchase_sum            as receipt_amount,
    product_quantity        as quantity,
    trn_sum_from_iss        as line_amount,
    trn_sum_from_red        as line_amount_paid_with_points,
    regular_points_received + express_points_received as points_received,
    regular_points_spent    + express_points_spent    as points_spent
from {{ source('raw', 'purchases') }}
