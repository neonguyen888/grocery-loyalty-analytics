select cohort_quarter, period from {{ ref('mart_retention_cohort') }}
group by 1, 2 having count(*) > 1
