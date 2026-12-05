select
    client_id,
    first_issue_date  as card_issued_at,
    first_redeem_date as first_redeemed_at,
    -- raw ages include values like -7000 and 1900; treat anything outside 14-100 as unknown
    case when age between 14 and 100 then age end as age,
    gender
from {{ source('raw', 'clients') }}
