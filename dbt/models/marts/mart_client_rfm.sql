-- One row per client: recency, frequency and monetary value over the purchase history, scored 1-5.
with last_day as (
    select max(purchased_at)::date as day from {{ ref('fct_transactions') }}
),

gaps as (
    select purchased_at::date - lag(purchased_at::date) over (partition by client_id order by purchased_at) as gap
    from {{ ref('fct_transactions') }}
),

lapse as (
    -- a client is lapsing once their silence is longer than 95% of normal gaps between visits
    select percentile_cont(0.95) within group (order by gap) as days from gaps where gap is not null
),

base as (
    select
        c.client_id,
        d.day - c.last_purchase_at::date as recency_days,
        c.receipts                        as frequency,
        c.lifetime_spend                  as monetary
    from {{ ref('dim_client') }} c
    cross join last_day d
    where c.receipts > 0
),

scored as (
    -- cume_dist gives tied clients the same score (many clients share a recency of 0 days)
    select
        *,
        ceil(5 * cume_dist() over (order by recency_days desc))::int as r_score,
        ceil(5 * cume_dist() over (order by frequency))::int         as f_score,
        ceil(5 * cume_dist() over (order by monetary))::int          as m_score
    from base
)

select
    s.*,
    l.days                  as lapse_after_days,
    s.recency_days > l.days as is_lapsing,
    case
        when r_score >= 4 and f_score >= 4 then 'Champions'
        when r_score >= 3 and f_score >= 3 then 'Loyal'
        when r_score >= 4                  then 'New or occasional'  -- recent, few visits
        when f_score >= 3                  then 'At risk'            -- came often, not lately
        when r_score <= 2                  then 'Hibernating'        -- not lately, not often
        else 'Needs attention'                                       -- middling recency, few visits
    end as segment
from scored s
cross join lapse l
