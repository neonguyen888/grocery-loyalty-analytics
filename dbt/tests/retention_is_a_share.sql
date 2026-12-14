-- retention starts at 1 in period 0 and can never leave [0, 1]
select * from {{ ref('mart_retention_cohort') }}
where retention < 0 or retention > 1 or (period = 0 and retention <> 1)
