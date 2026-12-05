select
    client_id,
    treatment_flg as is_treated,
    target        as purchased_after
from {{ source('raw', 'uplift_train') }}
