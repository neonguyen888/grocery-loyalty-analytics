-- Retention by card-issue cohort: of the clients in a cohort who shopped in the first
-- 28 days of the data, what share shopped again in each later 28-day period?
with first_day as (
    select min(purchased_at)::date as day from {{ ref('fct_transactions') }}
),

activity as (
    select distinct t.client_id, (t.purchased_at::date - f.day) / 28 as period
    from {{ ref('fct_transactions') }} t
    cross join first_day f
    -- 4 full periods; the days after them would make a short, unfair last period
    where t.purchased_at::date < f.day + 4 * 28
),

cohort as (
    -- cohort by card issue date, which is known for everyone. The first purchase in this data
    -- is not a client's first purchase ever: the history starts mid-relationship.
    select c.client_id, date_trunc('quarter', c.card_issued_at)::date as cohort_quarter
    from {{ ref('dim_client') }} c
    cross join first_day f
    where c.card_issued_at < f.day
)

select
    c.cohort_quarter,
    a.period,
    count(*) as active_clients,
    count(*)::numeric / first_value(count(*)) over (partition by c.cohort_quarter order by a.period) as retention
from cohort c
join activity a0 on a0.client_id = c.client_id and a0.period = 0
join activity a  on a.client_id = c.client_id
group by 1, 2
